"""FL. Links to files and folders: dropped, pasted, or chosen, and opened.
See BEHAVIORS.md. Files come from a stand-in file manager (drag_source.py),
dragged with the real pointer or copied to the clipboard as a file manager
does; what opens a file is a stand-in app that writes down what it got."""
import os
import signal
import subprocess
import sys
import time

import pytest

from tests.e2e.driver import TIMEOUT, Atspi, active_title, clipboard_text, settle, wait_until
from tests.e2e.web import WebNote, choose, fake_browser, menu_items, saved_note
from ynote.files import file_uri, path_of

# A name with what an address or a Markdown link could break on.
ODD = '데이터시트 #1 (v2) [rev 50%].pdf'
PDF = b'%PDF-1.4\n%\xe2\xe3\xcf\xd3\n'
PNG = bytes.fromhex('89504e470d0a1a0a0000000d4948445200000001000000010806000000'
                    '1f15c4890000000d49444154789c6360f8cf00000301010018dd8db40000000049454e44ae426082')
ELF = b'\x7fELF\x02\x01\x01' + b'\x00' * 9 + b'\x02\x00\x3e\x00' + b'\x00' * 44
OPENED = 'opened'


def made(app, name, content=PDF):
    """A file, or a folder for a name ending in /, in a folder of the home
    with a space in its name, as SDK folders have."""
    folder = os.path.join(app.home, 'SDK docs')
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, name.rstrip('/'))
    if name.endswith('/'):
        os.makedirs(path, exist_ok=True)
    else:
        with open(path, 'wb') as f:
            f.write(content)
    return path


def link_doc(href, text):
    return {'type': 'doc', 'attrs': {'links': 1}, 'content': [{'type': 'paragraph', 'content': [
        {'type': 'text', 'text': text, 'marks': [{'type': 'link', 'attrs': {'href': href}}]},
        {'type': 'text', 'text': ' then more'}]}]}


def started(app, text='hello world', doc=None, apps=(), **fields):
    """One note, test, with text or a document. apps: the kinds of file the
    stand-in app opens, put in place before Ynote starts, as the desktop
    learns of one a moment after it is."""
    if apps:
        fake_browser(app.home, apps)
    note = dict({'id': 'test', 'title': 'test', 'text': text, 'x': 400, 'y': 100, 'w': 520, 'h': 420}, **fields)
    if doc is not None:
        note['doc'] = doc
    app.write_notes([note])
    app.start()
    note = WebNote(app, app.note('test').frame)
    # A click before the page has its editor is lost; a collapsed note shows
    # none.
    if not fields.get('collapsed'):
        note.wait_for_editor()
    return note


def file_manager(*args):
    """The stand-in file manager, once it offers the files."""
    proc = subprocess.Popen([sys.executable, 'tests/e2e/drag_source.py', *args],
                            stdout=subprocess.PIPE, text=True)
    assert proc.stdout.readline().strip() == 'ready'
    return proc


def drop(app, paths, to):
    """Drag paths from a file manager at the screen's top left to to, and
    wait for the drag to end, the files given or refused."""
    import select
    import time

    def said(word, timeout):
        """Whether the file manager says word within timeout seconds."""
        end = time.monotonic() + timeout
        while select.select([source.stdout], [], [], max(0, end - time.monotonic()))[0]:
            if source.stdout.readline().strip() == word:
                return True
        return False

    def over():
        # Moved a pixel and back, for the crossing a window shown under the
        # pointer may not have given.
        app.inp.move(61, 50)
        app.inp.move(60, 50)
        return said('over', 0.3)
    source = file_manager('drag', '20', '20', *paths)
    try:
        # Pressed only once the pointer is over it: a window just shown is
        # put there by the window manager a moment later.
        wait_until(over, what='the pointer over the file manager')
        # Let go only once the note has said it takes the files, as a hand
        # does when the pointer shows it can drop: the note's page answers
        # late on a busy machine, and a drop before that is refused.
        app.inp.drag((60, 50), to, steps=20, until=lambda: said('accepted', 0.05))
        assert said('done', 15), 'the drag did not end'
    finally:
        source.terminate()
        source.wait()


def end_of_first_line(note):
    x, y, w, _h = note.box
    return x + w - 60, y + 34 + 22


def blocks(app):
    """The saved note's blocks, each as its type and its pieces: text, a
    link as (text, href), an image as ('image', file, name)."""
    out = []
    for block in saved_note(app, 'test')['doc']['content']:
        pieces = []
        for node in block.get('content', []):
            if node['type'] == 'image':
                pieces.append(('image', node['attrs']['file'], node['attrs']['name']))
            elif any(m['type'] == 'link' for m in node.get('marks', [])):
                href = next(m for m in node['marks'] if m['type'] == 'link')['attrs']['href']
                pieces.append((node['text'], href))
            else:
                pieces.append(node.get('text', ''))
        out.append((block['type'], pieces))
    return out


def opened(app, timeout=5):
    """The path the stand-in app was given, which it may get as a path or
    as a file:// address, or None."""
    path = os.path.join(app.home, OPENED)
    try:
        wait_until(lambda: os.path.exists(path), timeout=timeout, what='an app opened')
    except AssertionError:
        return None
    with open(path) as f:
        given = f.read().strip()
    return path_of(given) or given.rstrip('/')


def dialog_text(app):
    return ' '.join(app.texts_in(app.dialog()))


def test_FL1_a_file_dropped_is_a_link_to_it_where_it_lands(app):
    path = made(app, ODD)
    note = started(app)
    drop(app, [path], end_of_first_line(note))
    wait_until(lambda: len(blocks(app)[0][1]) == 2, what='the link')
    (kind, pieces), = blocks(app)
    assert pieces[0] == 'hello world' and pieces[1][0] == ODD, pieces
    assert path_of(pieces[1][1]) == path


def test_FL2_several_files_dropped_each_go_on_a_line_of_their_own(app):
    a, b = made(app, 'a.pdf'), made(app, 'b.pdf')
    note = started(app, text='')
    drop(app, [a, b], end_of_first_line(note))
    wait_until(lambda: len(blocks(app)) == 2, what='two lines')
    assert [p[1][0][0] for p in blocks(app)] == ['a.pdf', 'b.pdf'], blocks(app)


def test_FL3_a_folder_dropped_is_a_link_to_it(app):
    path = made(app, 'display/')
    note = started(app, text='')
    drop(app, [path], end_of_first_line(note))
    wait_until(lambda: blocks(app)[0][1], what='the link')
    (text, href), = blocks(app)[0][1]
    assert text == 'display' and href.endswith('/') and path_of(href) == path


def test_FL4_an_image_file_dropped_shows_in_the_note_as_a_copy(app):
    path = made(app, 'panel shot.png', PNG)
    note = started(app, text='')
    drop(app, [path], end_of_first_line(note))
    wait_until(lambda: blocks(app)[0][1], what='the image')
    (kind, file, name), = blocks(app)[0][1]
    assert kind == 'image' and name == 'panel shot.png'
    with open(os.path.join(app.conf, 'images', file), 'rb') as f:
        assert f.read() == PNG


def test_FL5_a_file_dropped_on_code_goes_in_as_its_path(app):
    path = made(app, ODD)
    note = started(app, text='cat ', code_ranges=[[0, 4]])
    drop(app, [path], end_of_first_line(note))
    wait_until(lambda: path in ''.join(map(str, blocks(app)[0][1])), what='the path')
    kind, pieces = blocks(app)[0]
    assert kind == 'code_block' and pieces == ['cat ' + path], blocks(app)


def test_FL6_a_collapsed_note_takes_no_files(app):
    path = made(app, 'a.pdf')
    note = started(app, collapsed=True)
    x, y, w, _h = note.box
    drop(app, [path], (x + w // 2, y + 15))
    settle(0.5)
    assert blocks(app) == [('paragraph', ['hello world'])]


def test_FL7_a_click_opens_a_file_in_its_app(app):
    path = made(app, ODD)
    note = started(app, doc=link_doc(file_uri(path), ODD), apps=('application/pdf',))
    app.inp.click(*note.text_point(20, 10))
    assert opened(app) == path


def test_FL8_a_click_opens_a_folder_in_the_file_manager(app):
    path = made(app, 'display/')
    note = started(app, doc=link_doc(file_uri(path), 'display'), apps=('inode/directory',))
    app.inp.click(*note.text_point(20, 10))
    assert opened(app) == path


def test_FL9_a_link_to_a_file_gone_says_so_and_opens_nothing(app):
    path = made(app, 'gone.pdf')
    os.remove(path)
    note = started(app, doc=link_doc(file_uri(path, folder=False), 'gone.pdf'), apps=('application/pdf',))
    app.inp.click(*note.text_point(20, 10))
    assert 'cannot find' in dialog_text(app) and 'gone.pdf' in dialog_text(app)
    assert opened(app, timeout=1) is None


def test_FL10_a_link_to_a_program_does_not_run_it(app):
    path = made(app, 'flash_tool', ELF)
    os.chmod(path, 0o755)
    note = started(app, doc=link_doc(file_uri(path), 'flash_tool'),
                   apps=('application/x-executable', 'application/x-sharedlib', 'application/x-pie-executable'))
    app.inp.click(*note.text_point(20, 10))
    assert 'is a program' in dialog_text(app)
    assert opened(app, timeout=1) is None


def test_FL11_show_in_folder_opens_the_folder_the_file_is_in(app):
    path = made(app, ODD)
    note = started(app, doc=link_doc(file_uri(path), ODD), apps=('inode/directory',))
    note.click_text(20, 10, button=3)
    names = [i.get_name() for i in menu_items(app)]
    assert names[0].startswith('Open file'), names
    choose(app, 'Show in folder')
    assert opened(app) == os.path.dirname(path)


# An app with a window, which the window manager stacks and focuses.
WINDOW_APP = """#!/usr/bin/env python3
import sys
import time
import gi
gi.require_version('Gtk', '3.0')
from gi.repository import GLib, Gtk
open(sys.argv[1], 'a').write(sys.argv[2] + '\\n')
w = Gtk.Window(title='a viewer')
w.set_default_size(500, 400)
w.move(300, 60)
w.show_all()
w.present()
GLib.timeout_add_seconds(60, Gtk.main_quit)
Gtk.main()
"""


def window_app(app, mime_type):
    """An app with a window, for mime_type, that writes down what it was
    asked to open."""
    script = os.path.join(app.home, 'viewer.py')
    with open(script, 'w') as f:
        f.write(WINDOW_APP)
    apps = os.path.join(app.home, '.local', 'share', 'applications')
    os.makedirs(apps, exist_ok=True)
    with open(os.path.join(apps, 'fake-browser.desktop'), 'w') as f:
        f.write('[Desktop Entry]\nType=Application\nName=Viewer\n'
                f'Exec={sys.executable} {script} {os.path.join(app.home, OPENED)} %u\n'
                f'MimeType={mime_type};\n')
    conf = os.path.join(app.home, '.config')
    os.makedirs(conf, exist_ok=True)
    with open(os.path.join(conf, 'mimeapps.list'), 'w') as f:
        f.write(f'[Default Applications]\n{mime_type}=fake-browser.desktop\n')


def check_opened_over_a_note_on_top(app, name, href, mime_type, busy=False):
    from tests.e2e.test_run import above
    from tests.e2e.test_window import stacking
    path = made(app, name)
    window_app(app, mime_type)
    note = started(app, doc=link_doc(file_uri(path), href), on_top=True)
    inp = app.inp
    wait_until(lambda: above(inp, 'test'), what='the note on top')
    back = note.text_point(440, 300)          # on the note, where the app is not

    def at_once(check, what):
        """Until check() is true, reading X and nothing else: Ynote is back
        on the note the moment the app is in use, as a quick Alt+Tab is, and
        the note on top again must not wait for a moment to have passed."""
        end = time.monotonic() + TIMEOUT
        while not check():
            assert time.monotonic() < end, f'timed out waiting for {what}'
            time.sleep(0.005)
    inp.click(*note.text_point(20, 10))
    if busy:
        # From before the app's window shows until the note is in use again,
        # Ynote sees nothing, as on a busy computer: it hears of both changes
        # at once.
        at_once(lambda: not above(inp, 'test'), 'the note let down')
        os.kill(app.proc.pid, signal.SIGSTOP)
    try:
        at_once(lambda: 'a viewer' in stacking(inp)
                and stacking(inp).index('a viewer') > stacking(inp).index('test'), 'the app over the note')
        assert not above(inp, 'test')
        at_once(lambda: active_title(inp) == 'a viewer', 'the app in use')
        inp.click(*back)
        at_once(lambda: active_title(inp) == 'test', 'the note in use')
    finally:
        if busy:
            os.kill(app.proc.pid, signal.SIGCONT)
    wait_until(lambda: above(inp, 'test'), what='the note on top again')
    assert saved_note(app, 'test')['on_top'] is True


def test_FL23_a_folder_opens_over_a_note_on_top_which_is_on_top_again_once_back(app):
    check_opened_over_a_note_on_top(app, 'display/', 'display', 'inode/directory')


def test_FL24_a_file_opens_over_a_note_on_top_which_is_on_top_again_once_back(app):
    check_opened_over_a_note_on_top(app, ODD, ODD, 'application/pdf')


def test_FL23b_a_note_on_top_is_on_top_again_however_late_ynote_sees_it_left_and_back(app):
    check_opened_over_a_note_on_top(app, 'display/', 'display', 'inode/directory', busy=True)


def test_FL12_copy_path_puts_the_files_path_on_the_clipboard(app):
    path = made(app, ODD)
    note = started(app, doc=link_doc(file_uri(path), ODD))
    note.click_text(20, 10, button=3)
    choose(app, 'Copy path')
    wait_until(lambda: clipboard_text() == path, what='the path copied')


def choose_in_dialog(app, path):
    """Type a path into GTK's file dialog, as a person does, and take it."""
    from tests.e2e.driver import role
    from gi.repository.GLib import GError
    from tests.e2e.driver import focused_text, text_of
    dialog = wait_until(lambda: next((w for w in app.windows() if role(w) in ('file chooser', 'dialog')), None),
                        what='the file dialog')
    wait_until(lambda: dialog.get_state_set().contains(Atspi.StateType.ACTIVE), what='the dialog in use')
    app.inp.key('ctrl+l')
    # The location field, which takes the path, has the keys once it shows.
    field = focused_text(dialog)
    app.inp.key('ctrl+a')
    app.inp.type(path)
    # As typed, or with what the dialog completes it with, as a folder's /.
    typed = wait_until(lambda: (lambda t: t if t.startswith(path) else None)(text_of(field)),
                       what=lambda: f'the path typed: {text_of(field)!r}')
    app.inp.key('Return')

    def closed():
        return not any(role(w) == 'file chooser' for w in app.windows())

    def taken():
        # The field read as the dialog closes is gone: the path was taken.
        try:
            return closed() or text_of(field) != typed
        except GError:
            return True
    # A folder typed is gone into first, which empties the field; Return
    # again takes it.
    wait_until(taken, what='the dialog to take the path')
    if not closed():
        app.inp.key('Return')
    return dialog


def test_FL13_file_links_a_file_chosen_an_image_too(app):
    path = made(app, 'panel shot.png', PNG)
    note = started(app, text='')
    note.press('More to insert')
    choose(app, 'File…')
    choose_in_dialog(app, path)
    wait_until(lambda: blocks(app)[0][1], what='the link')
    (text, href), = blocks(app)[0][1]
    assert text == 'panel shot.png' and path_of(href) == path


def test_FL14_folder_links_a_folder_chosen(app):
    path = made(app, 'display/')
    note = started(app, text='')
    note.press('More to insert')
    choose(app, 'Folder…')
    choose_in_dialog(app, path)
    wait_until(lambda: blocks(app)[0][1], what='the link')
    (text, href), = blocks(app)[0][1]
    assert href.endswith('/') and path_of(href) == path


def test_FL15_files_copied_in_a_file_manager_paste_as_links_and_images(app):
    pdf, png = made(app, ODD), made(app, 'panel shot.png', PNG)
    note = started(app, text='')
    note.click_text(5, 10)
    source = file_manager('copy', pdf, png)
    try:
        app.inp.key('ctrl+v')
        wait_until(lambda: len(blocks(app)) == 2, what='two lines')
    finally:
        source.terminate()
    first, second = (p[1][0] for p in blocks(app))
    assert first[0] == ODD and path_of(first[1]) == pdf
    assert second[0] == 'image' and second[2] == 'panel shot.png'


def test_FL16_a_link_with_an_odd_name_copies_as_markdown_and_pastes_back(app):
    path = made(app, ODD)
    href = file_uri(path)
    note = started(app, doc=link_doc(href, ODD))
    note.click_text(400, 10)
    app.inp.key('ctrl+a')
    app.inp.key('ctrl+c')
    wait_until(lambda: href in (clipboard_text() or ''), what='the Markdown')
    assert clipboard_text().startswith('[데이터시트 #1 (v2) \\[rev 50%\\].pdf](file:///'), clipboard_text()
    app.inp.key('ctrl+end')
    app.inp.key('Return')
    app.inp.key('ctrl+v')
    wait_until(lambda: len(blocks(app)) == 2, what='pasted')
    assert blocks(app)[1][1][0] == (ODD, href), blocks(app)


def test_FL17_files_dropped_go_with_one_undo(app):
    a, b = made(app, 'a.pdf'), made(app, 'b.pdf')
    note = started(app)
    drop(app, [a, b], end_of_first_line(note))
    wait_until(lambda: len(blocks(app)) == 2, what='dropped')
    app.inp.key('ctrl+z')
    wait_until(lambda: blocks(app) == [('paragraph', ['hello world'])], what='undone at once')


def test_FL18_file_opens_where_files_were_last_chosen(app):
    a, b = made(app, 'a.pdf'), made(app, 'b.pdf')
    note = started(app, text='')
    note.press('More to insert')
    choose(app, 'File…')
    choose_in_dialog(app, a)
    wait_until(lambda: blocks(app)[0][1], what='the first link')
    note.press('More to insert')
    choose(app, 'File…')
    # A name alone is found in the folder the dialog opens on.
    choose_in_dialog(app, 'b.pdf')
    wait_until(lambda: len(blocks(app)[0][1]) == 2, what='the second link')
    assert path_of(blocks(app)[0][1][1][1]) == b


def test_FL19_text_dragged_in_a_note_still_moves(app):
    note = started(app, text='alpha beta')
    x, y = note.text_point(60, 10)          # in beta
    app.inp.click(x, y, count=2)
    # The word is selected, which a busy machine shows a moment late, or the
    # drag takes nothing.
    from tests.e2e.driver import drag_started, focused_text
    field = focused_text(note.frame)

    def selected():
        if Atspi.Text.get_n_selections(field) != 1:
            return ''
        r = Atspi.Text.get_selection(field, 0)
        return Atspi.Text.get_text(field, r.start_offset, r.end_offset).strip()
    wait_until(lambda: selected() == 'beta', what=lambda: f'beta selected, not {selected()!r}')
    # Longer than a double click lasts, or the drag's press is a third click.
    settle(0.8)
    sx, sy = note.text_point(2, 10)         # before alpha
    assert not drag_started()
    # Held until the drag has begun, which a busy machine does late.
    app.inp.drag((x, y), (sx, sy), steps=20, until=drag_started)
    wait_until(lambda: blocks(app)[0][1][0].replace(' ', '') == 'betaalpha', what='beta moved')
    assert len(blocks(app)) == 1


def test_FL20_edit_link_on_a_file_selected_whole_renames_it(app):
    from tests.e2e.test_blocks import link_form
    path = made(app, 'display_datasheet.pdf')
    pasted_link(app, path)
    app.inp.key('Home')
    app.inp.key('shift+Right')                 # the whole link
    app.inp.key('ctrl+k')
    link_form(app)
    app.inp.key('ctrl+a')
    app.inp.type('datasheet')
    app.inp.key('Return')
    wait_until(lambda: first_line(app) == [('datasheet', True), (' end', False)], what='the link renamed')
    assert blocks(app)[0][1][0] == ('datasheet', file_uri(path)), blocks(app)


def test_FL21_an_image_cannot_be_made_a_link(app):
    path = made(app, 'panel.png', PNG)
    note = started(app, text='')
    note.click_text(5, 10)
    source = file_manager('copy', path)
    try:
        app.inp.key('ctrl+v')
        wait_until(lambda: blocks(app)[0][1], what='the image')
    finally:
        source.terminate()
    (kind, _file, _name), = blocks(app)[0][1]
    assert kind == 'image'
    app.inp.key('ctrl+a')
    note.click_text(10, 10, button=3)
    from tests.e2e.web import menu_items as items
    link_row = next((i for i in items(app) if i.get_name().startswith('Link')), None)
    assert link_row is None or not link_row.get_state_set().contains(Atspi.StateType.ENABLED), 'Link… is off'
    app.inp.key('esc')
    app.inp.key('ctrl+k')
    settle(0.6)
    assert blocks(app)[0][1][0][0] == 'image', blocks(app)


def test_FL22_edit_link_from_a_selection_reaching_into_a_link_changes_that_link_alone(app):
    from tests.e2e.test_blocks import link_form
    path = made(app, 'display_datasheet_v2.pdf')
    href = file_uri(path)
    doc = {'type': 'doc', 'attrs': {'links': 1}, 'content': [
        {'type': 'paragraph', 'content': [
            {'type': 'text', 'text': 'display_datasheet_v2.pdf', 'marks': [{'type': 'link', 'attrs': {'href': href}}]}]},
        {'type': 'paragraph', 'content': [{'type': 'text', 'text': 'plain text here'}]}]}
    note = started(app, doc=doc)
    # From the end of the line of text up into the middle of the link.
    note.click_text(300, 32)
    app.inp.key('End')
    app.inp.key('shift+Up')
    settle(0.3)
    # A right click on the link's part selected, then Edit link….
    note.click_text(150, 10, button=3)
    choose(app, 'Edit link')
    link_form(app)
    app.inp.key('ctrl+a')
    app.inp.type('datasheet')
    app.inp.key('Return')
    wait_until(lambda: blocks(app)[0][1] == [('datasheet', href)], what='the whole link renamed')
    assert blocks(app)[1] == ('paragraph', ['plain text here']), blocks(app)


def pasted_link(app, path, above=''):
    """A link to path at the start of a line, pasted as a file manager
    copies it, then ' end' typed after it; above, a line typed before it."""
    note = started(app, text='')
    note.click_text(5, 10)
    if above:
        app.inp.type(above + '\n')
    source = file_manager('copy', path)
    try:
        app.inp.key('ctrl+v')
        wait_until(lambda: line_of(app, -1), what='the link')
    finally:
        source.terminate()
    app.inp.type(' end')
    wait_until(lambda: (line_of(app, -1) or [('', 0)])[-1][0] == ' end', what='the text after the link')
    return note


def line_of(app, index):
    """A line's text, each part with whether it is a link."""
    try:
        return [(n.get('text'), bool(n.get('marks'))) for n in saved_note(app)['doc']['content'][index]['content']]
    except (OSError, ValueError, KeyError, IndexError):
        return None


def first_line(app):
    return line_of(app, 0)


def line_shot(note):
    """The note's first line, as (pixbuf, its left on the screen), taken
    soon after a key, while the caret shows, as a key starts its blinking
    over."""
    from tests.e2e.driver import screenshot
    settle(0.2)
    x, y, _w, _h = note.box
    return screenshot('/tmp/e2e-line.png', (x, y + 34, 200, 30)), x


def dark_columns(pb, other=None):
    """The columns with a dark pixel, given other, only where other differs:
    what pb shows dark that other does not."""
    n, stride, data = pb.get_n_channels(), pb.get_rowstride(), pb.get_pixels()
    odata = other.get_pixels() if other else None
    cols = set()
    for y in range(pb.get_height()):
        for x in range(pb.get_width()):
            i = y * stride + x * n
            px = data[i:i + 3]
            if sum(px) < 450 and (odata is None or px != odata[i:i + 3]):
                cols.add(x)
    return sorted(cols)


@pytest.mark.parametrize('kind', ['folder', 'file'])
def test_FL25_at_a_chips_start_at_a_lines_start_the_caret_is_drawn_before_it(app, kind):
    path = made(app, 'display/' if kind == 'folder' else 'spec.pdf')
    note = pasted_link(app, path)
    app.inp.key('home')
    at_home, _x = line_shot(note)
    app.inp.key('end')
    at_end, _x = line_shot(note)
    # The caret at Home is what shows there and not with the caret at the
    # end; the icon is the line's first ink then.
    caret = dark_columns(at_home, at_end)
    icon = dark_columns(at_end)[0]
    assert caret and max(caret) <= icon, (caret, icon)
    app.inp.key('home')
    app.inp.type('X')
    wait_until(lambda: first_line(app) == [('X', False), (os.path.basename(path), True), (' end', False)],
               what='X typed before the link')


def test_FL25_at_a_chips_end_the_caret_is_drawn_after_it_out_of_its_ground(app):
    from tests.e2e.test_more import box
    note = pasted_link(app, made(app, 'display/'))
    app.inp.key('home')
    app.inp.key('right')                 # the chip's end
    by_chip, left = line_shot(note)
    app.inp.key('end')
    at_end, _left = line_shot(note)
    caret = [left + c for c in dark_columns(by_chip, at_end)]
    x, _y, w, _h = box(note, 'y')        # the name's last letter
    assert caret and min(caret) >= x + w + 3, (caret, x + w)


def typed_by_chip(app, keys, text, expected, above=''):
    """Keys from the end of the line with a chip, then text; the line as
    expected."""
    pasted_link(app, made(app, 'display/'), above)
    for key in keys:
        app.inp.key(key)
    app.inp.type(text)
    wait_until(lambda: line_of(app, -1) == expected, what=f'the line as {expected}')


CHIP_CASES = {
    'FL25 typed at its end goes after it': (['home', 'right'], 'X', [('display', True), ('X end', False)]),
    'FL26 Left from after it goes before it whole': (['left'] * 5, 'X', [('X', False), ('display', True), (' end', False)]),
    'FL26 Right from before it goes after it whole': (['home', 'right'], 'X', [('display', True), ('X end', False)]),
    'FL26 Shift+Left selects it whole': (['left'] * 4 + ['shift+left'], 'X', [('X end', False)]),
    'FL26 Shift+Right selects it whole': (['home', 'shift+right'], 'X', [('X end', False)]),
    'FL27 Backspace after it takes it whole': (['left'] * 4 + ['backspace'], 'X', [('X end', False)]),
    'FL27 Delete before it takes it whole': (['home', 'delete'], 'X', [('X end', False)]),
    'FL27 Ctrl+Z brings it back': (['left'] * 4 + ['backspace', 'ctrl+z'], 'X',
                                   [('display', True), ('X end', False)]),
}


@pytest.mark.parametrize('case', list(CHIP_CASES))
def test_chip(app, case):
    typed_by_chip(app, *CHIP_CASES[case])


def test_FL28_down_into_a_chip_goes_to_its_end_never_into_its_name(app):
    # Down from above the middle of its name.
    typed_by_chip(app, ['ctrl+home', 'right', 'right', 'right', 'right', 'down'], 'X',
                  [('display', True), ('X end', False)], above='abcdefghij')
