#!/usr/bin/env python3
"""Record the README's demo, assets/ynote-demo.gif, from the real app:

    tools/readme_demo.sh

which runs it in the end-to-end test image, with a terminal and ffmpeg
added, on a virtual desktop with a window manager. Ynote from this checkout
opens sample notes with a throwaway HOME and is driven with real pointer and
key input, as the end-to-end tests drive it (tests/e2e/driver.py), while
ffmpeg records the screen.

It shows what the pictures cannot, what Ynote does as it is used, and
stands on its own where it is shared alone, so its notes hold what a note
holds most, inline code and links to a folder and a file too. A caption in
an empty part of a note says what each step is, and it pauses only where
the eye needs it, as before a small button is pressed or after a result
shows, and goes quickly elsewhere, so the GIF is brief and still followed. In order, it writes
a note from the start with its formats typed as Markdown and a screenshot
pasted, links to another with [[ and shows it by the link, runs a code
block in a terminal, copies one command with a double
click and pastes it there, collapses the block to a title and opens it
again, opens and folds an expand, hides a note and finds it from another
note, collapses a note to its title bar, and last has Claude Code explain
something in a note, drawn in the terminal by tools/readme_demo_claude.py,
a stand-in whose `ynote` commands are real: a diagram, a step, a question,
and a wait, which the user answers by adding a table to the note, selecting
in it, and replying; what comes back to the terminal is the command's own
output, and Claude Code writes the next step. Rerun it after a
visible change to what it shows.
"""
import os
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from tests.e2e.driver import (  # noqa: E402
    App, Input, center, find_all, name, quiet, role, settle, showing, wait_until)
from tests.e2e.web import WebNote, saved_blocks  # noqa: E402
from ynote.config import EXPAND_CLOSED, EXPAND_END, TABLE_MARKER  # noqa: E402
from ynote.convert import state_blocks  # noqa: E402

OUTPUT = os.path.join(ROOT, 'assets', 'ynote-demo.gif')
# The screen recorded, the notes and the terminal under them, and no more.
WIDTH, HEIGHT = 882, 800
FPS = 12
# The GIF plays at the pace the app was driven.
SPEED = 1.0
# A caption sits in an empty part of a note, below what the step works on, as
# a box centered on a place (x, y); only a step the screen does not explain
# has one, and it stays long enough to be read.
PASTE, LOW, FIGURE = (648, 352), (648, 412), (219, 414)
LEFT, TERMINAL_TOP = (219, 350), (219, 482)
CAPTION_COLOR = '0x1f2430'
CAPTION_FONT = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
# The recording starts this much after the script's clock does.
RECORDER_LAG = 0.4
BACKGROUND = 0xd9dee5
# A size up from a note's own, so the demo reads where it is shown small.
FONT_SIZE = 15
# Where the terminal a Run opens shows, and how it looks (X resources).
TERMINAL = """\
*faceName: DejaVu Sans Mono
*faceSize: 11
*background: #1e2127
*foreground: #dcdfe4
*cursorColor: #dcdfe4
*internalBorder: 10
*scrollBar: false
*geometry: 90x13+24+510
*VT100.translations: #override Ctrl Shift <Key>V: insert-selection(CLIPBOARD)
"""
# The code block Run runs.
COMMANDS = ('# cameras and the serializer links', 'v4l2-ctl --list-devices',
            "dmesg | grep -iE 'deserializer|sensor'")
# The shell the terminal opens: its prompt, and what the commands print on a
# server running the API, which the container is not.
BASHRC = r"""PS1='\[\e[1;32m\]you@board\[\e[0m\]:\[\e[1;34m\]\w\[\e[0m\]$ '
alias ls='ls --color=auto'
v4l2-ctl() { printf 'vi-output, sensor 30-001a (platform:capture-vi:0):\n\t/dev/video0\n'; }
dmesg() { printf '[    8.214] deserializer 30-0029: link A locked\n[    8.230] sensor 30-001a: probed on link A\n'; }
"""


class Note:
    """A note in the old format, text with ranges, which Ynote opens
    converted."""

    def __init__(self):
        self.text = ''
        self.ranges = {'heading_ranges': [], 'code_ranges': [], 'backtick_ranges': [],
                       'bold_ranges': []}
        self.languages = []
        self.links = []

    def add(self, text, kind=None):
        start = len(self.text)
        self.text += text
        if kind:
            self.ranges[kind].append([start, len(self.text)])
        return self

    def line(self, text='', kind=None, language=None):
        if language:
            self.languages.append([len(self.text), language])
        return self.add(text, kind).add('\n')

    def link(self, text, href):
        """Text that links to href, as to a file or a folder."""
        start = len(self.text)
        self.links.append([start, start + len(text), href])
        return self.add(text)

    def saved(self, note_id, title, x, y, w, h, color='yellow', **fields):
        note = dict(id=note_id, title=title, text=self.text.rstrip('\n'), x=x, y=y, w=w, h=h,
                    color=color, code_languages=self.languages, images=[], **self.ranges,
                    **fields)
        if self.links:
            # Saved as Ynote saves a note, which keeps links.
            state = {'text': note['text'], 'bold': self.ranges['bold_ranges'],
                     'heading': self.ranges['heading_ranges'], 'code': self.ranges['code_ranges'],
                     'backtick': self.ranges['backtick_ranges'], 'images': [],
                     'languages': self.languages, 'links': self.links}
            note['doc'] = {'type': 'doc', 'attrs': {'links': 1}, 'content': state_blocks(state)}
        return note


def sample_notes():
    # Shell commands, in colors: a comment, commands with options, a pipe,
    # and a quoted pattern.
    # The left note holds what the demo does not write: a code block to run,
    # an expand, a quote, and links to a folder and a file. The right note
    # is written live, with a checklist, inline code, bold text, a link, a
    # table, and a screenshot, so nothing shows twice.
    bringup = Note().line('Camera bring-up', 'heading_ranges')
    for command in COMMANDS:
        bringup.line(command, 'code_ranges', language='bash' if command == COMMANDS[0] else None)
    bringup.line(EXPAND_CLOSED + 'Rebuild the image')
    bringup.line('Takes about 40 minutes the first time')
    bringup.line(EXPAND_END)
    bringup.line('▍ Check the link lock first')
    # A folder and a file on this computer, which a click opens.
    bringup.link('bring-up', 'file:///home/kim/bring-up/').add('   ')
    bringup.link('link-setup.pdf', 'file:///home/kim/bring-up/link-setup.pdf').line()

    serdes = Note().line('i2cdetect -y -r 3', 'code_ranges')
    gst = Note().line('gst-launch-1.0 v4l2src ! fakesink', 'code_ranges')
    return [
        bringup.saved('bringup', 'Camera', 24, 24, 390, 472, hidden=True, sort_order=2.0, font_size=FONT_SIZE),
        Note().saved('release', 'Release', 438, 24, 420, 472, color='blue', font_size=FONT_SIZE),
        serdes.saved('serdes', 'Serializer', 660, 24, 340, 150, color='blue', hidden=True, sort_order=0.0),
        gst.saved('gst', 'GStreamer', 660, 24, 340, 150, color='purple', hidden=True, sort_order=1.0),
    ]


def set_background():
    """A plain desktop under the notes, in place of the X server's black:
    the root window's picture, which the compositing manager draws too."""
    from Xlib import X, Xatom, display
    d = display.Display()
    root = d.screen().root
    pixmap = root.create_pixmap(WIDTH, HEIGHT, d.screen().root_depth)
    pixmap.fill_rectangle(pixmap.create_gc(foreground=BACKGROUND), 0, 0, WIDTH, HEIGHT)
    root.change_attributes(background_pixmap=pixmap)
    for prop in ('_XROOTPMAP_ID', '_XSETROOT_ID'):
        root.change_property(d.intern_atom(prop), Xatom.PIXMAP, 32, [pixmap.id])
    root.clear_area(0, 0, WIDTH, HEIGHT)
    # The picture stays once this connection closes.
    d.set_close_down_mode(X.RetainPermanent)
    d.close()


class Hand:
    """Input at a person's pace, so the recording can be followed: the
    pointer glides, and keys are typed one by one."""

    def __init__(self, inp):
        self.inp = inp
        self.x, self.y = WIDTH // 2, HEIGHT // 2
        inp.move(self.x, self.y)

    def glide(self, x, y, seconds=0.25):
        steps = max(int(seconds * 60), 1)
        x0, y0 = self.x, self.y
        for i in range(1, steps + 1):
            t = i / steps
            t = t * t * (3 - 2 * t)
            self.inp.move(x0 + (x - x0) * t, y0 + (y - y0) * t)
            settle(seconds / steps)
        self.x, self.y = x, y

    def click(self, x, y, count=1):
        self.glide(x, y)
        settle(0.08)
        self.inp.click(x, y, count=count)
        quiet()

    def type(self, text, pause=0.035):
        for ch in text:
            self.inp.type(ch)
            settle(pause)
        quiet()

    def key(self, combo, pause=0.25):
        self.inp.key(combo)
        quiet()
        settle(pause)


def buttons(frame, label):
    return [b for b in find_all(frame, lambda a: role(a) in ('button', 'push button', 'toggle button'))
            if showing(b) and name(b) == label]


def text_box(frame, needle):
    """The screen box of the first text in frame that holds needle, as
    (x, y, w, h)."""
    def find():
        for acc in find_all(frame, lambda a: a.get_text_iface() is not None, limit=40):
            text = acc.get_text_iface()
            from gi.repository import Atspi
            whole = Atspi.Text.get_text(text, 0, -1) or ''
            at = whole.find(needle)
            if at < 0:
                continue
            # The range, not its first character: next to a collapsed block
            # the first character's box is the block's.
            box = Atspi.Text.get_range_extents(text, at, at + len(needle), Atspi.CoordType.SCREEN)
            if box.width:
                return box.x, box.y, box.width, box.height
        return None
    return wait_until(find, what=f'text {needle!r}')


def main():
    if not os.environ.get('DISPLAY'):
        sys.exit('run this through tools/readme_demo.sh; see the docstring')
    home = tempfile.mkdtemp(prefix='ynote-demo-')
    resources = os.path.join(home, 'xterm-resources')
    with open(resources, 'w') as f:
        f.write(TERMINAL)
    inp = Input()
    app = App(home, inp, ('python3', os.path.join(ROOT, 'ynote.py')))
    app.env.update({'XENVIRONMENT': resources, 'SHELL': '/bin/bash'})
    app.write_notes(sample_notes())
    with open(os.path.join(home, '.bashrc'), 'w') as f:
        # `ynote` runs this checkout's, as the installed command would; `claude` is
        # the stand-in session.
        f.write(BASHRC + f'ynote() {{ python3 {os.path.join(ROOT, "ynote.py")} "$@"; }}\n'
                + f'claude() {{ python3 {os.path.join(ROOT, "tools", "readme_demo_claude.py")}; }}\n')
    with open(os.path.join(app.conf, 'settings.json'), 'w') as f:
        f.write('{"autostart_done": true, "emoji_recent": ["🚀", "✅", "🔥", "👍"]}')
    app.start()
    hand = Hand(inp)
    terminal = open_terminal(app, hand)
    settle(1.0)

    video = os.path.join(home, 'demo.mkv')
    recorder = subprocess.Popen(
        ['ffmpeg', '-loglevel', 'error', '-f', 'x11grab', '-draw_mouse', '1',
         '-framerate', str(FPS), '-video_size', f'{WIDTH}x{HEIGHT}', '-i', os.environ['DISPLAY'],
         '-c:v', 'libx264', '-preset', 'ultrafast', '-qp', '0', video],
        stdin=subprocess.PIPE)
    captions = Captions()
    try:
        settle(0.3)
        captions.begin()
        scenes(app, hand, captions)
        settle(1.5)
        captions.end()
    finally:
        recorder.communicate(b'q', timeout=30)
        terminal.terminate()
        app.quit()
    to_gif(video, OUTPUT, captions.items, captions.paces, home)
    print(OUTPUT)


def open_terminal(app, hand):
    """The terminal the user works in, where Run's opens over it, so the
    demo starts full: in the folder the Services note links to, listed."""
    folder = os.path.join(app.home, 'bring-up')
    os.makedirs(os.path.join(folder, 'logs'))
    for name in ('capture-test.sh', 'link-setup.pdf', 'mclk.patch'):
        open(os.path.join(folder, name), 'w').close()
    os.chmod(os.path.join(folder, 'capture-test.sh'), 0o755)
    terminal = subprocess.Popen(['xterm'], cwd=folder,
                                env=dict(os.environ, HOME=app.home, **app.env))
    settle(1.5)
    hand.click(440, 700)
    hand.type('ls\n', 0.02)
    return terminal


class _Pace:
    def __init__(self, captions, factor):
        self.captions, self.factor = captions, factor

    def __enter__(self):
        self.captions._mark(self.factor)

    def __exit__(self, *_):
        self.captions._mark(1.0)


class Captions:
    """What each step is, said beside it: the time each begins, by the
    script's clock, and where, to be drawn on the video afterwards."""

    def __init__(self):
        self.items = []
        self.paces = []
        self.t0 = 0.0

    def begin(self):
        self.t0 = time.monotonic()

    def _now(self):
        return max(time.monotonic() - self.t0 - RECORDER_LAG, 0.0)

    def pace(self, factor):
        """Play what is recorded from here at this many times the speed,
        until `with` ends."""
        return _Pace(self, factor)

    def _mark(self, factor):
        self.paces.append((self._now(), factor))

    def say(self, text, where):
        self.end()
        self.items.append([self._now(), None, text, where])

    def end(self):
        if self.items and self.items[-1][1] is None:
            self.items[-1][1] = self._now()


def scenes(app, hand, captions):
    say = captions.say

    # A note written from the start, its formats typed as Markdown: what
    # was typed turns into a format at once, so only a breath between.
    release = app.note('Release')
    say('Type Markdown: it becomes formatting', PASTE)
    hand.click(*WebNote(app, release.frame).text_point(40, 10))
    fast, turn = 0.015, 0.12
    with captions.pace(2.5):
        hand.type('# ', fast)
        settle(turn)
        hand.type('BSP 3.2\n[ ] ', fast)
        settle(turn)
        hand.type('Tag the release\nRun ', fast)
        hand.type('`capture-test.sh`', fast)
        settle(turn)
        hand.type('\n\n- ', fast)
        settle(turn)
        hand.type('Freeze on **Friday**', fast)
        settle(turn)
        hand.type(', see [the plan](https://wiki.example.com/bsp-3.2)', fast)
    with captions.pace(2.0):
        hand.type('\n\n/table', fast)
    settle(0.7)                  # the menu, to be seen
    hand.key('enter', 0.1)
    settle(0.5)                  # the size picker
    hand.key('enter', 0.1)       # 3 x 3
    cells = ('Board', 'Result', 'Owner', 'board-a', '✅ 4 links', 'Kim', 'board-b', '🔥 no frames', 'Lee')
    with captions.pace(3.0):
        for i, cell in enumerate(cells):
            if i:
                hand.key('tab', 0.03)
            hand.type(cell, fast)
        hand.key('esc', 0.1)
    # A screenshot pasted.
    put_log_image()
    hand.key('ctrl+v')
    wait_until(lambda: 'image' in saved_blocks(app, 'release'), what='the image in the note')
    settle(0.6)
    # A to-do checked off.
    x, y, w, h = text_box(release.frame, 'Tag the release')
    hand.click(x - 12, y + h / 2)

    # The note written, it links to the Camera note, hidden until now, with
    # [[, and the link shows it. The link is the chip drawn in the note,
    # found as an element: the characters of a chip are not where its text
    # is drawn.
    say('Link notes with [[', LOW)
    with captions.pace(3.0):
        hand.key('ctrl+End', 0.1)
        hand.key('enter', 0.1)
        hand.type('Next: [[Camera', 0.05)
    settle(0.6)                  # the list, to be seen
    hand.key('enter', 0.2)
    chip = wait_until(lambda: next((a for a in find_all(release.frame, lambda a: role(a) == 'link')
                                    if name(a) == 'Camera'), None), what='the link')
    hand.glide(*center(chip))
    settle(0.3)
    hand.click(*center(chip))
    board = app.note('Camera')
    settle(0.5)                  # the note it shows

    # Run: the code block's commands, in the user's terminal and shell. The
    # button is small: the pointer rests on it before it is pressed, and what
    # it starts is given a moment.
    say('Run a code block in your terminal', LEFT)
    run = wait_until(lambda: (buttons(board.frame, 'Run') or [None])[0], what='Run')
    hand.glide(*center(run))
    settle(0.7)
    hand.click(*center(run))
    settle(0.9)

    # One command selected with a double click on its line, copied, and
    # pasted there.
    say('Copy one command', LEFT)
    x, y, w, h = text_box(board.frame, 'v4l2-ctl')
    hand.click(x + 8, y + h / 2, count=2)
    hand.key('ctrl+c', 0.05)
    hand.click(440, 700)
    hand.key('ctrl+shift+v', 0.1)
    hand.key('enter', 0.3)

    # The block, run and not to be read again, collapsed to a title that
    # says what it does, with Run and Copy still on it, and opened again.
    say('Collapse a block you ran', LEFT)
    x, y, w, h = text_box(board.frame, 'Check the link lock first')
    hand.click(x + w + 20, y + h / 2)
    x, y, w, h = text_box(board.frame, 'v4l2-ctl')
    hand.glide(x + 40, y + h / 2)
    fold = wait_until(lambda: (buttons(board.frame, 'Collapse block') or [None])[0], what='Collapse block')
    hand.click(*center(fold))
    hand.type('Check link B', 0.05)
    hand.key('enter', 0.8)
    chevron = wait_until(lambda: (buttons(board.frame, 'Expand block') or [None])[0], what='Expand block')
    hand.click(*center(chevron))

    # An expand opened and folded again.
    captions.end()
    x, y, w, h = text_box(board.frame, 'Rebuild the image')
    hand.click(x - 12, y + h / 2)
    settle(0.9)
    hand.click(x - 12, y + h / 2)

    # A note hidden, found from another note, and shown again.
    say('Find a hidden note', LEFT)
    hand.click(*center(WebNote(app, release.frame).button('Hide note')))
    settle(0.3)
    x, y, w, h = text_box(board.frame, 'Check the link lock first')
    hand.click(x + w + 20, y + h / 2)
    hand.key('ctrl+f', 0.15)
    hand.key('alt+a', 0.15)
    hand.type('capture', 0.05)
    settle(0.6)                  # the matches, to be seen
    hand.key('enter', 0.5)

    # The note collapsed to its title bar.
    captions.end()
    hand.click(*center(WebNote(app, board.frame).button('Collapse')))
    settle(0.5)

    claude(app, hand, captions)


def claude(app, hand, captions):
    """Claude Code explaining in a note: the terminal's stand-in session
    (tools/readme_demo_claude.py) runs the `ynote` commands. The user edits
    the note, selects, and replies in it; the reply, the selection, and the
    edit come back to the terminal, and Claude Code writes the next step."""
    say = captions.say
    say('Ask Claude Code', TERMINAL_TOP)
    hand.click(440, 700)
    # The request is what the viewer came to see: typed at a pace to be read.
    hand.type('claude\n', 0.07)
    settle(0.8)
    hand.type('Why is the camera probe deferred? Explain it in a note.\n', 0.05)
    settle(0.8)                  # the terminal types it a little behind
    say('It draws a diagram and writes a step', LOW)
    app.note('Probe order')
    step = WebNote(app, app.note('Why it defers').frame)
    settle(1.3)                  # the caption, to be read
    say('It asks you in the note, and waits', FIGURE)
    box = wait_until(lambda: (find_all(step.frame, lambda a: name(a) == 'Reply') or [None])[0], what='the reply box')
    settle(1.7)                  # the question lit and the box, to be seen

    # The user answers in the note itself: a table of their own, its last
    # cell selected, and a word in the reply box.
    say('Answer in the note, select, and reply', FIGURE)
    x, y, w, h = text_box(step.frame, 'which clock should the sensor get?')
    hand.click(x + w + 3, y + h / 2)
    with captions.pace(3.0):
        hand.key('End', 0.05)
        hand.key('enter', 0.05)
        hand.type('/table', 0.015)
    settle(0.5)                  # the menu
    hand.key('enter', 0.1)
    settle(0.4)                  # the size picker, made 2 x 2
    hand.key('Left', 0.05)
    hand.key('Up', 0.05)
    hand.key('enter', 0.1)
    with captions.pace(3.0):
        for i, cell in enumerate(('Clock', 'Rate', 'MCLK', '24 MHz')):
            if i:
                hand.key('tab', 0.03)
            hand.type(cell, 0.015)
    hand.key('shift+Home', 0.3)  # the last cell, selected
    hand.click(*center(box))
    hand.type('Is this right?', 0.06)
    settle(0.3)
    hand.key('enter', 0.3)

    say('It receives reply, selection, edit', FIGURE)
    settle(3.0)                  # what the command printed, to be read (the stand-in holds it)
    text_box(step.frame, 'Step 2: the provider.')
    say('and writes the next step in the note', FIGURE)
    settle(2.4)


def put_log_image():
    """A screenshot of a log on the clipboard, as a screenshot tool puts it."""
    import cairo
    import gi
    gi.require_version('PangoCairo', '1.0')
    from gi.repository import Gdk, Gtk, Pango, PangoCairo
    lines = [('$ dmesg | grep -i link', (0.62, 0.85, 0.55)),
             ('deserializer 3-0029: link B locked', (0.88, 0.88, 0.88)),
             ('sensor 4-001a: no MCLK, probe deferred', (0.95, 0.45, 0.42))]
    surface = cairo.ImageSurface(cairo.FORMAT_RGB24, 330, 66)
    cr = cairo.Context(surface)
    cr.set_source_rgb(0.12, 0.13, 0.15)
    cr.paint()
    layout = PangoCairo.create_layout(cr)
    layout.set_font_description(Pango.FontDescription('DejaVu Sans Mono 8'))
    for i, (text, rgb) in enumerate(lines):
        cr.move_to(10, 8 + i * 16)
        cr.set_source_rgb(*rgb)
        layout.set_text(text, -1)
        PangoCairo.show_layout(cr, layout)
    image = Gdk.pixbuf_get_from_surface(surface, 0, 0, 330, 66)
    Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_image(image)
    quiet()


def to_gif(video, output, captions, paces, home):
    """The recording as a GIF, a caption drawn beside each step while it is
    said, each stretch at its own speed, one palette for the whole, and only
    what changed in each frame stored."""
    draws = []
    for i, (start, end, text, (x, y)) in enumerate(captions):
        path = os.path.join(home, f'caption{i}.txt')
        with open(path, 'w') as f:
            f.write(text)
        draws.append(f"drawtext=fontfile={CAPTION_FONT}:textfile={path}:fontcolor=white:fontsize=17:"
                    f"box=1:boxcolor={CAPTION_COLOR}@0.93:boxborderw=8:"
                    f"x='max(8,min(w-text_w-8,{x}-text_w/2))':y={y}-text_h/2:"
                    f"enable='between(t,{start:.2f},{end:.2f})'")
    # Played at the speed each stretch was given: the video cut where the
    # speed changes, each piece retimed, and joined again.
    marks = [(0.0, 1.0), *paces]
    pieces = []
    for i, (start, factor) in enumerate(marks):
        end = marks[i + 1][0] if i + 1 < len(marks) else None
        if end is not None and end - start < 0.05:
            continue
        pieces.append((start, end, factor))
    for start, end, text, _ in captions:
        shown = sum((min(end, b if b is not None else end) - max(start, a)) / f
                    for a, b, f in pieces if min(end, b if b is not None else end) > max(start, a))
        print(f'{shown:4.1f}s  {text}')
    graph = ['[0:v]' + ','.join(draws or ['null']) + f',split={len(pieces)}' + ''.join(f'[s{i}]' for i in range(len(pieces)))]
    for i, (start, end, factor) in enumerate(pieces):
        cut = f'start={start:.3f}' + (f':end={end:.3f}' if end is not None else '')
        graph.append(f'[s{i}]trim={cut},setpts=(PTS-STARTPTS)/{factor * SPEED}[v{i}]')
    graph.append(''.join(f'[v{i}]' for i in range(len(pieces))) + f'concat=n={len(pieces)}:v=1:a=0,split[a][b]')
    graph.append('[a]palettegen=max_colors=128:stats_mode=diff[p]')
    graph.append('[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle')
    subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-i', video, '-filter_complex', ';'.join(graph), output],
                   check=True)


if __name__ == '__main__':
    main()
