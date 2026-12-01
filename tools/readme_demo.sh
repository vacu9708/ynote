#!/usr/bin/env bash
# Record the README's demo (tools/readme_demo.py) in the end-to-end test
# image, with a terminal and ffmpeg added: on a virtual desktop with a window
# manager and a compositing manager, Ynote from this checkout is driven with
# real input and recorded. Writes assets/ynote-demo.gif.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# The test image, with a terminal for Run to open and ffmpeg to record. Kept
# out of the test image, whose tests expect no terminal; built once, then
# taken from Docker's cache.
docker build -q -t ynote-demo - >/dev/null <<'END'
FROM ynote-e2e:26.04
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends xterm ffmpeg \
    && rm -rf /var/lib/apt/lists/*
END
# Named as the prompt the demo shows, you@laptop, which $HOSTNAME prints.
docker run --rm --init --hostname laptop -v "$ROOT":/src -w /src ynote-demo bash -c '
    export XDG_RUNTIME_DIR="$(mktemp -d)" PYTHONDONTWRITEBYTECODE=1
    dbus-run-session -- bash -c "
        Xvfb :99 -screen 0 1024x720x24 -nolisten tcp >/dev/null 2>&1 &
        export DISPLAY=:99
        for _ in \$(seq 50); do
            python3 -c \"from Xlib import display; display.Display()\" 2>/dev/null && break
            sleep 0.1
        done
        openbox --config-file tests/e2e/openbox-rc.xml >/dev/null 2>&1 &
        # The desktop picture first: the compositing manager reads it as it starts.
        python3 -c \"from tools.readme_demo import set_background; set_background()\"
        xcompmgr -n >/dev/null 2>&1 &
        sleep 1
        python3 tools/readme_demo.py
    "
    chown "$(stat -c %u:%g /src)" assets/ynote-demo.gif
'
