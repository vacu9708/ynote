"""Driving a note, whose window is a web page: its buttons and
editor as the page shows them through AT-SPI, the popup window that shows
its menus, and the content it saves (notes.json)."""
import time

from tests.e2e.driver import (
    Atspi, TestError, _children, center, extents, find_all, name, quiet, role,
    showing, wait_until)

NOTE = {'id': 'test', 'title': 'test', 'text': '', 'x': 100, 'y': 80,
        'w': 420, 'h': 360}


def start(app, text='', at=(0, 10), **fields):
    """Ynote with one note titled test, in the old format, clicked into at
    the end of its first line: clicked at, from the text's top left."""
    app.write_notes([dict(NOTE, text=text, **fields)])
    app.start()
    note = WebNote(app, app.note('test').frame)
    note.wait_for_editor()
    note.click_text(*at)
    note.wait_for_keys()
    note.app.inp.key('end')
    quiet()
    return note


class WebNote:
    def __init__(self, app, frame):
        self.app = app
        self.frame = frame

    def wait_for_editor(self):
        """Until the page has its editor: a click before that is lost, and
        the note then never takes keys."""
        wait_until(lambda: find_all(self.frame, lambda a: a.get_state_set().contains(Atspi.StateType.EDITABLE)
                                    and showing(a)), what='the editor')

    def wait_for_keys(self):
        """Until the note is the active window and its text takes keys: on a
        busy machine, keys typed before that were lost."""
        def ready():
            if not self.frame.get_state_set().contains(Atspi.StateType.ACTIVE):
                return False
            return find_all(self.frame, lambda a: a.get_state_set().contains(Atspi.StateType.FOCUSED)
                            and a.get_state_set().contains(Atspi.StateType.EDITABLE))
        wait_until(ready, what='the note to take keys')

    @property
    def box(self):
        return extents(self.frame)

    def button(self, label):
        return wait_until(lambda: next(
            (b for b in find_all(self.frame, lambda a: role(a) in ('button', 'push button', 'toggle button'))
             if showing(b) and name(b) == label), None), what=f'button {label!r}')

    def press(self, label):
        self.app.inp.click(*center(self.button(label)))
        quiet()

    def text_point(self, dx, dy):
        """The screen point dx and dy from the top left of the text: below the
        title bar (--bar-h), inside the editor's padding (note.css). Taken
        from the window, as WebKit names the editor otherwise on 22.04."""
        x, y, _w, _h = self.box
        return x + 12 + dx, y + 34 + 8 + dy

    def click_text(self, dx, dy, button=1):
        """Click the text, dx and dy from the editor's top left."""
        self.app.inp.click(*self.text_point(dx, dy), button=button)
        quiet()

    def buttons(self):
        """The names of the buttons shown."""
        return [name(b) for b in find_all(self.frame, lambda a: role(a) in ('button', 'push button', 'toggle button'))
                if showing(b)]

    def find_button(self, text):
        """A button whose name holds text, such as a code block's Copy."""
        return wait_until(lambda: next(
            (b for b in find_all(self.frame, lambda a: role(a) in ('button', 'push button', 'toggle button'))
             if text in name(b)), None), what=f'a button with {text!r}')


def _shows_menu(window):
    # WebKit 2.50 (22.04) leaves out the menu around the items.
    return role(window) == 'window' and find_all(
        window, lambda a: role(a) == 'menu item' and showing(a), limit=30)


def menu(app, timeout=5):
    """The popup window while it shows a menu."""
    return wait_until(lambda: next((w for w in app.windows() if _shows_menu(w)), None),
                      timeout, 'a menu')


def table_picker(app, timeout=5):
    """The popup window while it shows the table picker, a grid of buttons
    named 'columns × rows'."""
    return wait_until(lambda: next((w for w in app.windows() if find_all(
        w, lambda a: name(a) == '1 × 1' and showing(a), limit=400)), None), timeout, 'the table picker')


def pick_table(app, size=None, note_id='test'):
    """Make the table the picker offers: its size when it opens, 3 × 3, with
    Enter, or size, (columns, rows), with a click on that cell. It waits for the
    note, note_id, to take keys again."""
    picker = table_picker(app)
    if size is None:
        app.inp.key('enter')
    else:
        cell = wait_until(lambda: next(iter(find_all(
            picker, lambda a: name(a) == '%d × %d' % size and showing(a), limit=400)), None), what='a grid cell')
        app.inp.click(*center(cell))
    quiet()
    # Keys typed before the note has them back, from the picker, are lost.
    wait_until(lambda: not any(find_all(w, lambda a: name(a) == '1 × 1' and showing(a), limit=400)
                               for w in app.windows()), what='the picker to close')
    WebNote(app, app.note(note_id).frame).wait_for_keys()


def menu_open(app):
    return any(_shows_menu(w) for w in app.windows())


def menu_items(app):
    return [a for a in find_all(menu(app), lambda a: role(a) == 'menu item') if showing(a)]


def choose(app, label):
    """Click the menu item whose name starts with label."""
    item = wait_until(lambda: next((a for a in menu_items(app) if name(a).startswith(label)), None),
                      what=f'menu item {label!r}')
    app.inp.click(*center(item))
    quiet()


def menu_button(app, label):
    """A button inside the menu, such as a color swatch or A+."""
    return wait_until(lambda: next(
        (b for b in find_all(menu(app), lambda a: role(a) in ('button', 'push button', 'toggle button'))
         if showing(b) and (name(b) == label or (b.get_description() or '') == label)), None),
        what=f'menu button {label!r}')


def brief(node):
    """A block as kind(content), text as 'text'[marks], a to-do item as todo
    or done."""
    kind = node['type']
    if kind == 'text':
        marks = ','.join(m['type'] for m in node.get('marks', []))
        return repr(node['text']) + (f'[{marks}]' if marks else '')
    if kind == 'list_item' and (node.get('attrs') or {}).get('checked') is not None:
        kind = 'done' if node['attrs']['checked'] else 'todo'
    if kind == 'expand' and (node.get('attrs') or {}).get('open') is False:
        kind = 'expand[closed]'
    attrs = node.get('attrs') or {}
    if kind == 'code_block' and (attrs.get('title') or attrs.get('collapsed')):
        kind = f"code_block[{attrs.get('title')!r}{' collapsed' if attrs.get('collapsed') else ''}]"
    inner = ' '.join(brief(c) for c in node.get('content', []))
    return f'{kind}({inner})'


def saved_note(app, note_id='test'):
    """The saved note by its id, which stays when it is renamed."""
    for note in app.saved():
        if note.get('id') == note_id:
            return note
    raise TestError(f'no saved note {note_id!r}')


def saved_blocks(app, note_id='test'):
    doc = saved_note(app, note_id)['doc']
    return ' '.join(brief(b) for b in doc['content'])


def assert_saved(app, expected, note_id='test', timeout=5, last_line=True):
    """The note's blocks, once saved, are as expected; without last_line,
    an empty line ending the note is left out."""
    got = None
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        quiet()
        try:
            got = saved_blocks(app, note_id)
            if not last_line:
                got = got.removesuffix(' paragraph()')
        except (OSError, ValueError, KeyError, TestError):
            pass
        if got == expected:
            return
        time.sleep(0.2)
    assert got == expected, f'saved {got!r}, expected {expected!r}'


def saved_field(app, field, expected, note_id='test', timeout=5):
    """A field of the saved note, once saved, is as expected."""
    got = None
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        quiet()
        try:
            got = saved_note(app, note_id).get(field)
        except (OSError, ValueError, TestError):
            pass
        if got == expected:
            return
        time.sleep(0.2)
    assert got == expected, f'saved {got!r}, expected {expected!r}'


__all__ = ['start', 'WebNote', 'menu', 'menu_open', 'menu_items', 'choose',
           'menu_button', 'brief', 'assert_saved', 'saved_field', '_children']


def text_shown(note, needle):
    """text_holding(), once the note shows needle."""
    def found():
        try:
            return text_holding(note, needle)
        except TestError:
            return None
    return wait_until(found, what=f'the text {needle!r} shown')


def text_holding(note, needle):
    """The innermost accessible whose own text holds needle, and where."""
    from tests.e2e.driver import Atspi
    best = None
    for acc in find_all(note.frame, lambda a: a.get_text_iface() is not None, limit=40):
        try:
            text = Atspi.Text.get_text(acc, 0, Atspi.Text.get_character_count(acc))
        except Exception:
            continue
        if needle in text:
            best = (acc, text.index(needle))
    if best is None:
        raise TestError(f'no text {needle!r}')
    return best


def attrs_at(note, needle):
    """The text attributes of needle's first character, as shown."""
    from tests.e2e.driver import Atspi
    acc, start = text_holding(note, needle)
    attrs, _s, _e = Atspi.Text.get_attribute_run(acc, start, False)
    return attrs


def ink(note, needle):
    """How dark the drawn needle is: the share of its box's pixels that are
    dark, from the screen."""
    from tests.e2e.driver import Atspi, screenshot
    acc, start = text_holding(note, needle)
    box = Atspi.Text.get_range_extents(acc, start, start + len(needle), Atspi.CoordType.SCREEN)
    pb = screenshot('/tmp/ink.png', (box.x, box.y, box.width, box.height))
    n, rowstride, data = pb.get_n_channels(), pb.get_rowstride(), pb.get_pixels()
    dark = 0
    for y in range(pb.get_height()):
        for x in range(pb.get_width()):
            i = y * rowstride + x * n
            if (data[i] + data[i + 1] + data[i + 2]) / 3 < 110:
                dark += 1
    return dark / max(1, pb.get_width() * pb.get_height())


def weights(note, needle):
    """The font weight of each character of needle, as shown."""
    from tests.e2e.driver import Atspi
    acc, start = text_holding(note, needle)
    out = []
    for i in range(start, start + len(needle)):
        attrs, _s, _e = Atspi.Text.get_attribute_run(acc, i, False)
        out.append(int(attrs.get('weight', '400')))
    return out


# ---------------------------------------------------------------- helpers


def fake_browser(home, mime_types=('x-scheme-handler/http', 'x-scheme-handler/https')):
    """A browser for http links, or an app for other mime_types, such as
    inode/directory for a file manager, that writes down what it was asked
    to open."""
    import os
    apps = os.path.join(home, '.local', 'share', 'applications')
    os.makedirs(apps, exist_ok=True)
    opened = os.path.join(home, 'opened')
    with open(os.path.join(apps, 'fake-browser.desktop'), 'w') as f:
        f.write('[Desktop Entry]\nType=Application\nName=Fake\n'
                f"Exec=sh -c 'echo \"$1\" >> {opened}' sh %u\n"
                f"MimeType={';'.join(mime_types)};\n")
    conf = os.path.join(home, '.config')
    os.makedirs(conf, exist_ok=True)
    with open(os.path.join(conf, 'mimeapps.list'), 'w') as f:
        f.write('[Default Applications]\n'
                + ''.join(f'{t}=fake-browser.desktop\n' for t in mime_types))
    return opened


def put_image_on_clipboard():
    from gi.repository import GdkPixbuf
    from tests.e2e.driver import Gdk, Gtk, pump
    pb = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, False, 8, 80, 40)
    pb.fill(0x3366ccff)
    Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_image(pb)
    pump()


def color_at(x, y):
    from tests.e2e.driver import pixel, screenshot
    pb = screenshot('/tmp/e2e-pixel.png', (x, y, 1, 1))
    return pixel(pb, 0, 0)


def autostart_on(entry):
    """Whether the desktop starts Ynote at login from this entry."""
    import os
    if not os.path.exists(entry):
        return False
    with open(entry) as f:
        text = f.read()
    return ('Hidden=true' not in text
            and 'X-GNOME-Autostart-enabled=false' not in text)


# --- the tray menu, as the desktop's panel reads and clicks it (dbusmenu) ---

TRAY_MENU = '/org/ayatana/NotificationItem/ynote/Menu'


def _tray_call(app, method, args, signature):
    from gi.repository import Gio, GLib
    bus = Gio.bus_get_sync(Gio.BusType.SESSION)
    dbus = lambda m, a: bus.call_sync('org.freedesktop.DBus', '/org/freedesktop/DBus',
                                      'org.freedesktop.DBus', m, a, None, 0, -1, None).unpack()[0]
    for owner in dbus('ListNames', None):
        if not owner.startswith(':'):
            continue
        try:
            if dbus('GetConnectionUnixProcessID', GLib.Variant('(s)', (owner,))) != app.proc.pid:
                continue
            return bus.call_sync(owner, TRAY_MENU, 'com.canonical.dbusmenu', method,
                                 GLib.Variant(signature, args), None, 0, 2000, None).unpack()
        except GLib.Error:
            continue
    raise AssertionError('no tray menu')


def tray_menu(app):
    """The tray menu as [(id, label, submenu)], submenu the same or None; a
    separator's label is ---."""
    def items(children):
        return [(i, '---' if props.get('type') == 'separator' else props.get('label', ''),
                 items(sub) if sub else None)
                for i, props, sub in children if props.get('visible', True)]
    _revision, layout = _tray_call(app, 'GetLayout', (0, -1, []), '(iias)')
    return items(layout[2])


def tray_click(app, item_id):
    from gi.repository import GLib
    _tray_call(app, 'Event', (item_id, 'clicked', GLib.Variant('i', 0), 0), '(isvu)')
