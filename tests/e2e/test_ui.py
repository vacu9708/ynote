"""T. The window of a note: its bars, menus, and find. See BEHAVIORS.md."""
import pytest

from tests.e2e.driver import center, clipboard_text, extents, find_all, name, role, settle, showing, wait_until
from tests.e2e.web import (
    assert_saved, choose, menu, menu_button, menu_items, menu_open, saved_field, saved_note, start)



EXPAND_CLOSED = '▸ '
EXPAND_END = '⁤'


def test_T1_a_toolbar_button_applies_its_format_to_the_selection(app, inp):
    note = start(app, 'hello world')
    inp.key('shift+home')
    note.press('Bold')
    assert_saved(app, "paragraph('hello world'[strong])")


def test_T2_a_menu_reaches_past_a_small_note_and_its_item_applies(app, inp):
    note = start(app, 'hello', w=240, h=240)
    note.press('More to insert')
    _mx, my, _mw, mh = extents(menu(app))
    _nx, ny, _nw, nh = note.box
    # Above the note, or below it where there is no room above.
    assert my < ny or my + mh > ny + nh, 'the menu stays inside the note'
    choose(app, 'Divider')
    assert not menu_open(app)
    inp.type('below')
    assert_saved(app, "paragraph('hello') horizontal_rule() paragraph('below')")


def test_T3_a_click_outside_a_menu_closes_it_and_does_nothing_else(app, inp):
    note = start(app, 'hello')
    note.press('Note menu')
    menu(app)
    note.click_text(2, 10)          # on the text, before "hello"
    wait_until(lambda: not menu_open(app), what='the menu to close')
    inp.type('X')
    assert_saved(app, "paragraph('helloX')")


def test_T4_keys_move_in_a_menu_and_enter_chooses(app, inp):
    note = start(app, 'hello')
    note.press('More to insert')
    menu(app)
    inp.key('down')                 # Quote, the first
    inp.key('enter')
    wait_until(lambda: not menu_open(app), what='the menu to close')
    assert_saved(app, "blockquote(paragraph('hello')) paragraph()")


def test_T5_esc_closes_a_menu_and_nothing_changes(app, inp):
    note = start(app, 'hello')
    note.press('More to insert')
    menu(app)
    inp.key('down')
    inp.key('esc')
    wait_until(lambda: not menu_open(app), what='the menu to close')
    inp.type('!')
    assert_saved(app, "paragraph('hello!')")


def test_T6_a_color_from_the_note_menu_is_the_notes_and_saved(app, inp):
    note = start(app, 'hello')
    note.press('Note menu')
    inp.click(*center(menu_button(app, 'Blue')))
    saved_field(app, 'color', 'blue')


def test_T7_font_size_from_the_note_menu_is_saved(app, inp):
    note = start(app, 'hello')
    note.press('Note menu')
    inp.click(*center(menu_button(app, 'A+')))
    inp.click(*center(menu_button(app, 'A+')))
    saved_field(app, 'font_size', 16)


def test_T7b_ctrl_scroll_makes_the_text_larger_or_smaller(app, inp):
    note = start(app, 'hello')
    x, y = note.text_point(20, 10)
    inp.scroll(x, y, down=False, notches=2, mods=('ctrl',))
    saved_field(app, 'font_size', 16)
    inp.scroll(x, y, down=True, notches=1, mods=('ctrl',))
    saved_field(app, 'font_size', 15)


def test_T7b_ctrl_scroll_stops_at_the_largest_size(app, inp):
    note = start(app, 'hello', font_size=31)
    x, y = note.text_point(20, 10)
    inp.scroll(x, y, down=False, notches=3, mods=('ctrl',))
    saved_field(app, 'font_size', 32)


def test_T8_right_click_in_a_table_cell_adds_a_row(app, inp):
    rows = [[{'text': 'k'}, {'text': 'v'}], [{'text': 'a'}, {'text': 'b'}]]
    note = start(app, '￼', tables=[{'offset': 0, 'rows': rows}])
    note.click_text(14, 18, button=3)   # in "k", the first cell
    choose(app, 'Add row below')
    assert_saved(app, "table(table_row(table_header(paragraph('k')) table_header(paragraph('v'))) "
                      "table_row(table_cell(paragraph()) table_cell(paragraph())) "
                      "table_row(table_cell(paragraph('a')) table_cell(paragraph('b')))) paragraph()")


def test_T9_copy_on_a_code_block_copies_the_whole_block(app, inp):
    note = start(app, 'ls -l\npwd', code_ranges=[[0, 9]])
    copy = note.find_button('Copy')
    inp.move(*center(copy))
    settle(0.3)
    inp.click(*center(copy))
    wait_until(lambda: clipboard_text() == 'ls -l\npwd', what='the block on the clipboard')


def test_T9b_copy_stays_pressed_until_the_pointer_leaves_it(app, inp):
    from tests.e2e.driver import set_clipboard
    note = start(app, 'ls -l\npwd', code_ranges=[[0, 9]])
    at = center(note.find_button('Copy'))
    inp.move(*at)
    settle(0.3)
    inp.click(*at)
    wait_until(lambda: clipboard_text() == 'ls -l\npwd', what='the block on the clipboard')
    set_clipboard('-')
    inp.click(*at)                          # still on it: nothing
    settle(1)
    assert clipboard_text() == '-'
    inp.move(at[0], at[1] + 120)            # away, and back
    settle(0.3)
    inp.move(*at)
    settle(0.3)
    inp.click(*at)
    wait_until(lambda: clipboard_text() == 'ls -l\npwd', what='copied again')


def test_T10_delete_asks_on_the_note_and_deletes_it(app, inp):
    note = start(app, 'hello')
    note.press('Note menu')
    choose(app, 'Delete note')
    note.press('Delete')
    wait_until(lambda: app.saved() == [], what='no saved notes')



def test_T10b_delete_deletes_a_note_with_no_title_and_nothing_in_it_at_once(app, inp):
    from tests.e2e.web import NOTE, WebNote
    app.write_notes([dict(NOTE, title='', text='')])
    app.start()
    note = WebNote(app, app.note('Untitled').frame)
    note.press('Note menu')
    choose(app, 'Delete note')
    wait_until(lambda: app.saved() == [], what='no saved notes')


def test_T10c_delete_asks_for_a_note_with_a_title_or_anything_in_it(app, inp):
    from tests.e2e.web import NOTE, WebNote
    app.write_notes([dict(NOTE, id='a', title='', text='some text', x=40),
                     dict(NOTE, id='b', title='Kept', text='', x=700)])
    app.start()
    for title in ('Untitled', 'Kept'):
        note = WebNote(app, app.note(title).frame)
        note.press('Note menu')
        choose(app, 'Delete note')
        note.press('Cancel')
    settle(0.3)
    assert len(app.saved()) == 2

def test_T11_f2_renames_the_note(app, inp):
    start(app, 'hello')
    inp.key('F2')
    inp.type('Renamed')
    inp.key('enter')
    saved_field(app, 'title', 'Renamed')
    app.note('Renamed')


def title_start_ink(note):
    """The share of dark pixels where the title starts, right of the title
    bar's chevron."""
    from tests.e2e.driver import screenshot
    x, y, _w, _h = note.box
    pb = screenshot('/tmp/e2e-title.png', (x + 32, y + 8, 120, 18))
    n, rowstride, data = pb.get_n_channels(), pb.get_rowstride(), pb.get_pixels()
    dark = sum(1 for row in range(pb.get_height()) for col in range(pb.get_width())
               if sum(data[row * rowstride + col * n + k] for k in range(3)) / 3 < 110)
    return dark / (pb.get_width() * pb.get_height())


def test_T11b_a_long_title_renamed_shows_from_its_start(app, inp):
    note = start(app, 'hello')
    long_title = 'A very long title ' * 8
    inp.key('F2')
    inp.type(long_title)
    inp.key('enter')
    saved_field(app, 'title', long_title.strip())
    wait_until(lambda: title_start_ink(note) > 0.03, what=lambda: f'the title drawn from its start: {title_start_ink(note)}')


def test_T12_find_moves_through_matches_and_esc_leaves_the_current_selected(app, inp):
    start(app, 'aa bb aa')
    inp.key('ctrl+f')
    inp.type('aa')
    inp.key('enter')                # the second "aa"
    inp.key('esc')
    inp.type('X')
    assert_saved(app, "paragraph('aa bb X')")


def test_T13_a_match_in_a_folded_expand_opens_it(app, inp):
    start(app, f'top\n{EXPAND_CLOSED}T\nsecret\n{EXPAND_END}')
    inp.key('ctrl+f')
    inp.type('secret')
    inp.key('esc')
    inp.type('X')
    assert_saved(app, "paragraph('top') expand(expand_title('T') paragraph('X')) paragraph()")
    assert saved_note(app)['doc']['content'][1]['attrs']['open'] is True


def tooltip(note, expected):
    """Wait for the tooltip to read expected; found again each time, as
    WebKit 2.50 (22.04) makes it anew when its text changes."""
    def read():
        for tip in find_all(note.frame, lambda a: role(a) == 'tool tip'):
            try:
                if showing(tip) and name(tip) == expected:
                    return True
            except Exception:
                pass
        return None
    wait_until(read, what=f'the tooltip {expected!r}')


def test_T15_a_tools_tooltip_shows_its_name_markdown_and_keys(app, inp):
    note = start(app, 'hello')
    inp.move(*center(note.button('Bold')))
    tooltip(note, 'Bold**text**CtrlB')
    inp.move(*center(note.button('More to insert')))
    tooltip(note, 'More to insert')


def test_T14_a_narrow_note_puts_the_toolbar_end_into_plus(app, inp):
    note = start(app, 'hello', w=230, h=240)
    shown = note.buttons()
    assert 'Bold' in shown and 'Table' not in shown
    note.press('More to insert')
    first = [i.get_name() for i in menu_items(app)]
    assert any(n.startswith('Table') for n in first[:4]), first


def test_T16_a_note_is_not_resized_smaller_than_it_can_be_used(app, inp):
    note = start(app, 'hello')
    x, y, w, h = note.box
    inp.drag((x + w - 3, y + h - 3), (x + 10, y + 10))
    settle(0.5)
    _x, _y, w, h = note.box
    assert w >= 180 and h >= 120, (w, h)


def test_T17_a_note_saved_too_small_opens_at_the_least_size(app, inp):
    note = start(app, 'hello', w=20, h=10)
    _x, _y, w, h = note.box
    assert w >= 180 and h >= 120, (w, h)


def hide(app, inp, title):
    note = app.note(title)
    from tests.e2e.web import WebNote
    WebNote(app, note.frame).press('Hide note')


def test_T18_hidden_notes_lists_them_latest_hidden_first_and_shows_one(app, inp):
    notes = [{'id': n, 'title': n, 'text': n, 'x': 60 + 360 * i, 'y': 80, 'w': 300, 'h': 300}
             for i, n in enumerate(['test', 'a', 'b'])]
    app.write_notes(notes)
    app.start()
    hide(app, inp, 'a')
    hide(app, inp, 'b')
    from tests.e2e.web import WebNote
    note = WebNote(app, app.note('test').frame)
    note.press('Note menu')
    choose(app, 'Hidden notes')

    def names():
        return [i.get_name() for i in menu_items(app)]
    wait_until(lambda: [n[:1] for n in names()[:2]] == ['b', 'a'],
               what=lambda: f'b, then a: {names()}')
    choose(app, 'a')
    app.note('a')
    wait_until(lambda: saved_note(app, 'a').get('hidden') is False, what='a shown')


def test_T19_show_all_shows_every_hidden_note(app, inp):
    notes = [{'id': n, 'title': n, 'text': n, 'x': 60 + 360 * i, 'y': 80, 'w': 300, 'h': 300}
             for i, n in enumerate(['test', 'a', 'b'])]
    app.write_notes(notes)
    app.start()
    hide(app, inp, 'a')
    hide(app, inp, 'b')
    from tests.e2e.web import WebNote
    WebNote(app, app.note('test').frame).press('Note menu')
    choose(app, 'Hidden notes')
    choose(app, 'Show all')
    app.note('a')
    app.note('b')


def test_T20_f1_shows_help_the_shortcuts_with_their_keys_and_the_version(app, inp):
    from tests.e2e.driver import Atspi
    from ynote import __version__
    start(app, 'hello')
    inp.key('F1')

    def page():
        """The page's text, a line a row, and what holds it."""
        for window in app.windows():
            if role(window) != 'window':
                continue
            for acc in find_all(window, lambda a: a.get_text_iface() is not None, limit=40):
                text = Atspi.Text.get_text(acc, 0, Atspi.Text.get_character_count(acc))
                if 'Bold' in text:
                    return acc, text
        return None
    acc, text = wait_until(page, what='the shortcuts')
    assert 'Ynote' in text and __version__ in text and 'Ctrl' in text, text[:400]
    lines = text.split('\n')
    # Insert led by /; Undo, Redo, and Paste under one Edit; Help itself left out.
    assert lines[lines.index('INSERT') + 1] == 'Anything, typed after /' and 'EDIT' in lines, lines
    assert not {'Help', 'UNDO AND REDO', 'COPY AND PASTE', 'INSERT ANYTHING'} & set(lines), lines

    def right(md):
        end = text.index('\n' + md + '\n') + len(md)
        box = Atspi.Text.get_character_extents(acc, end, Atspi.CoordType.SCREEN)
        return box.x + box.width
    # The Markdown lines up down a column, whatever keys stand beside it.
    rights = [right(md) for md in ('# text', '```', '[text](url)', '/table')]
    assert max(rights) - min(rights) <= 2, rights
    assert 'ynote install-claude-skill' in text, text


def test_T21_a_collapsed_note_is_its_title_bar(app, inp):
    note = start(app, 'hello')
    note.press('Collapse')
    wait_until(lambda: 30 <= note.box[3] <= 40, what='the note as tall as its title bar')
    note.press('Expand')
    wait_until(lambda: note.box[3] >= 300, what='the note back at its height')


def test_T22_a_click_outside_closes_the_shortcuts(app, inp):
    from tests.e2e.driver import Atspi, another_window

    def shortcuts_shown():
        for window in app.windows():
            if role(window) != 'window':
                continue
            for acc in find_all(window, lambda a: a.get_text_iface() is not None, limit=40):
                if 'Bold' in Atspi.Text.get_text(acc, 0, Atspi.Text.get_character_count(acc)):
                    return True
        return False
    # Another app's window where the click goes, as the desktop is one on
    # Ubuntu, there before the note, which a new window would take the
    # focus from.
    other = another_window(1300, 750)
    try:
        start(app, 'hello')
        inp.key('F1')
        wait_until(shortcuts_shown, what='the shortcuts')
        inp.click(1400, 850)
        wait_until(lambda: not shortcuts_shown(), what='the shortcuts to close')
    finally:
        other.destroy()
    app.note('test')


def test_T23_the_note_menu_starts_with_new_note_and_hidden_notes_and_ends_with_delete(app, inp):
    note = start(app, 'hello')
    note.press('Note menu')
    names = [i.get_name() for i in menu_items(app)]
    assert names[0].startswith('New note') and names[1].startswith('Hidden notes'), names
    assert names[-1].startswith('Delete note'), names


def test_T24_a_wheel_notch_scrolls_as_far_as_in_1x(app, inp):
    note = start(app, '\n'.join(f'line {i}' for i in range(200)), h=700)
    from tests.e2e.web import text_holding
    from tests.e2e.driver import Atspi

    def top_of(needle):
        acc, at = text_holding(note, needle)
        return Atspi.Text.get_character_extents(acc, at, Atspi.CoordType.SCREEN).y
    before = top_of('line 30')
    x, y = note.text_point(80, 100)
    inp.scroll(x, y, down=True, notches=1)
    # The first move seen is the whole of it.
    at_once = wait_until(lambda: before - top_of('line 30'), what='the note scrolled')
    from tests.e2e.driver import steady
    moved = steady(lambda: before - top_of('line 30'), still=0.6, what='the scroll to end')
    # As far as GTK's step, the view's height to the 2/3 power, about 75px
    # here, and all of it at once, not animated.
    assert 65 <= moved <= 90, moved
    assert at_once == moved, (at_once, moved)


def test_T25_all_notes_stays_where_it_is_as_it_is_turned_on_and_off(app, inp):
    note = start(app, 'hello')
    inp.key('ctrl+f')
    settle(0.3)
    from tests.e2e.driver import extents

    def all_box():
        found = [b for b in find_all(note.frame, lambda a: role(a) in ('button', 'push button', 'toggle button'))
                 if showing(b) and name(b) == 'All notes']
        return extents(found[0]) if found else None
    before = wait_until(all_box, what='All notes')
    inp.key('alt+a')
    settle(0.4)
    assert all_box() == before
    inp.key('alt+a')
    settle(0.4)
    assert all_box() == before


def test_T29_find_fits_a_note_made_narrow_while_it_is_open(app, inp):
    note = start(app, 'hello', w=420, h=300)
    inp.key('ctrl+f')
    settle(0.3)
    x, y, w, h = note.box
    inp.drag((x + w - 3, y + h - 3), (x + 10, y + h - 3))
    wait_until(lambda: note.box[2] < 220, what=lambda: f'the note narrow: {note.box}')
    nx, ny, nw, nh = note.box

    def controls():
        # The box to type in, not the bottom bar's Find button; WebKit 2.50
        # (22.04) names its role embedded.
        found = [a for a in find_all(note.frame, lambda a: (role(a) in ('entry', 'embedded') and name(a) == 'Find')
                                     or (role(a) in ('button', 'push button', 'toggle button')
                                         and name(a) in ('Aa', '.*', 'Previous match (Shift+Enter)',
                                                         'Next match (Enter)', 'All notes', 'Close (Esc)')))
                 if showing(a)]
        return {name(a): extents(a) for a in found}
    boxes = wait_until(lambda: len(controls()) == 7 and controls(), what='the find controls')
    for label, (bx, by, bw, bh) in boxes.items():
        assert nx <= bx and bx + bw <= nx + nw and ny <= by and by + bh <= ny + nh, (label, boxes, note.box)
    items = list(boxes.items())
    for i, (a, (ax, ay, aw, ah)) in enumerate(items):
        for b, (bx, by, bw, bh) in items[i + 1:]:
            assert ax + aw <= bx or bx + bw <= ax or ay + ah <= by or by + bh <= ay, (a, b, boxes)
    assert boxes['Find'][2] >= 40, boxes


def test_T26_a_menu_closes_when_another_window_becomes_active(app, inp):
    from tests.e2e.driver import Gtk, pump
    note = start(app, 'hello')
    note.press('Note menu')
    menu(app)
    other = Gtk.Window(title='another app')
    other.set_default_size(300, 200)
    other.move(900, 500)
    other.show_all()
    try:
        # Made active by the window manager, as a click on another app on a
        # Wayland desktop does, which Ynote never sees.
        d = inp.d
        from Xlib import X, protocol
        xid = other.get_window().get_xid()
        target = d.create_resource_object('window', xid)
        ev = protocol.event.ClientMessage(window=target, client_type=d.intern_atom('_NET_ACTIVE_WINDOW'),
                                          data=(32, [2, X.CurrentTime, 0, 0, 0]))
        d.screen().root.send_event(ev, event_mask=X.SubstructureRedirectMask | X.SubstructureNotifyMask)
        d.flush()
        for _ in range(10):
            pump()
            settle(0.1)
        wait_until(lambda: not menu_open(app), what='the menu to close')
    finally:
        other.destroy()
        pump()


def test_T27_one_dialog_at_a_time_a_second_brings_the_first_forward(app, inp):
    from tests.e2e.driver import role
    from tests.e2e.web import NOTE, WebNote
    # b right of where the dialog, as large as a file dialog is, shows.
    app.write_notes([dict(NOTE, id='a', title='a', x=40), dict(NOTE, id='b', title='b', x=1150)])
    app.start()
    a, b = WebNote(app, app.note('a').frame), WebNote(app, app.note('b').frame)
    a.press('More to insert')
    choose(app, 'File…')
    choosers = lambda: [w for w in app.windows() if role(w) == 'file chooser']
    wait_until(lambda: len(choosers()) == 1, what='the file dialog')
    # Not modal, so the other note still takes the click.
    b.press('More to insert')
    choose(app, 'Folder…')
    settle(0.8)
    assert [name(w) for w in choosers()] == ['Link to Files']


def test_T28_quitting_with_a_dialog_open_quits_and_saves(app, inp):
    note = start(app, 'kept')
    # Typed just before, not saved yet: quitting saves it.
    inp.type(' too')
    note.press('More to insert')
    choose(app, 'Image…')
    wait_until(lambda: any(role(w) == 'file chooser' for w in app.windows()), what='the dialog')
    app.quit()
    # It quit as asked, not killed when it did not.
    assert app.proc.returncode == 0, app.proc.returncode
    assert_saved(app, "paragraph('kept too')")
