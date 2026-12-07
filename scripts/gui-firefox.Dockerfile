FROM archlinux:latest

RUN set -eu; \
    for attempt in 1 2 3; do \
        pacman -Syu --noconfirm firefox maim python python-pip xdotool xorg-server-xvfb xorg-xauth && break; \
        test "$attempt" != 3 || exit 1; \
        sleep 10; \
    done; \
    python -m venv /opt/firefox-gui; \
    /opt/firefox-gui/bin/pip install --no-cache-dir marionette-driver==3.8.0; \
    pacman -Scc --noconfirm

ENV PATH="/opt/firefox-gui/bin:${PATH}"
