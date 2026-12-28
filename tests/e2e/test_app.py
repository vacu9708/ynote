"""A. Starting, saving, and files: see BEHAVIORS.md."""
import glob
import json
import os
import subprocess

import pytest

from tests.e2e.driver import settle, wait_until
from tests.e2e.web import WebNote, assert_saved, menu_open, saved_note




def note(title, text='', **fields):
    """A note as Ynote saves it, with one line of text."""
    content = [{'type': 'text', 'text': text}] if text else []
    return dict({'id': title, 'title': title, 'x': 100, 'y': 80, 'w': 500, 'h': 400,
                 'doc': {'type': 'doc', 'content': [{'type': 'paragraph', 'content': content}]}},
                **fields)


def write(app, notes):
    """notes.json as given, raw if a string."""
    os.makedirs(app.conf, exist_ok=True)
    with open(app.notes_file, 'w', encoding='utf-8') as f:
        if isinstance(notes, str):
            f.write(notes)
        else:
            json.dump(notes, f, ensure_ascii=False)


def inside(box, x, y):
    bx, by, bw, bh = box
    return bx <= x <= bx + bw and by <= y <= by + bh


def clicked_into(app, title):
    """The note titled title, clicked into once it has its editor, when it
    takes keys: on a busy machine, what was typed before that was lost."""
    note = WebNote(app, app.note(title).frame)
    note.wait_for_editor()
    note.click_text(200, 10)
    note.wait_for_keys()
    return note


def test_A1_with_no_notes_a_new_note_opens_at_the_pointer(app):
    from tests.e2e.driver import another_window
    # The pointer over another app's window, where an X app such as Ynote
    # can see it: Xwayland knows where it is only over an X window.
    window = another_window(500, 350, 400, 300)
    try:
        _ok, x, y = window.get_window().get_origin()
        x, y = x + 200, y + 150
        app.inp.move(x, y)
        wait_until(lambda: app.inp.where() == (x, y), what='the pointer over the window')
        app.start()
        notes = app.notes()
        assert len(notes) == 1
        assert inside(notes[0].box(), x, y)
    finally:
        window.destroy()


def test_A2_one_hidden_note_and_none_shown_opens_it_where_it_was(app):
    write(app, [note('only', 'text', hidden=True, x=300, y=200)])
    app.inp.move(1300, 800)
    app.start()
    assert app.note('only').box()[:2] == (300, 200)


def test_A3_several_hidden_notes_and_none_shown_show_the_latest_hidden_where_it_was(app):
    # b hidden last: the hidden notes are kept latest first.
    write(app, [note('a', hidden=True, sort_order=1.0),
                note('b', hidden=True, sort_order=0.0, x=300, y=200)])
    app.inp.move(1300, 800)
    app.start()
    assert app.note('b').box()[:2] == (300, 200)
    settle(0.5)
    assert [n.title for n in app.notes()] == ['b']
    assert not menu_open(app)


def test_A4_a_change_is_saved_without_quitting(app):
    write(app, [note('t', 'x')])
    app.start()
    n = WebNote(app, app.note('t').frame)
    # Right of the text: the cursor at its end. A moment for the editor to
    # take the focus, or a loaded machine loses the first keys.
    n.click_text(200, 10)
    n.wait_for_keys()
    app.inp.type(' saved text')
    assert_saved(app, "paragraph('x saved text')", note_id='t', timeout=10)


def test_A5_starting_keeps_a_copy_of_the_notes_as_the_backup(app):
    write(app, [note('t', 'kept')])
    app.start()
    with open(app.notes_file + '.bak', encoding='utf-8') as f:
        assert json.load(f)[0]['doc']['content'] == note('t', 'kept')['doc']['content']


def test_A5b_notes_of_1x_open_converted_and_are_kept_as_notes_old(app):
    app.write_notes([{'id': 'old', 'title': 'old', 'text': 'from Ynote 1',
                      'x': 100, 'y': 80, 'w': 500, 'h': 400}])
    with open(app.notes_file, encoding='utf-8') as f:
        before = f.read()
    app.start()
    app.note('old')
    # Saved in today's format at once, the old file kept beside.
    assert_saved(app, "paragraph('from Ynote 1')", note_id='old')
    with open(os.path.join(app.conf, 'notes-old.json'), encoding='utf-8') as f:
        assert f.read() == before


def test_A6_an_empty_notes_file_does_not_replace_a_good_backup(app):
    write(app, [])
    with open(app.notes_file + '.bak', 'w') as f:
        json.dump([note('t', 'precious')], f)
    app.start()
    with open(app.notes_file + '.bak') as f:
        assert json.load(f)[0]['doc']['content'] == note('t', 'precious')['doc']['content']


def test_A7_an_unreadable_notes_file_is_kept_aside_with_a_warning(app):
    images = os.path.join(app.conf, 'images')
    os.makedirs(images)
    with open(os.path.join(images, 'a.png'), 'wb') as f:
        f.write(b'\x89PNG\r\n\x1a\n')
    write(app, '{ not json')
    app.start()
    dialog = app.dialog()
    assert any('could not read' in t for t in app.texts_in(dialog))
    broken = glob.glob(app.notes_file + '.broken-*')
    assert len(broken) == 1
    with open(broken[0]) as f:
        assert f.read() == '{ not json'
    # Started again, with the new note saved, the file set aside may still
    # use the image: it stays.
    app.quit()
    assert len(app.saved()) == 1
    app.start()
    app.notes()
    settle(1)
    assert os.path.exists(os.path.join(images, 'a.png'))


def test_A8_a_note_that_fails_to_open_is_saved_back_unchanged(app):
    bad = note('bad', 'x', font_size='not a number')
    write(app, [note('good', 'fine'), bad])
    app.start()
    app.dialog()
    app.quit()
    saved = {n['title']: n for n in app.saved()}
    assert saved['bad'] == bad
    assert saved['good']['doc']['content'] == note('good', 'fine')['doc']['content']


def test_A9_notes_open_stacked_as_they_were_saved(app):
    from tests.e2e.web import color_at
    low = note('low', x=200, y=150, w=400, h=400, color='yellow', stack=1)
    high = note('high', x=400, y=350, w=400, h=400, color='blue', stack=0)
    write(app, [low, high])
    app.start()
    # Low was on top when saved, so the place they share shows it, once
    # both are drawn.
    wait_until(lambda: color_at(500, 500) == color_at(250, 300) != color_at(750, 700),
               what='the shared place showing low')


def test_A10_notes_are_saved_readably_with_korean_as_it_is(app):
    write(app, [note('t', 'x')])
    app.start()
    n = WebNote(app, app.note('t').frame)
    # Right of the text: the cursor at its end. A moment for the editor to
    # take the focus, or a loaded machine loses the first keys.
    n.click_text(200, 10)
    n.wait_for_keys()
    app.inp.type(' 한글')
    # Quit once it is saved: on a busy machine, quitting right after the
    # keys ended Ynote before the note had taken them.
    wait_until(lambda: '한글' in json.dumps(saved_note(app, 't')['doc'], ensure_ascii=False),
               what='the Korean saved')
    app.quit()
    with open(app.notes_file, encoding='utf-8') as f:
        raw = f.read()
    assert '한글' in raw and '\\u' not in raw


def test_A11_starting_ynote_again_keeps_one_running(app):
    write(app, [note('t')])
    app.start()
    env = dict(os.environ, HOME=app.home)
    second = subprocess.run(app.command, env=env, timeout=20)
    assert second.returncode == 0
    settle(0.5)
    assert len(app.notes()) == 1
    assert app.proc.poll() is None


def test_A13_quitting_while_delete_asks_quits_and_keeps_the_note(app):
    write(app, [note('t', 'some text')])
    app.start()
    n = WebNote(app, app.note('t').frame)
    n.press('Note menu')
    from tests.e2e.web import choose
    choose(app, 'Delete')
    n.button('Delete')
    app.quit()
    assert app.proc.poll() is not None
    assert saved_note(app, 't')['doc']['content'] == note('t', 'some text')['doc']['content']


def test_A14_a_note_saved_off_screen_is_moved_onto_it(app):
    write(app, [note('far', x=5000, y=4000)])
    app.start()
    x, y, w, h = app.note('far').box()
    assert 0 <= x < 1600 and 0 <= y < 1000


def test_A17_a_moved_and_resized_note_opens_where_it_was(app):
    write(app, [note('t', x=200, y=150, w=500, h=400)])
    app.start()
    t = app.note('t')
    # Its title bar drawn, which takes the press that moves it only then.
    WebNote(app, t.frame).button('Note menu')
    x, y, w, h = t.box()
    # Drag the title bar, away from its buttons.
    app.inp.drag((x + 120, y + 16), (x + 120 + 300, y + 16 + 200),
                 until=lambda: t.box()[0] >= x + 250)
    mx, my, mw, mh = t.box()
    app.inp.drag((mx + mw - 2, my + mh // 2), (mx + mw + 100, my + mh // 2),
                 until=lambda: t.box()[2] >= mw + 80)
    moved = t.box()
    app.quit()
    saved = saved_note(app, 't')
    assert (saved['x'], saved['y'], saved['w'], saved['h']) == moved
    app.start()
    assert app.note('t').box() == moved


def test_A12_ynote_version_prints_the_version():
    out = subprocess.run(['ynote', '--version'], capture_output=True, text=True, timeout=20)
    assert out.stdout.startswith('Ynote ')



# ---------------------------------------------------------------- notes kept unchanged

# A document the editor cannot read: a kind of block it does not know.
UNREADABLE = {'type': 'doc', 'content': [
    {'type': 'paragraph', 'content': [{'type': 'text', 'text': 'precious'}]},
    {'type': 'hologram', 'attrs': {'angle': 3}}]}


def kept_unchanged(app, locked, notice):
    """locked opened beside a plain note: the notice shows on it, typing in
    it changes nothing, and once the other note is edited and every note
    saved, it is saved as it was, but for where it is."""
    from tests.e2e.web import text_holding
    locked = dict(locked, id='locked', title='locked', x=560)
    write(app, [note('plain', 'a'), locked])
    app.start()
    kept = WebNote(app, app.note('locked').frame)
    wait_until(lambda: text_holding(kept, notice), what='the notice')
    kept.click_text(60, 60)
    app.inp.type('x')
    plain = WebNote(app, app.note('plain').frame)
    plain.click_text(200, 10)
    app.inp.key('end')
    app.inp.type('b')
    assert_saved(app, "paragraph('ab')", note_id='plain')
    saved = saved_note(app, 'locked')
    for key, value in locked.items():
        if key not in ('x', 'y', 'w', 'h'):
            assert saved.get(key) == value, (key, saved.get(key))


def test_A18_a_note_the_editor_cannot_read_is_kept_unchanged(app):
    kept_unchanged(app, note('t', doc=UNREADABLE), 'could not read')


def test_A18_a_note_whose_document_is_not_one_is_kept_unchanged(app):
    kept_unchanged(app, note('t', doc='not a document'), 'could not read')


def test_A19_a_note_a_newer_ynote_saved_is_kept_unchanged_with_what_it_added(app):
    kept_unchanged(app, note('t', 'from the future', format=99, pinned_to='somewhere'), 'newer Ynote')


def test_A19_a_locked_note_keeps_every_image(app):
    images = os.path.join(app.conf, 'images')
    os.makedirs(images)
    with open(os.path.join(images, 'other.png'), 'wb') as f:
        f.write(b'\x89PNG\r\n\x1a\n')
    # Beside it, not over it, so the click goes to the plain note.
    write(app, [note('plain', 'a'), note('t', format=99, x=560)])
    app.start()
    clicked_into(app, 'plain')
    app.inp.type('b')
    assert_saved(app, "paragraph('ab')", note_id='plain')
    assert os.path.exists(os.path.join(images, 'other.png'))


def test_A20_fields_ynote_does_not_know_are_kept_when_a_note_is_saved(app):
    write(app, [note('t', 'a', pinned_to='somewhere')])
    app.start()
    clicked_into(app, 't')
    app.inp.type('b')
    assert_saved(app, "paragraph('ab')", note_id='t')
    saved = saved_note(app, 't')
    assert saved['pinned_to'] == 'somewhere' and saved['format'] == 1


def test_A21_each_day_ynote_starts_keeps_a_copy_of_the_notes(app):
    import datetime
    write(app, [note('t', 'kept')])
    app.start()
    app.note('t')
    copy = os.path.join(app.conf, 'backups', f'notes-{datetime.date.today():%Y-%m-%d}.json')
    with open(copy, encoding='utf-8') as f:
        assert json.load(f)[0]['doc']['content'] == note('t', 'kept')['doc']['content']


def test_A22_running_into_a_new_day_the_first_save_keeps_a_copy_of_the_notes(app):
    import datetime
    # Ynote's clock, a day on once the file says so (libfaketime).
    clock = os.path.join(app.home, 'clock')
    with open(clock, 'w') as f:
        f.write('+0d')
    app.env.update(
        LD_PRELOAD=glob.glob('/usr/lib/*/faketime/libfaketime.so.1')[0],
        FAKETIME_TIMESTAMP_FILE=clock, FAKETIME_CACHE_DURATION='1',
        FAKETIME_DONT_FAKE_MONOTONIC='1')
    write(app, [note('t', 'x')])
    app.start()
    n = WebNote(app, app.note('t').frame)
    n.click_text(200, 10)
    n.wait_for_keys()
    app.inp.type(' a')
    assert_saved(app, "paragraph('x a')", note_id='t', timeout=10)
    backups = os.path.join(app.conf, 'backups')
    assert len(os.listdir(backups)) == 1
    with open(clock, 'w') as f:
        f.write('+1d')
    settle(1.5)
    app.inp.type(' b')
    assert_saved(app, "paragraph('x a b')", note_id='t', timeout=10)
    # The notes as they were before that save, as at the end of the day before.
    copy = os.path.join(backups, f'notes-{datetime.date.today() + datetime.timedelta(days=1):%Y-%m-%d}.json')
    with open(copy, encoding='utf-8') as f:
        assert json.load(f)[0]['doc']['content'] == note('t', 'x a')['doc']['content']


def test_A20_a_note_with_a_line_break_is_saved_as_format_3(app):
    write(app, [note('plain', 'a'), note('t', 'a', x=560)])
    app.start()
    clicked_into(app, 'plain')
    app.inp.type('b')
    assert_saved(app, "paragraph('ab')", note_id='plain')
    clicked_into(app, 't')
    app.inp.key('shift+enter')
    app.inp.type('c')
    assert_saved(app, "paragraph('a' hard_break() 'c')", note_id='t')
    assert saved_note(app, 't')['format'] == 3 and saved_note(app, 'plain')['format'] == 1


def test_A20_a_note_with_an_indented_first_item_is_saved_as_format_2(app):
    held = {'type': 'doc', 'content': [{'type': 'bullet_list', 'content': [{
        'type': 'list_item', 'attrs': {'checked': None}, 'content': [{'type': 'bullet_list', 'content': [{
            'type': 'list_item', 'attrs': {'checked': None},
            'content': [{'type': 'paragraph', 'content': [{'type': 'text', 'text': 'a'}]}]}]}]}]}]}
    write(app, [note('plain', 'a'), note('t', doc=held, x=560)])
    app.start()
    clicked_into(app, 'plain')
    app.inp.type('b')
    assert_saved(app, "paragraph('ab')", note_id='plain')
    assert saved_note(app, 't')['format'] == 2 and saved_note(app, 'plain')['format'] == 1


def test_A23_opens_on_a_display_naming_another_computers_accessibility_bus(app):
    def root_bus(*args):
        return subprocess.run(['xprop', '-root', *args, 'AT_SPI_BUS'],
                              check=True, capture_output=True, text=True).stdout

    def name_bus(address):
        subprocess.run(['xprop', '-root', '-f', 'AT_SPI_BUS', '8s', '-set', 'AT_SPI_BUS', address],
                       check=True)

    before = root_bus()
    write(app, [note('t', 'a')])
    name_bus('unix:path=/nonexistent/at-spi/bus_0')
    try:
        app.start()
        clicked_into(app, 't')
        app.inp.type('b')
        assert_saved(app, "paragraph('ab')", note_id='t')
        assert app.proc.poll() is None
    finally:
        if '"' in before:
            name_bus(before.split('"')[1])
        else:
            root_bus('-remove')
