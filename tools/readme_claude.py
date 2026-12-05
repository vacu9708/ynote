#!/usr/bin/env python3
"""Render the README's picture of Claude Code at work, assets/ynote-claude.png,
from the real app in a virtual X server:

    tools/readme_screenshot.sh

(which runs this after the other pictures). Ynote from this checkout runs,
and the `ynote` command is run against it, in the order and with the options
Claude Code runs it when it explains something step by step: a pinned note
with a diagram, a note with the first step, a line pointed at, and a wait for
the user's reply, with a reply being written. The pictures cannot show
Claude Code itself; they show what it does to the notes.
"""
import json
import os
import subprocess
import sys
import threading

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tools import readme_screenshot as shots  # noqa: E402
from tools.readme_screenshot import GLib, capture, compose  # noqa: E402

ROOT = shots.ROOT
FIGURE = os.path.join(ROOT, 'tools', 'readme_claude.svg')
OUTPUT = os.path.join(ROOT, 'assets', 'ynote-claude.png')
FIGURE_NOTE = 'Probe order'
STEP_NOTE = 'Why the camera does not probe'
# The line Claude points at, and what the user is writing back.
POINTED = 'sensor 4-001a: no MCLK on link B'
QUESTION = 'Is the order clear so far?'
CHOICES = ('Got it', 'Again, slowly')
REPLY = 'Who should provide the MCLK here?'
STEP = f'''**Step 1: the order.** The deserializer locks link B first. The sensor then asks for its clock.

```bash title="dmesg"
deserializer 3-0029: link B locked
{POINTED}
sensor 4-001a: probe deferred
```

With no clock, the sensor returns `-EPROBE_DEFER`, and the kernel tries it again later.
'''
# The user coming to the reply box, which takes what they pointed at, and
# writing in it, as the box's own events.
WRITE_REPLY = """{
const box = document.querySelector('.reply-input');
box.focus();
box.value = %s;
box.dispatchEvent(new Event('input'));
}"""


def ynote(*args, text=None):
    return subprocess.run([sys.executable, os.path.join(ROOT, 'ynote.py'), *args], input=text,
                          capture_output=True, text=True, check=True).stdout


def on_main(call):
    """Run `call` in the app's thread, and wait for it."""
    done = threading.Event()
    out = []

    def run():
        out.append(call())
        done.set()
        return False
    GLib.idle_add(run)
    done.wait()
    return out[0]


def scene(app):
    ynote('new', FIGURE_NOTE, '--size', '600', '380', '--at', '80', '1000', text=f'![Probe order]({FIGURE})\n')
    ynote('set', FIGURE_NOTE, '--pin', '--color', 'blue')
    ynote('new', STEP_NOTE, '--size', '540', '520', '--at', '720', '1000', text=STEP)
    ynote('set', STEP_NOTE, '--pin')
    threading.Event().wait(2)
    ynote('select', STEP_NOTE, POINTED)
    waiting = subprocess.Popen([sys.executable, os.path.join(ROOT, 'ynote.py'), 'wait', STEP_NOTE,
                                '--ask', QUESTION, '--choices', *CHOICES],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    threading.Event().wait(2)
    def by_title(title):
        return next(w for w in app.notes.values() if w.title == title)

    on_main(lambda: shots.run_js(by_title(STEP_NOTE).view, WRITE_REPLY % json.dumps(REPLY)))
    threading.Event().wait(1.5)
    on_main(lambda: compose([capture(by_title(FIGURE_NOTE), by_title(STEP_NOTE))], OUTPUT))
    waiting.kill()
    on_main(app.quit_app)


def main():
    if not os.environ.get('DISPLAY'):
        sys.exit('run this under xvfb-run; see tools/readme_screenshot.sh')
    conf = os.path.join(shots.HOME, '.config', 'ynote')
    os.makedirs(os.path.join(conf, 'images'))
    start = shots.NoteBuilder().line('Notes').note('start', 'Notes', x=0, w=340, h=200, hidden=True)
    with open(os.path.join(conf, 'notes.json'), 'w') as f:
        json.dump([start], f)
    with open(os.path.join(conf, 'settings.json'), 'w') as f:
        json.dump({'autostart_done': True}, f)
    shots.desktop()
    app = shots.PostItApp()
    GLib.timeout_add(3000, lambda: threading.Thread(target=scene, args=(app,), daemon=True).start() and False)
    app.run([sys.argv[0]])


if __name__ == '__main__':
    main()
