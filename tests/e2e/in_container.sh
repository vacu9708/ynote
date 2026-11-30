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
export PYTHONDONTWRITEBYTECODE=1
exec dbus-run-session -- bash -c '
    Xvfb :99 -screen 0 1600x1000x24 -nolisten tcp >/dev/null 2>&1 &
    export DISPLAY=:99
    for _ in $(seq 50); do
        python3 -c "from Xlib import display; display.Display()" 2>/dev/null && break
        sleep 0.1
    done
    openbox --config-file /src/tests/e2e/openbox-rc.xml >/dev/null 2>&1 &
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
