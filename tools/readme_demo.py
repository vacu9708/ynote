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
holds most, inline code and links to a folder and a file too. In order, it
writes a note from the start with its formats typed as Markdown and a
screenshot pasted, checks a to-do off, runs a code block in a terminal,
copies one command with a double click and pastes it there, collapses the
block to a title and opens it again, opens and folds an expand, hides a note and finds it from another note, which shows it
again, and collapses a note to its title bar. Rerun it after a visible
change to what it shows.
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
WIDTH, HEIGHT = 882, 788
FPS = 12
# The GIF plays this much faster than the app was driven.
SPEED = 1.25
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
*geometry: 90x11+24+510
*VT100.translations: #override Ctrl Shift <Key>V: insert-selection(CLIPBOARD)
"""
# The code block Run runs.
COMMANDS = ('# cameras and the GMSL2 links', 'v4l2-ctl --list-devices',
            "dmesg | grep -iE 'max96712|imx390'")
# The shell the terminal opens: its prompt, and what the commands print on a
# Jetson with GMSL2 cameras, which the container has none of.
BASHRC = r"""PS1='\[\e[1;32m\]you@jetson\[\e[0m\]:\[\e[1;34m\]\w\[\e[0m\]$ '
alias ls='ls --color=auto'
v4l2-ctl() { printf 'vi-output, imx390 30-001a (platform:tegra-capture-vi:0):\n\t/dev/video0\n'; }
dmesg() { printf '[    8.214] max96712 30-0029: link A locked\n[    8.230] imx390 30-001a: probed on link A\n'; }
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
    bringup = Note().line('Camera bring-up', 'heading_ranges')
    for command in COMMANDS:
        bringup.line(command, 'code_ranges', language='bash' if command == COMMANDS[0] else None)
    bringup.add('• No ').add('/dev/video1', 'backtick_ranges').line('? Check the link lock first')
    bringup.line(TABLE_MARKER + 'Sensor\tStatus')
    bringup.line(TABLE_MARKER + 'imx390\t✅ streaming')
    bringup.line(TABLE_MARKER + 'ar0234\t🔥 no frames')
    bringup.line(EXPAND_CLOSED + 'Rebuild the image')
    bringup.line('bitbake core-image-minimal', 'code_ranges')
    bringup.line(EXPAND_END)
    bringup.line('▍ BSP release on Friday')
    # A folder and a file on this computer, which a click opens.
    bringup.link('bring-up', 'file:///home/kim/bring-up/').add('   ')
    bringup.link('gmsl2-link-setup.pdf', 'file:///home/kim/bring-up/gmsl2-link-setup.pdf').line()

    serdes = Note().line('i2cdetect -y -r 3', 'code_ranges')
    gst = Note().line('gst-launch-1.0 v4l2src ! fakesink', 'code_ranges')
    return [
        bringup.saved('bringup', 'Jetson', 24, 24, 390, 472, font_size=FONT_SIZE),
        Note().saved('release', 'Release', 438, 24, 420, 472, color='blue', font_size=FONT_SIZE),
        serdes.saved('serdes', 'GMSL2', 660, 24, 340, 150, color='blue', hidden=True, sort_order=0.0),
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

    def glide(self, x, y, seconds=0.35):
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
        settle(0.15)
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
        f.write(BASHRC)
    with open(os.path.join(app.conf, 'settings.json'), 'w') as f:
        f.write('{"autostart_done": true, "emoji_recent": ["🚀", "✅", "🔥", "👍"]}')
    app.start()
    hand = Hand(inp)
    jetson = app.note('Jetson')
    terminal = open_terminal(app, hand)
    settle(1.0)

    video = os.path.join(home, 'demo.mkv')
    recorder = subprocess.Popen(
        ['ffmpeg', '-loglevel', 'error', '-f', 'x11grab', '-draw_mouse', '1',
         '-framerate', str(FPS), '-video_size', f'{WIDTH}x{HEIGHT}', '-i', os.environ['DISPLAY'],
         '-c:v', 'libx264', '-preset', 'ultrafast', '-qp', '0', video],
        stdin=subprocess.PIPE)
    try:
        settle(0.3)
        scenes(app, hand, jetson)
        settle(1.2)
    finally:
        recorder.communicate(b'q', timeout=30)
        terminal.terminate()
        app.quit()
    to_gif(video, OUTPUT)
    print(OUTPUT)


def open_terminal(app, hand):
    """The terminal the user works in, where Run's opens over it, so the
    demo starts full: in the folder the Jetson note links to, listed."""
    folder = os.path.join(app.home, 'bring-up')
    os.makedirs(os.path.join(folder, 'logs'))
    for name in ('capture-test.sh', 'gmsl2-link-setup.pdf', 'imx390-mclk.patch'):
        open(os.path.join(folder, name), 'w').close()
    os.chmod(os.path.join(folder, 'capture-test.sh'), 0o755)
    terminal = subprocess.Popen(['xterm'], cwd=folder,
                                env=dict(os.environ, HOME=app.home, **app.env))
    settle(1.5)
    hand.click(440, 700)
    hand.type('ls\n', 0.02)
    return terminal


def scenes(app, hand, jetson):
    # A note written from the start, its formats typed as Markdown, quickly:
    # a pause where what was typed turns into a format.
    release = app.note('Release')
    hand.click(*WebNote(app, release.frame).text_point(40, 10))
    fast, turn = 0.012, 0.35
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
    settle(turn)
    hand.type('\n\n/table', fast)
    settle(turn)
    hand.key('enter', turn)
    settle(turn)
    hand.key('enter', turn)      # the picker's 3 × 3
    cells = ('Board', 'Result', 'Owner', 'V920 EVB', '✅ 4 links', 'Kim', 'Orin AGX', '🔥 no frames', 'Lee')
    for i, cell in enumerate(cells):
        if i:
            hand.key('tab', 0.05)
        hand.type(cell, fast)
    hand.key('esc', 0.1)
    # A screenshot pasted.
    put_log_image()
    hand.key('ctrl+v')
    wait_until(lambda: 'image' in saved_blocks(app, 'release'), what='the image in the note')
    settle(0.5)
    # The image is in a line of its own: the code block starts on the next.
    hand.type('\n```', fast)
    settle(turn)
    hand.type('./capture-test.sh --links A-D --minutes 60', fast)
    settle(0.6)
    x, y, w, h = text_box(release.frame, 'Tag the release')
    hand.click(x - 12, y + h / 2)
    settle(0.8)

    # Run: the code block's commands, in the user's terminal and shell.
    run = wait_until(lambda: (buttons(jetson.frame, 'Run') or [None])[0], what='Run')
    hand.click(*center(run))
    settle(1.8)

    # One command selected with a double click on its line, copied, and
    # pasted there.
    x, y, w, h = text_box(jetson.frame, 'v4l2-ctl')
    hand.click(x + 8, y + h / 2, count=2)
    hand.key('ctrl+c', 0.4)
    hand.click(440, 700)
    hand.key('ctrl+shift+v', 0.4)
    hand.key('enter', 1.2)

    # The block, run and not to be read again, collapsed to a title that
    # says what it does, with Run and Copy still on it, and opened again.
    x, y, w, h = text_box(jetson.frame, 'link lock first')
    hand.click(x + w + 20, y + h / 2)
    x, y, w, h = text_box(jetson.frame, 'v4l2-ctl')
    hand.glide(x + 40, y + h / 2)
    fold = wait_until(lambda: (buttons(jetson.frame, 'Collapse block') or [None])[0], what='Collapse block')
    hand.click(*center(fold))
    settle(0.5)
    hand.type('Check link B', 0.05)
    hand.key('enter', 1.6)
    chevron = wait_until(lambda: (buttons(jetson.frame, 'Expand block') or [None])[0], what='Expand block')
    hand.click(*center(chevron))
    settle(1.0)

    # An expand opened and folded again.
    x, y, w, h = text_box(jetson.frame, 'Rebuild the image')
    hand.click(x - 12, y + h / 2)
    settle(1.2)
    hand.click(x - 12, y + h / 2)
    settle(0.6)

    # A note hidden, found from another note, and shown again.
    hand.click(*center(WebNote(app, release.frame).button('Hide note')))
    settle(0.8)
    x, y, w, h = text_box(jetson.frame, 'link lock first')
    hand.click(x + w + 20, y + h / 2)
    hand.key('ctrl+f', 0.2)
    hand.key('alt+a', 0.2)
    hand.type('capture', 0.05)
    settle(1.2)
    hand.key('enter', 1.5)

    # The note collapsed to its title bar.
    hand.click(*center(WebNote(app, jetson.frame).button('Collapse')))
    settle(1.0)


def put_log_image():
    """A screenshot of a log on the clipboard, as a screenshot tool puts it."""
    import cairo
    import gi
    gi.require_version('PangoCairo', '1.0')
    from gi.repository import Gdk, Gtk, Pango, PangoCairo
    lines = [('$ dmesg | grep -i gmsl', (0.62, 0.85, 0.55)),
             ('max96712 3-0029: link B locked', (0.88, 0.88, 0.88)),
             ('imx390 4-001a: no MCLK, probe deferred', (0.95, 0.45, 0.42))]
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


def to_gif(video, output):
    """The recording as a GIF, played SPEED times as fast: one palette for
    the whole, and only what changed in each frame stored."""
    subprocess.run(
        ['ffmpeg', '-loglevel', 'error', '-y', '-i', video, '-vf',
         f'setpts=PTS/{SPEED},split[a][b];[a]palettegen=max_colors=128:stats_mode=diff[p];'
         '[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle',
         output], check=True)


if __name__ == '__main__':
    main()
