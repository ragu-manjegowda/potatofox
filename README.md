# potatofox

[Ragu`s Maintained Copy of Potatofox](https://codeberg.org/da157/potatofox)

a firefox and sidebery css theme.

> [!note]
> only linux is supported, macos and windows should work but may have
> issues.

## features

- collapsing vertical tabs using sidebery
- pop-up arc-like urlbar
- option to hide the navbar
- ability to remove borders around webpage for an ultra minimal experience
- general visual enhancements
- custom svg icons for some extensions
- support for vertical tabs on the left or right
- tons for blur and translucency

## screenshots

### With both

<p align="center">
  <img src="./media/sidebar-urlbar.png" width="900" alt="Potatofox with sidebar and urlbar" title="With both">
</p>

### With sidebar

<p align="center">
  <img src="./media/floating-sidebar.png" width="900" alt="Potatofox with floating sidebar" title="With sidebar">
</p>

### With urlbar

<p align="center">
  <img src="./media/floating-urlbar.png" width="900" alt="Potatofox with floating urlbar" title="With urlbar">
</p>

### With neither

<p align="center">
  <img src="./media/no-sidebar-no-urlbar.png" width="900" alt="Potatofox with no sidebar and no urlbar" title="With neither">
</p>

## themes

potatofox ships with an os-agnostic solarized theme in `chrome/userChrome.css`.
it uses the solarized palette from the alacritty themes and switches between
light and dark with firefox's system theme state via `light-dark(...)`.

- light mode uses the solarized light palette with blue accents (`#268bd2`)
- dark mode uses the solarized dark palette with green accents (`#859900`)
- customize colors by editing the `--uc-solarized-*` variables in `chrome/userChrome.css`
- disable the built-in theme by adding `user_pref("uc.theme.no-solarized", true);` to `user.js`
- external firefox theme extensions may conflict with these local chrome colors
- the sidebery config ships with color scheme set to `system` (auto light/dark) so
  the solarized sidebar colors resolve correctly (required on macos). if you disable
  the built-in theme and use a different firefox theme, set sidebery settings > appearance >
  color scheme back to `firefox` so sidebery follows that theme instead

## install instructions

extension:

- [sidebery](https://addons.mozilla.org/en-us/firefox/addon/sidebery)
- [userchrome toggle extended](https://addons.mozilla.org/en-us/firefox/addon/userchrome-toggle-extended)
- [firefox color](https://addons.mozilla.org/en-us/firefox/addon/firefox-color) (optional)

open the [releases tab](https://codeberg.org/da157/potatofox/releases) and download the correct release for your version of firefox
(urlbar > about:support > application basics > version). then copy the chrome directory
and user.js file into your firefox profiles directory
(about:support > application basics > profile directory), then restart firefox.

<details><summary>advanced (cli) install (macos/linux)</summary>

#### using git

```bash
git clone https://codeberg.org/da157/potatofox.git
cd potatofox
ln -sr user.js chrome ~/.mozilla/firefox/<profile> # linux

# macos: the content sandbox cannot load userContent.css through an external
# chrome symlink, so link user.js but copy the chrome directory.
profile="$HOME/Library/Application Support/Firefox/Profiles/<profile>"
ln -s "$PWD/user.js" "$profile/user.js"
mkdir -p "$profile/chrome"
cp -R chrome/. "$profile/chrome/"
```

On macOS, repeat the `cp -R` command after changing or updating PotatoFox.

#### using [nyoom](https://github.com/ryanccn/nyoom)

```bash
nyoom profile <profile-dir>
nyoom add codeberg:da157/potatofox
nyoom switch potatofox
```

> [!note]
> make sure to install the required extensions.

</details>

## post install

- import sidebery config (sidebery settings > help > import addon data)
- import firefox color [theme](https://color.firefox.com/?theme=xqaaaajlbaaaaaaaaabbqyhm849scicxcucpx38okricm6da8pg5gi-drbs7fiefluzdswxwyuhmskhz2pprk_lvzgtf44fp7vnvxujpkkmjvowqsihdk22u1zg2egdmynmx_0okj3h6sapxy3iyq4dsjp5wxsjae_-1mtfwgrdmsdoscoijqwjmgbopoyezc-rlltczgrdec_ybcl7rnqk6talv9hrkp2vkgfddbs2rhmpkmp4ntmrarv5vn93xej36dj4pjls8lr2xw5gejnc2ynldh0ltcv_docqu1k6c8gqp4wdfykereqqmlzlot6aycj_r86a_oadsjnzxh2qs7opwswemt1d06l1xq2dyeabxh9ztifsky5cury2m6x_epyax9nybjgeiensjyqdtye4ssm-vvysrkhhtfwcmzpvjidgaiaftrbal5lonnlhf9s7kku6o9y9kvvr2zcff2v6tyspyu0plozefn9_9cznq4yy1eac1ciaw-_h5rghx3pdhdfrzk6gsi1tw-illtdydu8f1rvkzrjnxgle0yzdpy6-qm0ihykgrx6ulvurtm_5nv9wkmf0ueizsabe_abxh8cr_0f-fxa) (optional)
- about:addons (url) > userchrome toggle extended preferences >
  general settings > allow multiple styles to be active together, apply changes

> [!warning]
> some websites with a white background will have an incorrect background, this
> can be fixed by using [dark reader](https://addons.mozilla.org/firefox/addon/darkreader/)
> or by removing `browser.tabs.allow_transparent_browser` from `user.js`.
> this only applies when not using the built-in solarized theme; solarized sets
> an opaque `--uc-content-bg`, so transparent content is disabled and this issue
> does not occur.

> [!tip]
> on linux there may be extra padding before/after the window controls, this can
> be fixed by changing line 36-38 in `chrome/vars.css`

> [!tip]
> if fingerprinting is a concern for you, i recommend enabling `uc.tweak.no-custom-icons`
> and removing `svg.context-properties.content.enabled` from `user.js`

### recommended userchrome toggle extended settings

<div align="center">
<img src="./media/uc_toggle_settings.png" width="600" alt="userchrome toggle settings">
</div>

### about:config tweaks

| setting                      | description                                                                                                                          |
| ---------------------------- | ------------------------------------------------------------------------------------------------------------------------------------ |
| uc.tweak.borderless          | removes margins around the webpage                                                                                                   |
| uc.tweak.borderless.no-round | don't round corners of browser contents when in borderless mode
| uc.tweak.no-custom-icons     | don't apply custom monochrome icons for some extensions                                                                              |
| uc.tweak.no-window-controls  | removes window controls                                                                                                              |
| uc.tweak.no-panel-hint       | hide the small bars showing location of hidden panels                                                                                |
| uc.tweak.no-animations       | disable animations added by this theme                                                                                               |
| uc.tweak.urlbar.not-floating | urlbar no longer floats in center of window when focused                                                                             |
| uc.tweak.findbar.bottom      | moves findbar to bottom of webpage (causes it to not be visible when devtools are active on bottom)                                  |
| sidebar.position_start       | controls if the sidebar is on the left or right                                                                                      |
| uc.tweak.sidebar.short       | makes sidebar shorter when hovering (140px)                                                                                          |
| uc.tweak.sidebar.wide        | makes sidebar wider when hovering (200px)                                                                                            |
| uc.tweak.sidebar.header      | show sidebar header                                                                                                                  |
| uc.tweak.sidebery.big-pinned | pinned tabs look like buttons, like arc's pinned tabs (make sure to set sidebery settings > tabs > pinned tabs > show titles is off) |
| uc.tweak.sidebery.top-navbar | move sidebery's navbar to the top of the sidebar                                                                                     |
| uc.tweak.no-blur             | remove blur and translucency from background of sidebery, navbar, urlbar, etc                                                                              |
| uc.tweak.translucency        | experimental translucent window background                                                                                           |

### advanced configuration

the variables used by the theme are in `vars.css` and `userchrome.css` (colors). if
you would like to ensure there aren't git conflicts you can add a `overrides.css`
file in the `chrome` directory and override the variables from `vars.css` in there (using
`!important;` is necessary). keep in mind the theme defaults to using `uidensity="compact"`,
so you will want to change the variables inside there.

## GUI tests

GitHub Actions runs Firefox in an isolated Arch Linux container under Xvfb and
directly on a macOS runner. The Arch checks run offline at 1× and at 1.6×.
The scaled configuration sets `--uc-sidebar-width` to `46px`. The macOS job uses
Firefox's own test events and captures screenshots of its browser window.
Both platforms verify the pinned Sidebery 5.7.0 and Userchrome Toggle Extended
2.0.1 downloads.

The suite checks sidebar centering, expansion and scrolling, toolbar hover,
floating and docked URL popups, top and bottom Find bars, light and dark
Solarized colors, content margins, PDF controls, and extension shortcuts.
Each configuration uploads screenshots and logs as a `firefox-gui-*` artifact.

The local Linux runner uses Firefox, Xvfb, xdotool, maim, and `marionette-driver==3.8.0`.

```bash
xvfb-run -a -s '-screen 0 1600x1000x24' \
  python -B -u scripts/gui-firefox.py /path/to/sidebery.xpi /tmp/firefox-gui \
  --toggle /path/to/userchrome-toggle-extended.xpi --scale 1.6 --collapsed-width 46
```

On macOS, run the Python command directly with `--firefox /Applications/Firefox.app/Contents/MacOS/firefox`.

## inspo

[kikaraage](https://github.com/kikaraage/arcwtf) - arcwtf

[shina-sg](https://github.com/shina-sg/shina-fox) - shina-fox

[artsyfriedchicken](https://github.com/artsyfriedchicken/edgyarc-fr) - edgyarc-fr

[naezer](https://github.com/naezr/shyfox) - shyfox

## mirrors

currently potatofox is available on [codeberg](https://codeberg.org/da157/potatofox) (main)
and [tangled](https://tangled.org/da157.id/potatofox) and [git.gay](https://git.gay/awwpotato/potatofox) (mirrors)

## license

the source code of this project is subject to the terms of the [mplv2.0](https://www.mozilla.org/en-us/mpl/2.0/) license.
all documentation and images included as part of this readme are licensed under [cc by-sa](https://creativecommons.org/licenses/by-sa/4.0/).
