"""Drive the installed Ynote as a person would, and read what it shows.

Input is real input: pointer moves, clicks, and keys, given to GNOME's window
manager as its remote desktop gives them (MutterInput), or, on openbox, to
the X server (XTEST). What the app
shows is read from outside it: its accessibility tree (AT-SPI) for windows,
text, the cursor, the selection and focus; the clipboard; the files it saves;
and the screen's pixels. Nothing here imports Ynote, so the tests hold for
any toolkit Ynote is built with.
"""
import contextlib
import gzip
import json
import os
import signal
import subprocess
import time

import gi
gi.require_version('Atspi', '2.0')
gi.require_version('Gdk', '3.0')
gi.require_version('Gtk', '3.0')
from gi.repository import Atspi, Gdk, Gtk  # noqa: E402
from Xlib import X, XK, display as xdisplay  # noqa: E402
from Xlib.ext import xtest  # noqa: E402

TIMEOUT = 10.0


class TestError(AssertionError):
    pass


def pump():
    """Let this process answer the X server and the clipboard."""
    while Gtk.events_pending():
        Gtk.main_iteration_do(False)


def wait_until(check, timeout=TIMEOUT, what='condition'):
    """Poll check() until it returns something true, and return that. what
    names it in the error, or what() does, as with what was seen last."""
    deadline = time.monotonic() + timeout
    while True:
        quiet()
        value = check()
        if value:
            return value
        if time.monotonic() > deadline:
            raise TestError(f'timed out waiting for {what() if callable(what) else what}')
        time.sleep(0.01)


def steady(read, still=0.3, timeout=TIMEOUT, what='a steady value'):
    """read()'s value once it has stayed the same for still seconds, as
    where a view ends up once it has scrolled smoothly."""
    deadline = time.monotonic() + timeout
    value, since = read(), time.monotonic()
    while time.monotonic() - since < still:
        if time.monotonic() > deadline:
            raise TestError(f'timed out waiting for {what}')
        settle(0.02)
        now = read()
        if now != value:
            value, since = now, time.monotonic()
    return value


def settle(seconds=0.3):
    """Wait a set time: for what the app does on a timer of its own, such
    as taking an undo step. Anything else waits with quiet()."""
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        pump()
        time.sleep(0.01)


class _Activity:
    """When the app last showed a change, through the accessibility events
    it sends as its text, cursor, focus, or windows change, or when it was
    last given input."""

    def __init__(self):
        self.last = time.monotonic()
        self._listener = Atspi.EventListener.new(self._seen)
        for kind in ('object:', 'window:'):
            self._listener.register(kind)

    def _seen(self, _event):
        self.last = time.monotonic()


_activity = None


def acted():
    """Note that input was just sent: the app reacts to it from now."""
    global _activity
    if _activity is None:
        _activity = _Activity()
    _activity.last = time.monotonic()


def quiet(still=0.06, timeout=TIMEOUT):
    """Wait until the app has done reacting: no change shown for `still`
    seconds since the last input or change. What is read after this is what
    the app shows for the input given so far."""
    acted() if _activity is None else None
    deadline = time.monotonic() + timeout
    while True:
        pump()
        now = time.monotonic()
        if now - _activity.last >= still or now > deadline:
            return
        time.sleep(0.005)


# ---------------------------------------------------------------- input

class Input:
    """Real pointer and keyboard input through XTEST."""

    MODIFIERS = {'ctrl': 'Control_L', 'shift': 'Shift_L', 'alt': 'Alt_L',
                 'super': 'Super_L'}
    NAMES = {'enter': 'Return', 'esc': 'Escape', 'backspace': 'BackSpace',
             'del': 'Delete', 'delete': 'Delete', 'tab': 'Tab',
             'up': 'Up', 'down': 'Down', 'left': 'Left', 'right': 'Right',
             'home': 'Home', 'end': 'End', 'space': 'space',
             'pageup': 'Prior', 'pagedown': 'Next'}

    # Two clicks this close in time and place are a double click.
    DOUBLE_CLICK = 0.45

    def __init__(self):
        self.d = xdisplay.Display()
        self._last_click = (0.0, -100, -100)
        # A spare key code, mapped to any character a key is wanted for.
        self._spare = self.d.display.info.max_keycode

    def _code(self, keysym):
        code = self.d.keysym_to_keycode(keysym)
        if code:
            return code, False
        self.d.change_keyboard_mapping(self._spare, [(keysym,) * 4])
        self.d.sync()
        return self._spare, True

    def where(self):
        """Where the X server has the pointer. Under mutter, Xwayland knows
        only where it last was over an X window, as Ynote does."""
        p = self.d.screen().root.query_pointer()
        return p.root_x, p.root_y

    def move(self, x, y):
        xtest.fake_input(self.d, X.MotionNotify, x=int(x), y=int(y))
        self.d.sync()
        acted()

    def press(self, button=1):
        xtest.fake_input(self.d, X.ButtonPress, button)
        self.d.sync()
        acted()

    def release(self, button=1):
        xtest.fake_input(self.d, X.ButtonRelease, button)
        self.d.sync()
        acted()

    def click(self, x, y, button=1, count=1):
        """Click, or double- or triple-click with count, as a hand does:
        with a few dozen milliseconds between the presses. Back-to-back
        presses can reach the app out of order through a window manager,
        which takes each press and passes it on. A single click on the spot
        just clicked waits, as a person does, so the two stay separate."""
        then, lx, ly = self._last_click
        near = abs(x - lx) < 10 and abs(y - ly) < 10
        # A double or triple click starts a sequence of its own, wherever
        # the click before it was.
        if ((near or count > 1)
                and time.monotonic() - then < self.DOUBLE_CLICK):
            settle(self.DOUBLE_CLICK - (time.monotonic() - then))
        self.move(x, y)
        for i in range(count):
            if i:
                settle(0.06)
            self.press(button)
            settle(0.03)
            self.release(button)
        self._last_click = (time.monotonic(), x, y)

    def drag(self, start, end, steps=8, until=None):
        """Press at start, move to end, and let go: at once, or with until,
        once until() is true, as a hand holds a window it moves until the
        window follows: a move starts only once the app has asked for it,
        which on a busy machine came after a quick release."""
        self.move(*start)
        self.press()
        settle(0.03)
        for i in range(1, steps + 1):
            self.move(start[0] + (end[0] - start[0]) * i / steps,
                      start[1] + (end[1] - start[1]) * i / steps)
            settle(0.01)
        if until is not None:
            # Still, but for a pixel now and then, as a hand: the app asks
            # to move a window on a move of the pointer, and a busy one saw
            # the moves before only once they had all passed.
            deadline = time.monotonic() + TIMEOUT
            nudge = 1
            while not until():
                if time.monotonic() > deadline:
                    self.release()
                    raise TestError('timed out waiting for the drag to take')
                self.move(end[0] + nudge, end[1])
                nudge = -nudge
                settle(0.15)
        self.release()
        self._last_click = (time.monotonic(), end[0], end[1])

    def scroll(self, x, y, down=True, notches=1, mods=()):
        self.move(x, y)
        self._mods(mods, True)
        for _ in range(notches):
            button = 5 if down else 4
            self.press(button)
            self.release(button)
            settle(0.05)
        self._mods(mods, False)

    def _mods(self, mods, down):
        for m in (mods if down else reversed(mods)):
            code = self.d.keysym_to_keycode(
                XK.string_to_keysym(self.MODIFIERS[m]))
            xtest.fake_input(self.d, X.KeyPress if down else X.KeyRelease,
                             code)
        self.d.sync()
        acted()

    def _keysym(self, name):
        keysym = XK.string_to_keysym(self.NAMES.get(name.lower(), name))
        if not keysym and len(name) == 1:
            keysym = ord(name)
        return keysym

    def chord(self, mods, keys):
        """Hold mods and keys down together, then let go, as for Alt and two
        arrows at once."""
        codes = [self._code(self._keysym(k))[0] for k in keys]
        self._mods(mods, True)
        for code in codes:
            xtest.fake_input(self.d, X.KeyPress, code)
            self.d.sync()
            settle(0.05)
        for code in reversed(codes):
            xtest.fake_input(self.d, X.KeyRelease, code)
        self._mods(mods, False)

    def key(self, combo):
        """A key with modifiers, as 'ctrl+shift+z', 'enter', or 'alt+F4'."""
        *mods, name = combo.split('+') if combo != '+' else ['+']
        mods = [m.lower() for m in mods]
        keysym = self._keysym(name)
        code, spare = self._code(keysym)
        self._mods(mods, True)
        xtest.fake_input(self.d, X.KeyPress, code)
        xtest.fake_input(self.d, X.KeyRelease, code)
        self._mods(mods, False)

    def hangul(self):
        """The Korean/English key, which turns Korean input on or off."""
        code, _spare = self._code(XK.string_to_keysym('Hangul') or 0xff31)
        xtest.fake_input(self.d, X.KeyPress, code)
        xtest.fake_input(self.d, X.KeyRelease, code)
        self.d.sync()
        quiet()

    def type(self, text):
        """Type text key by key; any character, through a spare key code
        when the keyboard has none for it. A line break is Enter."""
        for ch in text:
            if ch == '\n':
                self.key('enter')
                continue
            keysym = XK.string_to_keysym(ch) if ch.isascii() else 0
            if ch.isascii() and ch.isprintable():
                keysym = ord(ch) if ch != ' ' else XK.XK_space
            if not keysym:
                keysym = 0x01000000 + ord(ch)
            code, spare = self._code(keysym)
            shift = (not spare and ch.isascii()
                     and self.d.keycode_to_keysym(code, 0) != keysym)
            if shift:
                self._mods(['shift'], True)
            xtest.fake_input(self.d, X.KeyPress, code)
            xtest.fake_input(self.d, X.KeyRelease, code)
            if shift:
                self._mods(['shift'], False)
            self.d.sync()
            acted()
            if spare:
                # The spare key code is mapped to the next character only
                # once the app has read this one with its mapping.
                quiet()


class MutterInput(Input):
    """Real input as GNOME's own remote desktop gives it, to the window
    manager, mutter, which hands it to Xwayland as from a real mouse and
    keyboard: a click there focuses and raises a window as on Ubuntu's
    desktop, which XTEST, inside Xwayland, does not. A character the
    keyboard has no key for goes in through XTEST's spare key code."""

    BUTTONS = {1: 0x110, 2: 0x112, 3: 0x111}

    def __init__(self):
        super().__init__()
        from gi.repository import Gio, GLib
        self._GLib = GLib
        self.bus = Gio.bus_get_sync(Gio.BusType.SESSION)
        self.session = wait_until(lambda: self._call(
            '/org/gnome/Mutter/RemoteDesktop', 'CreateSession'), 15, 'a remote desktop session')
        self._call(self.session, 'Start')
        self._pos = None
        # The session's first keys and pointer moves are lost while it is
        # set up, for longer on a busy machine: moves are sent until one gets
        # there, seen over a window of this process, as Xwayland sees the
        # pointer only over an X window; keys after it are taken.
        self._keysym_event(XK.XK_Shift_L, True)
        self._keysym_event(XK.XK_Shift_L, False)
        window = another_window(100, 100, 300, 200)
        try:
            gdk_window = window.get_window()
            _ok, x, y = gdk_window.get_origin()
            x, y = x + gdk_window.get_width() // 2, y + gdk_window.get_height() // 2

            def taken():
                self._call(self.session, 'NotifyPointerMotionRelative', -10000.0, -10000.0)
                self._call(self.session, 'NotifyPointerMotionRelative', float(x), float(y))
                end = time.monotonic() + 0.5
                while self.where() != (x, y):
                    if time.monotonic() > end:
                        return False
                    time.sleep(0.01)
                return True
            wait_until(taken, 15, 'the remote desktop session to take input')
        finally:
            window.destroy()
            pump()
        self._pos = (x, y)

    SIGNATURES = {'NotifyPointerMotionRelative': '(dd)', 'NotifyKeyboardKeysym': '(ub)',
                  'NotifyPointerAxisDiscrete': '(ui)', 'NotifyPointerButton': '(ib)'}

    def _call(self, path, method, *args):
        iface = 'org.gnome.Mutter.RemoteDesktop' + ('.Session' if '/Session/' in path else '')
        GLib = self._GLib
        try:
            result = self.bus.call_sync(
                'org.gnome.Mutter.RemoteDesktop', path, iface, method,
                GLib.Variant(self.SIGNATURES[method], args) if args else None,
                None, 0, -1, None)
        except GLib.Error:
            if method == 'CreateSession':
                return None
            raise
        return result.unpack()[0] if result and result.n_children() else True

    def move(self, x, y):
        """Put the pointer at x, y: by the way from where it is, or, when it
        was not known or did not get there, from the top left corner."""
        x, y = int(x), int(y)
        if self._pos is None:
            self._call(self.session, 'NotifyPointerMotionRelative', -10000.0, -10000.0)
            self._pos = (0, 0)
        self._call(self.session, 'NotifyPointerMotionRelative',
                   float(x - self._pos[0]), float(y - self._pos[1]))
        self._pos = (x, y)
        acted()

    # The wheel, which X gives as buttons: a notch up, down, left, right.
    WHEEL = {4: (0, -1), 5: (0, 1), 6: (1, -1), 7: (1, 1)}

    def press(self, button=1):
        if button in self.WHEEL:
            self._call(self.session, 'NotifyPointerAxisDiscrete', *self.WHEEL[button])
        else:
            self._call(self.session, 'NotifyPointerButton', self.BUTTONS[button], True)
            self._await_focus()
        acted()

    def _await_focus(self, timeout=1.0):
        """Wait for the window pressed on to have the focus, which mutter
        gives it through X while keys come in through Wayland: a key at
        once, as no hand is that quick, reached the window before."""
        root = self.d.screen().root
        target = root.query_pointer().child
        try:
            if not target or target.get_attributes().override_redirect:
                return
        except Exception:
            return
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            window = self.d.get_input_focus().focus
            while window and not isinstance(window, int) and window.id != root.id:
                if window.id == target.id:
                    return
                try:
                    window = window.query_tree().parent
                except Exception:
                    break
            time.sleep(0.01)

    def release(self, button=1):
        if button not in self.WHEEL:
            self._call(self.session, 'NotifyPointerButton', self.BUTTONS[button], False)
        acted()

    def drag(self, start, end, steps=8, until=None):
        """As Input.drag(), but with until the pointer goes on the same way
        a little at a time: mutter moves a window from where the pointer was
        as the app asked for the move, after a move or two, so the window
        trails the pointer by those."""
        self.move(*start)
        self.press()
        settle(0.03)
        for i in range(1, steps + 1):
            self.move(start[0] + (end[0] - start[0]) * i / steps,
                      start[1] + (end[1] - start[1]) * i / steps)
            settle(0.01)
        if until is not None:
            length = max(1.0, ((end[0] - start[0]) ** 2 + (end[1] - start[1]) ** 2) ** 0.5)
            way = ((end[0] - start[0]) / length, (end[1] - start[1]) / length)
            deadline = time.monotonic() + TIMEOUT
            further = 0
            while not until():
                if time.monotonic() > deadline:
                    self.release()
                    raise TestError('timed out waiting for the drag to take')
                further += 4
                self.move(end[0] + way[0] * further, end[1] + way[1] * further)
                settle(0.1)
        self.release()
        # The window takes its last place a moment after the button is let
        # go, as mutter ends the move.
        quiet(still=0.2)
        self._last_click = (time.monotonic(), end[0], end[1])

    def scroll(self, x, y, down=True, notches=1, mods=()):
        self.move(x, y)
        self._mods(mods, True)
        for _ in range(notches):
            self._call(self.session, 'NotifyPointerAxisDiscrete', 0, 1 if down else -1)
            settle(0.05)
        self._mods(mods, False)

    def _keysym_event(self, keysym, down):
        self._call(self.session, 'NotifyKeyboardKeysym', keysym, down)

    def _mods(self, mods, down):
        for m in (mods if down else reversed(mods)):
            self._keysym_event(XK.string_to_keysym(self.MODIFIERS[m]), down)
        acted()

    def _on_keyboard(self, keysym):
        return bool(self.d.keysym_to_keycode(keysym))

    def _tap(self, keysym):
        """Press and let go of the key for keysym: through mutter when the
        keyboard has one, else through XTEST's spare key code."""
        if self._on_keyboard(keysym):
            self._keysym_event(keysym, True)
            self._keysym_event(keysym, False)
            acted()
            return
        code, _spare = self._code(keysym)
        xtest.fake_input(self.d, X.KeyPress, code)
        xtest.fake_input(self.d, X.KeyRelease, code)
        self.d.sync()
        acted()
        quiet()

    def chord(self, mods, keys):
        keysyms = [self._keysym(k) for k in keys]
        self._mods(mods, True)
        for keysym in keysyms:
            self._keysym_event(keysym, True)
            settle(0.05)
        for keysym in reversed(keysyms):
            self._keysym_event(keysym, False)
        self._mods(mods, False)

    def key(self, combo):
        *mods, name = combo.split('+') if combo != '+' else ['+']
        mods = [m.lower() for m in mods]
        self._mods(mods, True)
        self._tap(self._keysym(name))
        self._mods(mods, False)

    def hangul(self):
        self._tap(XK.string_to_keysym('Hangul') or 0xff31)
        quiet()

    def type(self, text):
        for ch in text:
            if ch == '\n':
                self.key('enter')
                continue
            if ch.isascii() and ch.isprintable():
                keysym = ord(ch) if ch != ' ' else XK.XK_space
            else:
                keysym = 0x01000000 + ord(ch)
            self._tap(keysym)


# ---------------------------------------------------------------- reading

def _children(acc):
    """acc's children; one gone while they are read, as a dialog closing,
    is left out."""
    try:
        children = [acc.get_child_at_index(i) for i in range(acc.get_child_count())]
    except Exception:
        return []
    return [c for c in children if c is not None]


def find_all(root, predicate, limit=20):
    """Accessibles under root that predicate accepts, depth first."""
    found = []

    def walk(acc, depth):
        if depth > limit:
            return
        try:
            if predicate(acc):
                found.append(acc)
        except Exception:
            pass
        for child in _children(acc):
            walk(child, depth + 1)
    walk(root, 0)
    return found


def role(acc):
    return acc.get_role_name()


def name(acc):
    return acc.get_name() or ''


def showing(acc):
    return acc.get_state_set().contains(Atspi.StateType.SHOWING)


def extents(acc):
    e = acc.get_component_iface().get_extents(Atspi.CoordType.SCREEN)
    return e.x, e.y, e.width, e.height


def center(acc):
    x, y, w, h = extents(acc)
    return x + w / 2, y + h / 2


class TextArea:
    """A text the user edits: a note's text or a table cell."""

    def __init__(self, acc, inp):
        self.acc = acc
        self.inp = inp

    def _text(self):
        quiet()
        return self.acc.get_text_iface()

    def _chars(self):
        """What each offset holds: a character, or '' for one a person does
        not read: one the text view hides, such as the mark that keeps an
        empty code line, or the place of a table or image. AT-SPI counts them
        in its offsets but leaves them out of the text."""
        t = self._text()
        return [Atspi.Text.get_text(t, i, i + 1)
                for i in range(Atspi.Text.get_character_count(t))]

    def _full(self, index, chars=None):
        """The AT-SPI offset of the character at index in text()."""
        chars = self._chars() if chars is None else chars
        seen = 0
        for offset, ch in enumerate(chars):
            if ch:
                if seen == index:
                    return offset
                seen += 1
        return len(chars)

    def _visible(self, offset, chars=None):
        """The index in text() of the AT-SPI offset."""
        chars = self._chars() if chars is None else chars
        return sum(1 for ch in chars[:offset] if ch)

    def text(self):
        """The text as a person reads it: the line of a table or an image
        is empty. Offsets everywhere here are offsets into this text."""
        return ''.join(self._chars())

    def caret(self):
        return self._visible(Atspi.Text.get_caret_offset(self._text()))

    def selection(self):
        t = self._text()
        if Atspi.Text.get_n_selections(t) == 0:
            return None
        r = Atspi.Text.get_selection(t, 0)
        if r.start_offset == r.end_offset:
            return None
        chars = self._chars()
        return (self._visible(r.start_offset, chars),
                self._visible(r.end_offset, chars))

    def focused(self):
        quiet()
        return self.acc.get_state_set().contains(Atspi.StateType.FOCUSED)

    def attrs(self, index):
        """The text attributes at index, as assistive tools see them."""
        attrs, _start, _end = Atspi.Text.get_attribute_run(
            self._text(), self._full(index), False)
        return attrs

    def formats(self, needle, occurrence=0):
        """The formats every character of needle has: 'bold', 'bolder'
        (heavier than bold), 'code', 'heading'."""
        text = self.text()
        start = -1
        for _ in range(occurrence + 1):
            start = text.index(needle, start + 1)
        common = None
        for offset in range(start, start + len(needle)):
            if text[offset].isspace():
                continue
            a = self.attrs(offset)
            weight = int(a.get('weight', '400'))
            found = set()
            if weight >= 700:
                found.add('bold')
            if weight >= 800:
                found.add('bolder')
            if 'monospace' in a.get('family-name', ''):
                found.add('code')
            if float(a.get('scale', '1')) > 1.1:
                found.add('heading')
            common = found if common is None else common & found
        return common or set()

    def char_box(self, index):
        r = Atspi.Text.get_character_extents(self._text(), self._full(index),
                                             Atspi.CoordType.SCREEN)
        return r.x, r.y, r.width, r.height

    def point_at(self, offset, side='left'):
        """Where to click to put the cursor before the character at offset
        ('left') or after it ('right')."""
        x, y, w, h = self.char_box(offset)
        return (x + 1 if side == 'left' else x + w - 1), y + h / 2

    def click_at(self, offset, side='left', count=1):
        self.inp.click(*self.point_at(offset, side), count=count)

    def click_text(self, needle, at='start', count=1):
        """Click just before needle (at='start'), just after it ('end'),
        or in its middle."""
        text = self.text()
        i = text.index(needle)
        if at == 'start':
            self.click_at(i, 'left', count)
        elif at == 'end':
            self.click_at(i + len(needle) - 1, 'right', count)
        else:
            self.click_at(i + len(needle) // 2, 'left', count)

    def click(self, count=1):
        self.inp.click(*center(self.acc), count=count)


# ---------------------------------------------------------------- the app

class Note:
    """A note window, found by its title."""

    def __init__(self, app, frame):
        self.app = app
        self.frame = frame
        self.inp = app.inp

    @property
    def title(self):
        return name(self.frame)

    def _texts(self):
        return find_all(self.frame, lambda a: role(a) == 'text'
                        and a.get_state_set().contains(Atspi.StateType.EDITABLE)
                        and showing(a))

    @property
    def body(self):
        """The note's own text: the editable text that holds the others."""
        texts = self._texts()
        cells = {id(c) for t in texts for c in find_all(
            t, lambda a: role(a) == 'text', limit=4)[1:]}
        for t in texts:
            if id(t) not in cells and name(t) != 'Search':
                return TextArea(t, self.inp)
        raise TestError('the note has no text')

    def tables(self):
        """Each table on screen, not one a folded expand hides, as rows of
        its cells' TextAreas in screen order."""
        quiet()
        out = []
        for panel in find_all(self.body.acc, lambda a: role(a) == 'panel'
                              and showing(a), limit=3):
            cells = [c for c in _children(panel) if role(c) == 'text']
            if not cells:
                continue
            boxes = sorted(cells, key=lambda c: (extents(c)[1], extents(c)[0]))
            rows, top = [], None
            for c in boxes:
                y = extents(c)[1]
                if top is None or y != top:
                    rows.append([])
                    top = y
                rows[-1].append(TextArea(c, self.inp))
            out.append(rows)
        return out

    def cell(self, row, column, table=0):
        return self.tables()[table][row][column]

    def button(self, label):
        """A button by its label, or by its tooltip, which is what a
        button that shows an icon is known by."""
        def find():
            return next((b for b in find_all(
                self.frame, lambda a: role(a) in (
                    'push button', 'toggle button', 'button') and showing(a))
                if label in (name(b),
                             (b.get_description() or '').split(' (')[0])),
                None)
        return wait_until(find, what=f'button {label!r} in {self.title!r}')

    def press(self, label):
        self.inp.click(*center(self.button(label)))

    def box(self):
        """Where the window is and its size: x, y, width, height."""
        return extents(self.frame)

    def open_menu(self):
        """Right-click the title bar for the note's popover."""
        x, y, w, _h = self.box()
        self.inp.click(x + w // 2, y + 12, button=3)
        # It slides open: wait until its buttons stop moving.
        button = self.button('Delete Note')
        last = None
        while extents(button) != last:
            last = extents(button)
            settle(0.05)

    def search(self, query):
        """Ctrl+F, type the query once the search entry has the cursor, and
        wait for the list of matches, as a person reads it before going on."""
        self.inp.key('ctrl+f')
        entry = wait_until(lambda: next((
            a for a in find_all(self.frame, lambda a: role(a) == 'text'
                                and name(a) == 'Search' and showing(a))
            if a.get_state_set().contains(Atspi.StateType.FOCUSED)), None),
            what='the search entry')
        self.inp.type(query)
        wait_until(lambda: TextArea(entry, self.inp).text() == query
                   and find_all(self.frame, lambda a: role(a) == 'list item'
                                and showing(a)), what='the matches')

    def active(self):
        """Whether the window manager has made this the active window."""
        return self.frame.get_state_set().contains(Atspi.StateType.ACTIVE)

    def focused_text(self):
        """The text area with the keyboard focus, or None."""
        quiet()
        for t in self._texts():
            if t.get_state_set().contains(Atspi.StateType.FOCUSED):
                return TextArea(t, self.inp)
        return None

    def menu_items(self):
        """Labels of the items of any open menu or popover."""
        quiet()
        return [name(i) for i in find_all(
            self.app.acc, lambda a: role(a) in ('menu item', 'check menu item',
                                                'radio menu item')
            and showing(a))]

    def choose(self, label):
        def find():
            return next((i for i in find_all(
                self.app.acc, lambda a: role(a) in (
                    'menu item', 'check menu item', 'radio menu item')
                and showing(a)) if name(i).replace('_', '') == label), None)
        self.inp.click(*center(wait_until(
            find, what=f'menu item {label!r}')))


class App:
    """The installed Ynote, started with a HOME of its own."""

    def __init__(self, home, inp, command=('ynote',), ime=False):
        self.home = home
        self.inp = inp
        self.command = list(command)
        # Typing through the input method, ibus with its Korean engine.
        self.ime = ime
        self.proc = None
        self.log = os.path.join(home, 'ynote.log')
        # More of the environment Ynote starts in, as PATH or SHELL.
        self.env = {}

    # files
    @property
    def conf(self):
        return os.path.join(self.home, '.config', 'ynote')

    @property
    def notes_file(self):
        return os.path.join(self.conf, 'notes.json')

    def write_notes(self, notes):
        """Notes for the app to open: as text with ranges, the old format, which it opens
        converted, or as it saves them, with their documents."""
        os.makedirs(self.conf, exist_ok=True)
        with open(self.notes_file, 'w', encoding='utf-8') as f:
            json.dump(notes, f, ensure_ascii=False)

    def saved(self):
        with open(self.notes_file, encoding='utf-8') as f:
            return json.load(f)

    def saved_note(self, title):
        for note in self.saved():
            if note.get('title') == title:
                return note
        raise TestError(f'no saved note {title!r}')

    # process
    def start(self, wait_for_window=True):
        env = dict(os.environ, HOME=self.home, **self.env)
        if self.ime:
            env['GTK_IM_MODULE'] = 'ibus'
        self.proc = subprocess.Popen(
            self.command, env=env, stdout=open(self.log, 'w'),
            stderr=subprocess.STDOUT, start_new_session=True)
        if wait_for_window:
            wait_until(lambda: self.windows(), timeout=15,
                       what='a Ynote window')
            # Once all are shown, Ynote stacks the notes as they were saved,
            # which moves the focus to the top one a moment later; a person
            # starts after it.
            quiet(still=0.3)
        return self

    def quit(self):
        """Quit as the desktop asks it to at logout: it saves first. Input
        sent before is handled first, as a person quits after it."""
        if self.proc and self.proc.poll() is None:
            quiet(still=0.2)
            os.killpg(self.proc.pid, signal.SIGTERM)
            try:
                self.proc.wait(10)
            except subprocess.TimeoutExpired:
                os.killpg(self.proc.pid, signal.SIGKILL)
                self.proc.wait()

    def webkit_version(self):
        """The version of the WebKit the running app loaded, the snap's or
        the system's, as (major, minor), read from its Debian changelog
        beside it."""
        with open(f'/proc/{self.proc.pid}/maps') as f:
            path = next(line.split()[-1] for line in f
                        if '/libwebkit2gtk-4.1.so' in line)
        root = path[:path.index('/usr/lib/')]
        changelog = f'{root}/usr/share/doc/libwebkit2gtk-4.1-0/changelog.Debian.gz'
        with gzip.open(changelog, 'rt') as f:
            version = f.readline().split('(')[1].split('-')[0]
        return tuple(int(n) for n in version.split('.')[:2])

    def output(self):
        with open(self.log) as f:
            return f.read()

    # accessibility
    @property
    def acc(self):
        desk = Atspi.get_desktop(0)
        for app in _children(desk):
            if self.proc and app.get_process_id() == self.proc.pid:
                return app
        return None

    def windows(self):
        quiet()
        app = self.acc
        if app is None:
            return []
        return [w for w in _children(app) if showing(w)]

    def note(self, title, timeout=TIMEOUT):
        frame = wait_until(
            lambda: next((w for w in self.windows()
                          if role(w) == 'frame' and name(w) == title), None),
            timeout, f'note {title!r}')
        return Note(self, frame)

    def notes(self):
        return [Note(self, w) for w in self.windows() if role(w) == 'frame']

    def window(self, title, timeout=TIMEOUT):
        """A window of the app by its title, such as Hidden Notes."""
        return wait_until(
            lambda: next((w for w in self.windows() if name(w) == title),
                         None), timeout, f'window {title!r}')

    def press_in(self, window, label):
        """Click a button of any window of the app, by label or tooltip."""
        def find():
            return next((b for b in find_all(
                window, lambda a: 'button' in role(a) or role(a) == 'check box')
                if showing(b) and label in (
                    name(b), (b.get_description() or '').split(' (')[0])),
                None)
        self.inp.click(*center(wait_until(find, what=f'button {label!r}')))

    def texts_in(self, window):
        """The labels of a window, such as a dialog's message."""
        return [name(a) for a in find_all(
            window, lambda a: role(a) == 'label' and showing(a))]

    def dialog(self, timeout=TIMEOUT):
        return wait_until(
            lambda: next((w for w in self.windows()
                          if role(w) in ('dialog', 'alert')), None),
            timeout, 'a dialog')


# ---------------------------------------------------------------- other apps

def active_title(inp):
    """The title of the window the window manager has made active, as X
    tells it, or None."""
    d = inp.d
    root = d.screen().root
    prop = root.get_full_property(d.intern_atom('_NET_ACTIVE_WINDOW'), 0)
    if not prop or not prop.value or not prop.value[0]:
        return None
    window = d.create_resource_object('window', prop.value[0])
    try:
        title = window.get_full_property(d.intern_atom('_NET_WM_NAME'), 0)
    except Exception:
        return None
    return title.value.decode() if title else None


def focused_text(window):
    """The text field of window that has the keys, once it has them, as a
    dialog's or a popup's: what is typed then goes into it."""
    def found():
        return next(iter(find_all(window, lambda a: a.get_state_set().contains(Atspi.StateType.FOCUSED)
                                  and a.get_state_set().contains(Atspi.StateType.EDITABLE)
                                  and a.get_text_iface() is not None, limit=40)), None)
    return wait_until(found, what='a text field with the keys')


def text_of(acc):
    return Atspi.Text.get_text(acc, 0, Atspi.Text.get_character_count(acc))


@contextlib.contextmanager
def compositor():
    """A compositing manager, xcompmgr, as a desktop has one, while the block
    runs: once it composites the screen, owning _NET_WM_CM_S0. Under mutter,
    which composites itself, xcompmgr leaves and mutter's is the one."""
    proc = subprocess.Popen(['xcompmgr', '-n'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    d = xdisplay.Display()
    atom = d.intern_atom('_NET_WM_CM_S0')
    try:
        wait_until(lambda: getattr(d.get_selection_owner(atom), 'id', 0), what='a compositing manager')
        yield
    finally:
        proc.terminate()
        proc.wait()
        d.close()


def another_window(x, y, w=240, h=160):
    """A window of another app at x, y, as the desktop on Ubuntu is one,
    which a click outside the notes lands on; this process draws it while
    the tests pump events. Destroy it when done."""
    window = Gtk.Window(title='another app')
    window.set_default_size(w, h)
    window.move(x, y)
    window.show_all()
    wait_until(lambda: window.get_mapped(), what='the other window')
    settle(0.3)
    return window


# ---------------------------------------------------------------- clipboard

def clipboard_text():
    cb = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
    pump()
    return cb.wait_for_text()


def set_clipboard(text):
    """Hold text on the clipboard, as another app would; this process serves
    it while the tests pump events."""
    cb = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
    cb.set_text(text, -1)
    cb.store()
    pump()


# ---------------------------------------------------------------- pixels

def screenshot(path, box=None):
    """Save the screen, or the box (x, y, w, h) of it, as a PNG."""
    root = Gdk.get_default_root_window()
    if box is None:
        box = (0, 0, root.get_width(), root.get_height())
    box = [int(v) for v in box]
    if os.environ.get('E2E_WM') == 'mutter':
        pb = _composited(box)
    else:
        pb = Gdk.pixbuf_get_from_window(root, *box)
    pb.savev(path, 'png', [], [])
    return pb


def drag_started():
    """Whether a drag and drop has begun: GTK shows its drag icon, a window of
    the DND type, from the first move of the drag until it ends. WebKit
    starts a drag of selected text a moment after the pointer moved, which a
    busy machine makes longer than a quick release, so a drag is held until
    this is true, as a hand holds it until the icon comes."""
    d = xdisplay.Display()
    try:
        kind = d.intern_atom('_NET_WM_WINDOW_TYPE')
        dnd = d.intern_atom('_NET_WM_WINDOW_TYPE_DND')
        for child in d.screen().root.query_tree().children:
            try:
                if child.get_attributes().map_state != X.IsViewable:
                    continue
                prop = child.get_full_property(kind, X.AnyPropertyType)
            except Exception:   # a window gone as it is asked about
                continue
            if prop is not None and dnd in prop.value:
                return True
        return False
    finally:
        d.close()


def _composited(box):
    """The box as the screen shows it under Xwayland, whose root window
    holds nothing: every shown window drawn over those below it, from the
    bottom, as the compositor draws them. Each is read from X itself: GDK
    keeps a window of another app by its number, which X gives the next
    app's window again, and drew the first one's size and contents."""
    import cairo
    x0, y0, w, h = box
    surface = cairo.ImageSurface(cairo.FORMAT_RGB24, w, h)
    cr = cairo.Context(surface)
    cr.set_source_rgb(0, 0, 0)
    cr.paint()
    d = xdisplay.Display()
    for child in d.screen().root.query_tree().children:
        try:
            attrs = child.get_attributes()
            if attrs.map_state != X.IsViewable or attrs.win_class != X.InputOutput:
                continue
            geo = child.get_geometry()
            # Only the part in the box.
            left, top = max(geo.x, x0), max(geo.y, y0)
            right = min(geo.x + geo.width, x0 + w)
            bottom = min(geo.y + geo.height, y0 + h)
            if right <= left or bottom <= top:
                continue
            image = child.get_image(left - geo.x, top - geo.y, right - left, bottom - top,
                                    X.ZPixmap, 0xffffffff)
        except Exception:
            continue
        kind = cairo.FORMAT_ARGB32 if geo.depth == 32 else cairo.FORMAT_RGB24
        data = bytearray(image.data)
        stride = len(data) // (bottom - top)
        part = cairo.ImageSurface.create_for_data(data, kind, right - left, bottom - top, stride)
        cr.set_source_surface(part, left - x0, top - y0)
        cr.paint()
    d.close()
    surface.flush()
    return Gdk.pixbuf_get_from_surface(surface, 0, 0, w, h)


def pixel(pb, x, y):
    n = pb.get_n_channels()
    data = pb.get_pixels()
    i = int(y) * pb.get_rowstride() + int(x) * n
    return tuple(data[i:i + 3])

