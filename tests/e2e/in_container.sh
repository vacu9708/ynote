#!/usr/bin/env bash
# Inside the test container: install the package as a user would, start a
# desktop (X server, window manager, session bus with accessibility), and run
# the tests against it. Arguments go to pytest.
set -euo pipefail
VERSION="$(sed -n "s/^__version__ = '\(.*\)'$/\1/p" /src/ynote/__init__.py)"
if [ -d /snap/ynote/x1 ]; then
    # The snap, unpacked by run.sh, started as snapd starts a classic snap's
    # app: in place, with the SNAP variables set.
    ln -s x1 /snap/ynote/current
    cat > /usr/local/bin/ynote <<'END'
#!/bin/bash
export SNAP=/snap/ynote/current SNAP_NAME=ynote SNAP_REVISION=x1
export SNAP_DATA=/var/snap/ynote/x1 SNAP_COMMON=/var/snap/ynote/common
export SNAP_USER_DATA="$HOME/snap/ynote/x1" SNAP_USER_COMMON="$HOME/snap/ynote/common"
mkdir -p "$SNAP_USER_DATA" "$SNAP_USER_COMMON"
exec /snap/ynote/current/bin/ynote "$@"
END
    chmod 0755 /usr/local/bin/ynote
else
    dpkg -i "/src/dist/ynote_${VERSION}.deb" >/dev/null
fi
export XDG_RUNTIME_DIR="$(mktemp -d)"
# The desktop: GNOME's window manager, mutter, headless with Xwayland, as
# Ubuntu's; or, with E2E_WM=openbox, openbox on Xvfb.
export E2E_WM="${E2E_WM:-mutter}"
export PYTHONDONTWRITEBYTECODE=1
exec dbus-run-session -- bash -c '
    if [ "$E2E_WM" = mutter ]; then
        python3 -c "import sys; sys.path.insert(0, \"/src/tests/e2e\"); import gnome; gnome.as_ubuntu()"
        # Where Xwayland makes its socket, which mutter 42 (22.04) wants made.
        mkdir -p /tmp/.X11-unix && chmod 1777 /tmp/.X11-unix
        mutter --headless --wayland --virtual-monitor 1600x1000 \
            --wayland-display wayland-e2e >/tmp/mutter.log 2>&1 &
        for _ in $(seq 150); do
            number="$(sed -n "s/.*public X11 display :\([0-9]*\).*/\1/p" /tmp/mutter.log | head -1)"
            auth="$(ls "$XDG_RUNTIME_DIR"/.mutter-Xwaylandauth* 2>/dev/null | head -1)"
            [ -n "$number" ] && [ -n "$auth" ] && break
            sleep 0.1
        done
        export DISPLAY=":$number" XAUTHORITY="$auth"
        for _ in $(seq 100); do
            xprop -root _NET_SUPPORTING_WM_CHECK 2>/dev/null | grep -q window && break
            sleep 0.1
        done
    else
        Xvfb :99 -screen 0 1600x1000x24 -nolisten tcp >/dev/null 2>&1 &
        export DISPLAY=:99
        for _ in $(seq 50); do
            python3 -c "from Xlib import display; display.Display()" 2>/dev/null && break
            sleep 0.1
        done
        openbox --config-file /src/tests/e2e/openbox-rc.xml >/dev/null 2>&1 &
    fi
    # An input method with the Korean engine, as a Korean desktop has. Apps
    # take keys as before ibus was here, with the input of GTK itself, but in
    # the tests that type Korean through it (driver.App(ime=True)).
    ibus-daemon -drx --panel=disable >/dev/null 2>&1
    for _ in $(seq 50); do ibus engine hangul 2>/dev/null && break; sleep 0.1; done
    export IBUS_ADDRESS="$(ibus address)" GTK_IM_MODULE=gtk-im-context-simple
    sleep 0.5
    cd /src
    # All the tests, unless test files are named.
    paths=(tests/e2e)
    for arg in "$@"; do
        case "$arg" in tests/*) paths=() ;; esac
    done
    exec python3 -m pytest -p no:cacheprovider -q "${paths[@]}" "$@"
' bash "$@"
