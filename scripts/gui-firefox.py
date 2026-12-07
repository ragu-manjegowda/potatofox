#!/usr/bin/env python3
"""Exercise PotatoFox in a disposable Firefox window."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import traceback
from pathlib import Path

from marionette_driver.addons import Addons
from marionette_driver.errors import MarionetteException
from marionette_driver.marionette import Marionette
from marionette_driver.wait import Wait

REPO = Path(__file__).resolve().parents[1]
COLLAPSE_SIDEBAR = "\u180e"
HIDE_SIDEBAR = "\u200c"
HIDE_NAVBAR = "\u200b"
SEARCH_TERM = "potatofox-needle"

SIDEBERY_VIEW = """
const sidebar = browser.extension.getViews().find(view =>
  view !== window && view.innerWidth > 0 && view.location.pathname === '/sidebar/sidebar.html'
);
if (!sidebar) return null;
const doc = sidebar.document;
"""

FIREFOX_EVENTS = """
// Reuse the helper for the lifetime of this window so keyboard input keeps one transaction.
const events = window.potatofoxTestEvents ??= (() => {
  const scope = {window, parent: window, _EU_Ci: Ci, _EU_Cc: Cc};
  Services.scriptloader.loadSubScript('chrome://remote/content/external/EventUtils.js', scope);
  return scope;
})();
"""


class FirefoxGUI:
    def __init__(
        self,
        driver: Marionette,
        artifacts: Path,
        page: Path,
        input_backend: str,
    ):
        self.driver = driver
        self.artifacts = artifacts
        self.page = page.as_uri()
        self.input_backend = input_backend
        if input_backend == "x11":
            self.window = self.until(
                lambda driver: subprocess.run(
                    [
                        "xdotool",
                        "search",
                        "--onlyvisible",
                        "--pid",
                        str(driver.process_id),
                    ],
                    check=False,
                    capture_output=True,
                    text=True,
                    timeout=3,
                ).stdout.splitlines(),
                message="Firefox's X11 window did not appear",
            )[-1]

    def until(self, condition, *, message):
        return Wait(self.driver, timeout=10, interval=0.15).until(
            condition, message=message
        )

    def chrome(self, script, *args):
        with self.driver.using_context("chrome"):
            return self.driver.execute_script(
                script, script_args=args, sandbox=None
            )

    def firefox_events(self, script, *args):
        self.chrome(FIREFOX_EVENTS + script, *args)

    def sidebery(self, script, *args):
        return self.driver.execute_script(
            SIDEBERY_VIEW + script, script_args=args, sandbox=None
        )

    def pref(self, name, value):
        self.chrome(
            """
          const [name, value] = arguments;
          if (value === null) Services.prefs.clearUserPref(name);
          else if (typeof value === 'boolean') Services.prefs.setBoolPref(name, value);
          else Services.prefs.setIntPref(name, value);
        """,
            name,
            value,
        )

    def mode(self, marker):
        self.chrome(
            "document.documentElement.setAttribute('titlepreface', arguments[0]);",
            marker,
        )

    def mouse(self, selector, *, click=False, anchor=(0.5, 0.5)):
        x, y, scale = self.chrome(
            """
          const [selector, [inline, block]] = arguments;
          const rect = document.querySelector(selector).getBoundingClientRect();
          return [rect.x + rect.width * inline, rect.y + rect.height * block, devicePixelRatio];
        """,
            selector,
            anchor,
        )
        if self.input_backend == "firefox":
            self.pointer = (x, y)
            self.firefox_events(
                """
              const [x, y, click] = arguments;
              events.synthesizeMouseAtPoint(x, y, {type: 'mousemove', isSynthesized: false}, window);
              if (click) events.synthesizeMouseAtPoint(x, y, {isSynthesized: false}, window);
            """,
                x,
                y,
                click,
            )
            return
        subprocess.run(
            [
                "xdotool",
                "mousemove",
                "--window",
                self.window,
                str(round(x * scale)),
                str(round(y * scale)),
            ],
            check=True,
            timeout=3,
        )
        if click:
            subprocess.run(["xdotool", "click", "1"], check=True, timeout=3)

    def key(self, key):
        if self.input_backend == "firefox":
            self.firefox_events(
                """
              const parts = arguments[0].split('+');
              const key = parts.pop();
              const namedKey = /^(Escape|F[0-9]+)$/.test(key);
              events.synthesizeKey(namedKey ? `KEY_${key}` : key, {
                accelKey: parts.includes('accel'),
                altKey: parts.includes('alt'),
                shiftKey: parts.includes('shift')
              }, window);
            """,
                key,
            )
            return
        subprocess.run(
            [
                "xdotool",
                "key",
                "--clearmodifiers",
                key.replace("accel+", "ctrl+"),
            ],
            check=True,
            timeout=3,
        )

    def type_text(self, value):
        if self.input_backend == "firefox":
            self.firefox_events(
                "events.sendString(arguments[0], window);", value
            )
            return
        subprocess.run(
            ["xdotool", "type", "--clearmodifiers", value],
            check=True,
            timeout=5,
        )

    def scroll_down(self):
        if self.input_backend == "firefox":
            # APZ can miss a wheel event while the expanded sidebar is still painting.
            self.until(
                lambda _: self.chrome(
                    "return !window.windowUtils.isMozAfterPaintPending;"
                ),
                message="The sidebar did not finish painting before scrolling",
            )
            self.firefox_events(
                """
              const [x, y] = arguments;
              events.synthesizeWheelAtPoint(x, y, {deltaY: 240, asyncEnabled: true}, window);
            """,
                *self.pointer,
            )
            return
        subprocess.run(
            ["xdotool", "click", "--repeat", "3", "5"], check=True, timeout=3
        )

    def screenshot(self, name):
        path = self.artifacts / f"{name}.png"
        if self.input_backend == "firefox":
            with self.driver.using_context("chrome"):
                image = self.driver.screenshot(format="binary", full=False)
            path.write_bytes(image)
            return
        subprocess.run(["maim", str(path)], check=True, timeout=10)

    def install_sidebery(self, xpi):
        addon_id = Addons(self.driver).install(str(xpi), temp=True)
        control_url = self.chrome(
            """
          return WebExtensionPolicy.getByID(arguments[0]).getURL('sidebar/sidebar.html');
        """,
            addon_id,
        )
        self.driver.navigate(control_url)
        data = json.loads((REPO / "Sidebery-Data.json").read_text())
        error = self.driver.execute_async_script(
            """
          const [data, done] = arguments;
          (async () => {
            await browser.storage.local.set(data);
            for (let index = 0; index < 35; index++) {
              await browser.tabs.create({url: 'about:blank', active: false, pinned: index === 0});
            }
          })().then(() => done(null), error => done(String(error)));
        """,
            script_args=[{key: data[key] for key in ("settings", "sidebar")}],
            sandbox=None,
        )
        assert error is None, error
        with self.driver.using_context("chrome"):
            opened = self.driver.execute_async_script(
                """
              const [id, done] = arguments;
              const legacyId = 'viewWebExtSidebar-' + id.replace(/[^a-z0-9_-]/g, '_');
              SidebarController.show(legacyId).then(() => done(true), error => done(String(error)));
            """,
                script_args=[addon_id],
                sandbox=None,
            )
        assert opened is True, opened

    def sidebar_layout(self):
        return self.sidebery("""
          const tab = doc.querySelector('.TabsPanel .Tab[data-active="true"]');
          const pinned = doc.querySelector('.PinnedTabsBar .Tab');
          const button = doc.querySelector('.TabsPanel .new-tab-btn');
          const scroll = doc.querySelector('.TabsPanel .ScrollBox > .scroll-container');
          if (!tab || !pinned || !button || !scroll) return null;
          const style = (element, pseudo) => sidebar.getComputedStyle(element, pseudo);
          const center = element => {
            const {x, y, width, height} = element.getBoundingClientRect();
            return [x + width / 2, y + height / 2];
          };
          return {
            width: sidebar.innerWidth,
            tabTitle: style(tab.querySelector('.title')).display,
            newTabLabel: style(button, '::after').content,
            newTabLabelOffset: parseFloat(style(button, '::after').marginLeft),
            scrollbar: style(scroll).scrollbarWidth,
            gutter: scroll.offsetWidth - scroll.clientWidth,
            overflowing: scroll.scrollHeight > scroll.clientHeight,
            scrollTop: scroll.scrollTop,
            centers: [
              [center(tab.querySelector('.fav')), center(tab.querySelector('.body'))],
              [center(pinned.querySelector('.fav')), center(pinned.querySelector('.body'))],
              [center(button.querySelector('svg')), center(button)],
            ],
          };
        """)

    def sidebar_collapse(self):
        self.mouse("#tabbrowser-tabbox")
        self.mode(COLLAPSE_SIDEBAR)
        try:
            self.until(
                lambda _: self.sidebar_layout(),
                message="Sidebery did not render",
            )
            # Wait for Firefox's animated browser width to settle before measuring the favicon.
            self.until(
                lambda _: self.chrome("""
              const panel = document.querySelector('#sidebar');
              const stack = document.querySelector('.sidebar-browser-stack');
              return Math.abs(panel.clientWidth - stack.clientWidth) <= 1;
            """),
                message="Sidebar did not collapse to the width of its rail",
            )
            self.until(
                lambda _: (
                    (self.sidebar_layout() or {}).get("width", 1000) <= 52
                ),
                message="Sidebery did not render at the collapsed width",
            )
            compact = self.sidebar_layout()
            assert compact["width"] <= 52 and compact["overflowing"], compact
            assert (
                compact["tabTitle"] == "none"
                and compact["newTabLabel"] == "none"
            ), compact
            assert compact["scrollbar"] == "none" and compact["gutter"] == 0, (
                compact
            )
            for name, (icon, body) in zip(
                ("active tab", "pinned tab", "New Tab"),
                compact["centers"],
                strict=True,
            ):
                assert abs(icon[0] - compact["width"] / 2) <= 0.5, (
                    name,
                    icon,
                    body,
                    compact,
                )
                assert abs(icon[1] - body[1]) <= 0.5, (
                    name,
                    icon,
                    body,
                    compact,
                )
            print(
                f"Sidebar collapsed to {compact['width']} CSS px with centered icons"
            )
            self.screenshot("sidebar-collapsed")

            self.mouse("#sidebar-box")
            self.until(
                lambda _: self.chrome("""
              const sidebar = document.querySelector('#sidebar');
              return Math.abs(sidebar.clientWidth - parseFloat(
                getComputedStyle(sidebar).getPropertyValue('--uc-sidebar-hover-width')
              )) <= 1;
            """),
                message="Hover did not expand the sidebar",
            )
            self.until(
                lambda _: (self.sidebar_layout() or {}).get("width", 0) > 52,
                message="Sidebery did not render at the expanded width",
            )
            expanded = self.sidebar_layout()
            assert expanded["width"] > 52 and expanded["tabTitle"] != "none", (
                expanded
            )
            assert (
                expanded["newTabLabel"] == '"New Tab"'
                and expanded["newTabLabelOffset"] >= 26
            ), expanded
            assert expanded["scrollbar"] == "thin", expanded
            if sys.platform != "darwin":
                assert expanded["gutter"] > 0, expanded
            self.screenshot("sidebar-expanded")
            self.mouse("#sidebar")
            self.scroll_down()
            self.until(
                lambda _: self.sidebar_layout()["scrollTop"] > 0,
                message="The wheel did not scroll Sidebery",
            )
            self.mouse("#tabbrowser-tabbox")
            self.until(
                lambda _: self.sidebar_layout()["width"] == compact["width"],
                message="Mouseout did not recollapse Sidebery",
            )
            assert self.sidebar_layout()["tabTitle"] == "none"
        finally:
            self.mode("")

    def sidebar_hidden(self):
        self.mouse("#tabbrowser-tabbox")
        self.mode(HIDE_SIDEBAR)
        try:

            def sidebar_right_edge(_):
                return self.chrome(
                    "return document.querySelector('#sidebar').getBoundingClientRect().right;"
                )

            self.until(
                lambda driver: sidebar_right_edge(driver) <= 8,
                message="Sidebar did not slide offscreen",
            )
            self.mouse("#sidebar-box", anchor=(0.875, 0.5))
            self.until(
                lambda driver: sidebar_right_edge(driver) > 140,
                message="Sidebar did not reveal at the screen edge",
            )
            self.screenshot("sidebar-revealed-from-edge")
            self.mouse("#tabbrowser-tabbox")
            self.until(
                lambda driver: sidebar_right_edge(driver) <= 8,
                message="Sidebar did not hide on mouseout",
            )
        finally:
            self.mode("")

    def toolbar_geometry(self):
        return self.chrome("""
          const nav = document.querySelector('#nav-bar');
          const tabs = document.querySelector('#TabsToolbar');
          const toolbox = document.querySelector('#navigator-toolbox');
          return {
            top: nav.getBoundingClientRect().top,
            bottom: nav.getBoundingClientRect().bottom,
            toolbox: getComputedStyle(toolbox).position,
            tabs: getComputedStyle(tabs).display,
          };
        """)

    def navbar_hover(self):
        self.driver.navigate(self.page)
        self.mouse("#tabbrowser-tabbox", click=True)
        assert self.toolbar_geometry()["tabs"] == "none", (
            self.toolbar_geometry()
        )
        self.mode(HIDE_NAVBAR)
        try:
            self.until(
                lambda _: self.toolbar_geometry()["bottom"] <= 0,
                message="Navbar did not hide",
            )
            self.mouse("#navigator-toolbox", anchor=(0.5, 0.875))
            self.until(
                lambda _: self.toolbar_geometry()["top"] >= 0,
                message="Navbar did not reveal on hover",
            )
            assert self.toolbar_geometry()["toolbox"] == "absolute", (
                self.toolbar_geometry()
            )
            self.screenshot("navbar-floating")
            self.mouse("#tabbrowser-tabbox")
            self.until(
                lambda _: self.toolbar_geometry()["bottom"] <= 0,
                message="Navbar did not hide after mouseout",
            )
        finally:
            self.mode("")

    def url_popup(self):
        self.driver.navigate(self.page)
        for floating in (True, False):
            self.pref("uc.tweak.urlbar.not-floating", not floating)
            try:
                self.mouse("#tabbrowser-tabbox", click=True)
                self.key("accel+l")
                self.until(
                    lambda _: self.chrome(
                        "return document.activeElement === gURLBar.inputField;"
                    ),
                    message="The location shortcut did not focus the URL input",
                )
                self.type_text("potatofox.invalid")
                result = self.until(
                    lambda _: self.chrome("""
                  const bar = document.querySelector('#urlbar');
                  if (!gURLBar.view.isOpen || gURLBar.value !== 'potatofox.invalid') return null;
                  const rect = bar.getBoundingClientRect();
                  const field = gURLBar.inputField;
                  const {x, y, width, height} = field.getBoundingClientRect();
                  const hit = document.elementFromPoint(x + width / 2, y + height / 2);
                  return {
                    position: getComputedStyle(bar).position,
                    centerDelta: rect.x + rect.width / 2 - innerWidth / 2,
                    topDelta: rect.top - innerHeight * 0.2,
                    focused: document.activeElement === field,
                    inputHit: hit === field,
                    hit: hit?.id || hit?.localName,
                  };
                """),
                    message="Typing after the location shortcut did not open the URL popup",
                )
                assert result["focused"] and result["inputHit"], result
                if floating:
                    assert result["position"] == "fixed", result
                    assert (
                        abs(result["centerDelta"]) <= 1
                        and abs(result["topDelta"]) <= 1
                    ), result
                else:
                    assert result["position"] != "fixed", result
                self.screenshot(
                    "url-popup-floating" if floating else "url-popup-docked"
                )
                self.key("Escape")
                self.until(
                    lambda _: self.chrome("return !gURLBar.view.isOpen;"),
                    message="Escape did not close the URL popup",
                )
            finally:
                self.pref("uc.tweak.urlbar.not-floating", False)

    def findbar(self):
        self.driver.navigate(self.page)
        for bottom in (False, True):
            self.pref("uc.tweak.findbar.bottom", bottom)
            try:
                self.mouse("#tabbrowser-tabbox", click=True)
                self.key("accel+f")
                self.until(
                    lambda _: self.chrome("""
                  const bar = document.querySelector('findbar:not([hidden])');
                  return !!bar && !bar._startFindDeferred && document.activeElement === bar._findField;
                """),
                    message="The Find shortcut did not finish focusing the Find input",
                )
                self.type_text(SEARCH_TERM)
                result = self.until(
                    lambda _: self.chrome("""
                  const bar = document.querySelector('findbar:not([hidden])');
                  if (!bar || !bar._foundMatches?.value) return null;
                  // The native opening transition still moves the bottom bar after matches appear.
                  if (bar.getAnimations().some(animation =>
                    animation.transitionProperty === 'margin-bottom' &&
                    (animation.pending || animation.playState === 'running')
                  )) return null;
                  const browser = gBrowser.selectedBrowser.getBoundingClientRect();
                  const box = bar.getBoundingClientRect();
                  const css = getComputedStyle(bar);
                  return {
                    top: box.top - browser.top, bottom: browser.bottom - box.bottom,
                    left: box.left - browser.left, right: browser.right - box.right,
                    value: bar._findField.value, matches: bar._foundMatches.value,
                    position: css.position, zIndex: css.zIndex,
                  };
                """),
                    message="The Find bar did not finish opening and report matches",
                )
                assert (
                    result["value"] == SEARCH_TERM
                    and "of 2" in result["matches"]
                ), result
                assert (
                    result["position"] == "absolute"
                    and int(result["zIndex"]) > 0
                ), result
                assert all(
                    abs(result[edge] - 4) <= 1
                    for edge in (
                        "left",
                        "right",
                        "bottom" if bottom else "top",
                    )
                ), result
                self.screenshot("findbar-bottom" if bottom else "findbar-top")
                self.key("Escape")
                self.until(
                    lambda _: self.chrome(
                        "return !document.querySelector('findbar:not([hidden])');"
                    ),
                    message="Escape did not close the Find bar",
                )
            finally:
                self.pref("uc.tweak.findbar.bottom", None)

    def borderless(self):
        self.driver.navigate(self.page)
        self.chrome("SidebarController.hide();")
        try:
            for borderless, expected in ((True, 0), (False, 6)):
                self.pref("uc.tweak.borderless", borderless)

                def insets_match(_, expected=expected):
                    insets = self.chrome("""
                      const outer = document.querySelector('#browser').getBoundingClientRect();
                      const page = gBrowser.selectedBrowser.getBoundingClientRect();
                      return [page.left - outer.left, outer.right - page.right, outer.bottom - page.bottom];
                    """)
                    return all(abs(inset - expected) <= 1 for inset in insets)

                self.until(
                    insets_match,
                    message=f"Content did not settle with {expected} CSS px insets",
                )
                self.screenshot(
                    "content-borderless" if borderless else "content-bordered"
                )
        finally:
            self.pref("uc.tweak.borderless", True)

    def pdf_viewer(self, path):
        self.driver.navigate(path.as_uri())

        def layout(_):
            return self.driver.execute_script("""
              const page = document.querySelector('#viewer .page');
              if (!page?.querySelector('canvas')) return null;
              const toolbar = getComputedStyle(document.querySelector('#toolbarContainer'));
              const viewer = getComputedStyle(document.querySelector('#viewerContainer'));
              return {width: page.getBoundingClientRect().width, position: toolbar.position,
                      top: viewer.top, margin: toolbar.marginTop, radius: toolbar.borderTopLeftRadius};
            """)

        before = self.until(
            layout, message="Firefox did not render the PDF fixture"
        )
        assert before["position"] == "sticky" and before["top"] == "0px", (
            before
        )
        assert before["margin"] == "4px" and before["radius"] == "5px", before
        self.driver.find_element(
            "css selector", "#zoomInButton, #zoomIn"
        ).click()
        self.until(
            lambda driver: (
                (layout(driver) or {}).get("width", 0) > before["width"]
            ),
            message="PDF zoom did not enlarge the rendered page",
        )
        self.screenshot("pdf-viewer")

    def solarized(self):
        for dark, frame, surface, accent in (
            (
                False,
                "rgb(238, 232, 213)",
                "rgb(253, 246, 227)",
                "rgb(38, 139, 210)",
            ),
            (True, "rgb(7, 54, 66)", "rgb(0, 43, 54)", "rgb(133, 153, 0)"),
        ):
            self.pref("ui.systemUsesDarkTheme", int(dark))
            try:
                self.until(
                    lambda _, dark=dark: (
                        self.chrome(
                            "return matchMedia('(prefers-color-scheme: dark)').matches;"
                        )
                        == dark
                    ),
                    message="Firefox did not switch color schemes",
                )
                colors = self.chrome("""
                  const color = selector => getComputedStyle(document.querySelector(selector)).backgroundColor;
                  return {toolbar: color('#nav-bar'), menu: color('#appMenu-popup')};
                """)
                assert colors == {"toolbar": frame, "menu": surface}, colors
                sidebar = self.until(
                    lambda _, dark=dark: self.sidebery(
                        """
                  if (sidebar.matchMedia('(prefers-color-scheme: dark)').matches !== arguments[0]) return null;
                  const tab = doc.querySelector('.Tab[data-active="true"] .body');
                  if (!tab) return null;
                  return {frame: sidebar.getComputedStyle(doc.querySelector("#root")).backgroundColor,
                          tab: sidebar.getComputedStyle(tab).backgroundColor,
                          outline: sidebar.getComputedStyle(tab).boxShadow};
                """,
                        dark,
                    ),
                    message="Sidebery did not switch color schemes",
                )
                assert (
                    sidebar["frame"] == frame
                    and sidebar["tab"] == surface
                    and accent in sidebar["outline"]
                ), sidebar
                self.mouse("#PanelUI-menu-button", click=True)
                self.until(
                    lambda _: self.chrome(
                        "return document.querySelector('#appMenu-popup').state === 'open';"
                    ),
                    message="Firefox menu did not open",
                )
                self.screenshot(
                    "solarized-dark" if dark else "solarized-light"
                )
                self.key("Escape")
                self.until(
                    lambda _: self.chrome(
                        "return document.querySelector('#appMenu-popup').state === 'closed';"
                    ),
                    message="Firefox menu did not close",
                )
            finally:
                self.pref("ui.systemUsesDarkTheme", None)

    def extension_shortcuts(self, xpi):
        # Firefox binds function keys by keycode, independent of keyboard layout.
        cases = (
            ("F8", COLLAPSE_SIDEBAR),
            ("F9", HIDE_NAVBAR),
            ("F10", HIDE_SIDEBAR),
        )
        addon_id = Addons(self.driver).install(str(xpi), temp=True)
        options = self.chrome(
            """
          return WebExtensionPolicy.getByID(arguments[0]).getURL('options/options.html');
        """,
            addon_id,
        )
        self.driver.navigate(options)
        error = self.driver.execute_async_script(
            """
          const [keys, done] = arguments;
          (async () => {
            const {toggles} = await browser.storage.local.get('toggles');
            for (const [index, key] of keys.entries()) {
              toggles[index].enabled = true;
              toggles[index].default_state = false;
              await browser.commands.update({name: String(index + 1), shortcut: `Ctrl+Shift+${key}`});
            }
            await browser.storage.local.set({toggles, allowMultiple: true});
          })().then(() => done(null), error => done(String(error)));
        """,
            script_args=[[key for key, _ in cases]],
            sandbox=None,
        )
        assert error is None, error

        # The extension initializes its per-window toggle state when a window opens.
        initial_window = self.driver.current_window_handle
        self.driver.switch_to_window(
            self.driver.open(type="window", focus=True)["handle"]
        )
        try:
            self.driver.navigate(options)

            def toggle_window_is_ready(_):
                ready = self.driver.execute_async_script(
                    """
                  const done = arguments[0];
                  Promise.all([browser.windows.getCurrent(), browser.storage.session.get()])
                    .then(([{id}, {lastWindowId, perWindowToggles}]) =>
                      done(lastWindowId === id && !!perWindowToggles?.has(id)),
                      error => done(String(error)));
                """,
                    sandbox=None,
                )
                assert isinstance(ready, bool), ready
                return ready

            self.until(
                toggle_window_is_ready,
                message="Toggle Extended did not initialize the focused test window",
            )
            self.driver.navigate(self.page)
            markers = ""
            modifier = "Command" if sys.platform == "darwin" else "Ctrl"
            for key, marker in cases:
                self.key(f"accel+shift+{key}")
                markers += marker
                self.until(
                    lambda _, prefix=markers: self.chrome(
                        """
                  return document.documentElement.getAttribute('titlepreface') === arguments[0];
                """,
                        prefix,
                    ),
                    message=f"Toggle Extended did not apply the shortcut {modifier}+Shift+{key}",
                )
            assert self.toolbar_geometry()["toolbox"] == "absolute", (
                self.toolbar_geometry()
            )
            self.screenshot("toggle-extension-shortcuts")
        finally:
            self.driver.close()
            self.driver.switch_to_window(initial_window)


def write_pdf_fixture(path):
    # One page with a filled rectangle so the viewer has something to paint.
    stream = b"0.149 0.545 0.824 rg 45 45 120 175 re f\n"
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Count 1 /Kids [3 0 R] >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 210 265] /Contents 4 0 R >>",
        f"<< /Length {len(stream)} >>\nstream\n".encode()
        + stream
        + b"endstream",
    ]
    pdf = bytearray(b"%PDF-1.4\n")
    offsets = []
    for number, obj in enumerate(objects, 1):
        offsets.append(len(pdf))
        pdf.extend(f"{number} 0 obj\n".encode() + obj + b"\nendobj\n")
    xref = len(pdf)
    pdf.extend(b"xref\n0 5\n0000000000 65535 f \n")
    for offset in offsets:
        pdf.extend(f"{offset:010d} 00000 n \n".encode())
    pdf.extend(
        f"trailer\n<< /Size 5 /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    )
    path.write_bytes(pdf)


def run_gui(args, tmp):
    profile = tmp / "profile"
    profile.mkdir()
    shutil.copytree(
        REPO / "chrome",
        profile / "chrome",
        ignore=shutil.ignore_patterns("overrides.css"),
    )
    if args.collapsed_width:
        (profile / "chrome" / "overrides.css").write_text(
            f":root {{ --uc-sidebar-width: {args.collapsed_width}px !important; }}\n"
        )
    driver = Marionette(port=0, socket_timeout=20, startup_timeout=25)
    prefs = {
        "marionette.port": driver.port,
        "browser.shell.checkDefaultBrowser": False,
        "browser.startup.homepage_override.mstone": "ignore",
        "widget.gtk.overlay-scrollbars.enabled": False,
        "layout.css.devPixelsPerPx": str(args.scale),
    }
    test_prefs = "\n".join(
        f"user_pref({json.dumps(name)}, {json.dumps(value)});"
        for name, value in prefs.items()
    )
    (profile / "user.js").write_text(
        (REPO / "user.js").read_text() + "\n" + test_prefs + "\n"
    )
    page = tmp / "find-fixture.html"
    page.write_text(
        f"<!doctype html><title>PotatoFox test page</title><h1>PotatoFox test page</h1><p>{SEARCH_TERM}</p><p>{SEARCH_TERM}</p>"
    )
    pdf = tmp / "pdf-fixture.pdf"
    write_pdf_fixture(pdf)
    env = {
        **os.environ,
        "MOZ_REMOTE_ALLOW_SYSTEM_ACCESS": "1",
        "XDG_CONFIG_HOME": str(tmp / "config"),
        "XDG_CACHE_HOME": str(tmp / "cache"),
    }
    if sys.platform == "linux":
        env.update(GDK_BACKEND="x11", MOZ_ENABLE_WAYLAND="0")
    browser_args = [
        args.firefox,
        "--no-remote",
        "--profile",
        str(profile),
        "--marionette",
        "--width",
        "1000",
        "--height",
        "700",
        "about:blank",
    ]
    if sys.platform == "darwin":
        browser_args.append("-foreground")
    with (args.artifacts / "firefox.log").open("w") as log:
        proc = subprocess.Popen(browser_args, env=env, stdout=log, stderr=log)
        try:
            driver.start_session()
            print(
                f"Firefox {driver.session['browserVersion']}, {args.scale}× scale, {args.input_backend} input"
            )
            gui = FirefoxGUI(driver, args.artifacts, page, args.input_backend)
            gui.install_sidebery(args.sidebery.resolve())
            failures = []
            tests = {
                "sidebar_collapse": gui.sidebar_collapse,
                "sidebar_hidden": gui.sidebar_hidden,
                "solarized": gui.solarized,
                "navbar_hover": gui.navbar_hover,
                "url_popup": gui.url_popup,
                "findbar": gui.findbar,
                "borderless": gui.borderless,
                "pdf_viewer": lambda: gui.pdf_viewer(pdf),
            }
            if args.toggle:
                tests["extension_shortcuts"] = lambda: gui.extension_shortcuts(
                    args.toggle.resolve()
                )
            for name, test in tests.items():
                try:
                    test()
                except Exception:  # noqa: BLE001 - capture a failed check and run the remaining cases.
                    failures.append(name)
                    print(f"FAIL: {name}", flush=True)
                    traceback.print_exc()
                    try:
                        gui.screenshot(f"failure-{name}")
                    except (
                        OSError,
                        subprocess.SubprocessError,
                        MarionetteException,
                    ) as error:
                        print(f"Screenshot failed: {error}")
                else:
                    print(f"PASS: {name}", flush=True)
            return int(bool(failures))
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=10)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sidebery", type=Path, help="Path to the Sidebery XPI")
    parser.add_argument(
        "artifacts",
        type=Path,
        help="Directory for screenshots and Firefox output",
    )
    parser.add_argument(
        "--firefox", default="firefox", help="Firefox executable"
    )
    parser.add_argument(
        "--input-backend",
        choices=("x11", "firefox"),
        default="firefox" if sys.platform == "darwin" else "x11",
        help="Use desktop X11 input or Firefox test events",
    )
    parser.add_argument(
        "--toggle",
        type=Path,
        help="Path to the Userchrome Toggle Extended XPI",
    )
    parser.add_argument("--scale", type=float, default=1.0)
    parser.add_argument(
        "--collapsed-width",
        type=int,
        help="Override the collapsed sidebar width in CSS pixels",
    )
    args = parser.parse_args()
    args.artifacts.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="potatofox-gui-") as directory:
        return run_gui(args, Path(directory))


if __name__ == "__main__":
    raise SystemExit(main())
