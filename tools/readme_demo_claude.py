#!/usr/bin/env python3
"""The terminal of the README demo's last scene (tools/readme_demo.py), laid
out as a Claude Code session: a request typed at a prompt, what the assistant
says, and each command it runs with what it prints. It is a stand-in, not
Claude Code: the words the assistant says are written here. The `ynote`
commands are real: each runs against the Ynote of the demo and prints what it
prints, and the reply of `ynote wait` is whatever was written in the note.
"""
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
YNOTE = [sys.executable, os.path.join(ROOT, 'ynote.py')]
FLOW = os.path.join(ROOT, 'tools', 'readme_demo_flow.svg')
ASKED = 'which of these is true on your board?'
STEP = f"""**Step 1: the order.** The deserializer locks link B first. The sensor then asks for its clock.

```bash title="dmesg"
deserializer 3-0029: link B locked
sensor 4-001a: no MCLK on link B
sensor 4-001a: probe deferred
```

**Your turn:** {ASKED}

- [ ] Link B is up
- [ ] MCLK enabled
"""
NEXT = """**Step 2: the provider.** The sensor asked for `24 MHz` and got none: the clock provider is not enabled yet.
"""
WHITE, GREEN, DIM, RESET = '\033[97m', '\033[92m', '\033[2m', '\033[0m'


def say(text):
    print(f'{WHITE}●{RESET} {text}\n', flush=True)
    time.sleep(0.5)


def run(shown, args, text=None, more='', hold=0.3):
    """The command as the assistant's tool call shows it, run for real, and
    what it printed."""
    print(f'{GREEN}●{RESET} Bash({shown})', flush=True)
    print(f'  {DIM}⎿  Running…{RESET}', end='', flush=True)
    out = subprocess.run(YNOTE + args, input=text, capture_output=True, text=True).stdout.strip()
    print('\r\033[2K', end='')
    lines = out.splitlines() or ['(No content)']
    print(f'  {DIM}⎿{RESET}  ' + '\n     '.join(lines))
    if more:
        print(f'     {DIM}{more}{RESET}')
    print(flush=True)
    time.sleep(hold)


def main():
    print(f'{WHITE}✻ Claude Code{RESET}\n', flush=True)
    request = input(f'{WHITE}>{RESET} ')
    print()
    say("I'll draw the probe order, then explain it in a note.")
    run('ynote new "Probe order" --size 408 440 --at 24 24 <<< \'![Probe order](flow.svg)\'',
        ['new', 'Probe order', '--size', '408', '440', '--at', '24', '24'], text=f'![Probe order]({FLOW})\n')
    run('ynote new "Why it defers" --size 420 472 --at 438 24 <<\'EOF\'',
        ['new', 'Why it defers', '--size', '420', '472', '--at', '438', '24'], text=STEP, more='… +12 lines')
    run(f'ynote select "Why it defers" "{ASKED}"', ['select', 'Why it defers', ASKED])
    run('ynote wait "Why it defers" --ask "What do you think?"',
        ['wait', 'Why it defers', '--ask', 'What do you think?'], hold=3.2)  # what came back, to be read
    say('So MCLK is off, and the sensor wants 24 MHz. Step 2 shows who should provide it.')
    run('ynote append "Why it defers" <<\'EOF\'', ['append', 'Why it defers'], text=NEXT, more='… +1 line')
    run('ynote select "Why it defers" "Step 2: the provider."', ['select', 'Why it defers', 'Step 2: the provider.'])
    input(f'{WHITE}>{RESET} ')


if __name__ == '__main__':
    main()
