"""B. A note's window, C. hidden notes, D. arranging notes, Y. the tray:
see BEHAVIORS.md. These need the window manager the test container runs."""
import os

import pytest

from tests.e2e.driver import (Atspi, center, compositor, extents, find_all, name, pixel, role,
                              screenshot, settle, showing, wait_until)
from tests.e2e.web import (WebNote, autostart_on, choose, menu, menu_items, menu_open, saved_field,
                           saved_note, tray_click, tray_menu)



SCREEN_W, SCREEN_H = 1600, 1000


def note(title, text='', **fields):
    return dict({'id': title, 'title': title, 'text': text or title, 'x': 100, 'y': 80,
                 'w': 500, 'h': 400}, **fields)


def started(app, *notes):
    app.write_notes(list(notes))
    app.start()
    return [WebNote(app, app.note(n['title']).frame) for n in notes]


def titles(app):
    return sorted(n.title for n in app.notes())


def into(n):
    """Click into the note's text, so its keys go to it."""
    n.click_text(5, 8)


def test_B1_a_new_note_opens_square_beside_the_current_one(app):
    (t,) = started(app, note('t'))
    into(t)
    app.inp.key('ctrl+n')
    wait_until(lambda: len(app.notes()) == 2, what='a new note')
    new = [n for n in app.notes() if n.title != 't'][0]
    x, y, w, h = new.box()
    tx, ty, tw, th = t.box
    assert w == h
    assert x >= tx + tw and x + w <= SCREEN_W




def test_B1b_a_new_note_shows_once_its_page_is_drawn(app):
    # Shown before, it was black for a moment on a desktop, which a
    # container does not show: it is kept clear until its page is drawn,
    # which is soon, not left clear.
    with compositor():
        (t,) = started(app, note('t'))
        into(t)
        app.inp.key('ctrl+n')
        new = wait_until(lambda: next((n for n in app.notes() if n.title != 't'), None), what='a new note')
        x, y, w, h = new.box()
        paper = (255, 245, 162)

        def drawn():
            shot = screenshot('/tmp/e2e-new-note.png', (x, y, w, h))
            return all(abs(a - b) < 12 for a, b in zip(pixel(shot, w / 2, h / 2), paper))
        wait_until(drawn, timeout=2, what='the new note drawn')


def test_B1c_new_note_twice_quickly_shows_both_drawn(app):
    with compositor():
        (t,) = started(app, note('t', x=40, w=300, h=300))
        into(t)
        app.inp.key('ctrl+n')
        app.inp.key('ctrl+n')
        wait_until(lambda: len(app.notes()) == 3, what='two new notes')
        boxes = [n.box() for n in app.notes() if n.title != 't']
        paper = (255, 245, 162)

        def drawn():
            for x, y, w, h in boxes:
                shot = screenshot('/tmp/e2e-new-note.png', (x, y, w, h))
                if not all(abs(a - b) < 12 for a, b in zip(pixel(shot, w / 2, h / 2), paper)):
                    return False
            return True
        wait_until(drawn, timeout=2, what='both new notes drawn')


def test_B1d_a_note_over_one_of_its_color_shows_its_outline_all_round(app):
    with compositor():
        started(app, note('big', x=100, y=80, w=600, h=450),
                note('small', x=300, y=200, w=260, h=200))
        x, y, w, h = app.note('small').box()
        edges = None

        def outlined():
            nonlocal edges
            shot = screenshot('/tmp/e2e-outline.png', (x, y, w, h))
            paper = pixel(shot, w / 2, h / 2)
            # Its left and right edges beside its text, and its bottom edge.
            edges = [(pixel(shot, px, py), paper) for px, py in ((0, h / 2), (w - 1, h / 2), (w / 2, h - 1))]
            return all(sum(paper) - sum(edge) > 30 for edge, paper in edges)
        wait_until(outlined, what=lambda: f'the outline drawn all round: {edges}')

def test_B2_hiding_a_note_puts_it_first_in_hidden_notes(app):
    a, b = started(app, note('a'), note('b', x=700))
    b.press('Hide note')
    a.press('Hide note')
    wait_until(lambda: not app.notes(), what='both hidden')
    app.quit()
    saved = {n['title']: n for n in app.saved()}
    assert saved['a']['hidden'] and saved['b']['hidden']
    assert saved['a']['sort_order'] < saved['b']['sort_order']


def test_B3_closing_the_window_hides_the_note_and_ynote_runs_on(app):
    a, b = started(app, note('a'), note('b', x=700))
    into(a)
    app.inp.key('alt+F4')
    wait_until(lambda: titles(app) == ['b'], what='a to be hidden')
    assert app.proc.poll() is None
    saved_field(app, 'hidden', True, note_id='a')


def test_B10_a_double_click_on_the_title_bar_maximizes_and_restores(app):
    (t,) = started(app, note('t'))
    x, y, w, h = t.box
    app.inp.click(x + 150, y + 16, count=2)
    wait_until(lambda: t.box[2] >= SCREEN_W - 20, what='maximizing')
    nx, ny, nw, nh = t.box
    # A while apart and elsewhere, or the clicks, at the same place in the
    # window, would count as a triple click.
    settle(0.6)
    app.inp.click(nx + 400, ny + 16, count=2)
    wait_until(lambda: t.box[2] == w, what='restoring')
    app.quit()
    saved = saved_note(app, 't')
    assert (saved['w'], saved['h']) == (w, h)


def test_B11_D6_collapse_and_snap_do_nothing_while_maximized(app):
    (t,) = started(app, note('t'))
    x, y, w, h = t.box
    app.inp.click(x + 150, y + 16, count=2)
    wait_until(lambda: t.box[2] >= SCREEN_W - 20, what='maximizing')
    big = t.box
    into(t)
    app.inp.key('alt+left')
    settle(0.3)
    assert t.box == big
    t.press('Collapse')
    settle(0.3)
    assert t.box == big


def test_B12_dragging_an_edge_resizes_the_note(app):
    (t,) = started(app, note('t', x=200, y=150, w=500, h=400))
    x, y, w, h = t.box
    app.inp.drag((x + w - 2, y + h // 2), (x + w + 120, y + h // 2))
    wait_until(lambda: t.box[2] >= w + 100, what='a wider note')
    assert t.box[0] == x
    x, y, w, h = t.box
    app.inp.drag((x + w // 2, y + h - 2), (x + w // 2, y + h + 80))
    wait_until(lambda: t.box[3] >= h + 60, what='a taller note')


def test_B13_always_on_top_is_saved(app):
    (t,) = started(app, note('t'))
    t.press('Always on top')
    app.quit()
    assert saved_note(app, 't')['on_top'] is True


def test_B15_start_at_login_turned_off_stays_off(app):
    (t,) = started(app, note('t'))
    entry = os.path.join(app.home, '.config', 'autostart', 'ynote.desktop')
    wait_until(lambda: autostart_on(entry), what='the autostart entry')
    t.press('Note menu')
    choose(app, 'Start at login')
    wait_until(lambda: not autostart_on(entry), what='autostart off')
    app.quit()
    app.start()
    settle(0.5)
    assert not autostart_on(entry)


def test_C7_the_note_menu_tells_how_many_notes_are_hidden(app):
    a, b, c = started(app, note('a', x=40, w=400), note('b', x=500, w=400), note('c', x=960, w=400))
    b.press('Hide note')
    c.press('Hide note')
    a.press('Note menu')
    row = next(i for i in menu_items(app) if i.get_name().startswith('Hidden notes'))
    assert '2' in row.get_name(), row.get_name()


def tray_hidden(app):
    """The tray menu's Hidden Notes, and its submenu."""
    return wait_until(lambda: next(((label, sub) for _i, label, sub in tray_menu(app)
                                    if label.startswith('Hidden Notes')), None),
                      what="the tray's Hidden Notes")


def test_C8_the_tray_lists_the_hidden_notes_in_a_submenu_and_shows_one(app):
    a, b, c = started(app, note('a', x=40, w=400), note('b', x=500, w=400), note('c', x=960, w=400))
    b.press('Hide note')
    c.press('Hide note')
    wait_until(lambda: tray_hidden(app)[0] == 'Hidden Notes (2)', what='two hidden')
    sub = tray_hidden(app)[1]
    # Latest hidden first, then Show All.
    assert [label for _i, label, _s in sub] == ['c', 'b', '---', 'Show All'], sub
    tray_click(app, sub[1][0])
    app.note('b')
    assert titles(app) == ['a', 'b']
    wait_until(lambda: tray_hidden(app)[0] == 'Hidden Notes (1)', what='one hidden')


def test_C9_show_all_in_the_tray_shows_every_hidden_note(app):
    a, b, c = started(app, note('a', x=40, w=400), note('b', x=500, w=400), note('c', x=960, w=400))
    b.press('Hide note')
    c.press('Hide note')
    wait_until(lambda: tray_hidden(app)[0] == 'Hidden Notes (2)', what='two hidden')
    tray_click(app, tray_hidden(app)[1][-1][0])
    wait_until(lambda: titles(app) == ['a', 'b', 'c'], what='every note shown')



def first_of(app, *notes):
    """The notes written and Ynote started; the first note, shown."""
    app.write_notes(list(notes))
    app.start()
    return WebNote(app, app.note(notes[0]['title']).frame)


def hidden_list(app, n):
    """The note's Hidden notes, open."""
    n.press('Note menu')
    choose(app, 'Hidden notes')


def cards(app):
    """The notes the open list shows, by title, in order."""
    return [i.get_name().split()[0] for i in menu_items(app)
            if any(role(a) == 'push button' or role(a) == 'button' for a in find_all(i, lambda a: True))]


def card_button(app, title, label):
    """Point at a note's card and press its button, as Archive, which takes
    the card out of the list."""
    item = wait_until(lambda: next((i for i in menu_items(app) if i.get_name().split()[0] == title), None),
                      what=f'the card of {title!r}')
    app.inp.move(*center(item))
    button = wait_until(lambda: next((a for a in find_all(item, lambda a: role(a) in ('push button', 'button'))
                                      if name(a) == label and showing(a)), None), what=f'{label} on the card')
    app.inp.click(*center(button))
    wait_until(lambda: title not in cards(app), what=f'the card of {title!r} gone')


def test_C10_a_cards_archive_moves_its_note_to_the_archive_and_the_list_stays_open(app):
    a, b, c = started(app, note('a', x=40, w=400), note('b', x=500, w=400), note('c', x=960, w=400))
    b.press('Hide note')
    c.press('Hide note')
    hidden_list(app, a)
    assert cards(app) == ['c', 'b']
    card_button(app, 'b', 'Archive')
    wait_until(lambda: cards(app) == ['c'], what='b gone from the hidden notes')
    assert menu_open(app)
    foot = next(i for i in menu_items(app) if i.get_name().startswith('Archive'))
    assert '1' in foot.get_name(), foot.get_name()
    wait_until(lambda: saved_note(app, 'b').get('archived') is True, what='b saved archived')
    assert saved_note(app, 'b')['hidden'] is True


def test_C11_archive_lists_the_archived_notes_latest_first_and_hidden_notes_goes_back(app):
    a = first_of(app, note('a'),
                   note('b', hidden=True, archived=True, sort_order=1.0, x=600),
                   note('c', hidden=True, archived=True, sort_order=0.0, x=900),
                   note('h', hidden=True, sort_order=0.0, x=1200))
    hidden_list(app, a)
    assert cards(app) == ['h']
    choose(app, 'Archive')
    wait_until(lambda: cards(app) == ['c', 'b'], what='the archive')
    choose(app, 'Hidden notes')
    wait_until(lambda: cards(app) == ['h'], what='the hidden notes again')
    assert menu_open(app)


def test_C12_an_archived_note_shown_goes_back_to_the_archive_when_hidden(app):
    a = first_of(app, note('a', x=40, w=400),
                   note('b', hidden=True, archived=True, sort_order=0.0, x=600),
                   note('c', hidden=True, archived=True, sort_order=1.0, x=1000))
    hidden_list(app, a)
    choose(app, 'Archive')
    wait_until(lambda: cards(app) == ['b', 'c'], what='the archive')
    choose(app, 'c')
    c = WebNote(app, app.note('c').frame)
    assert titles(app) == ['a', 'c']
    assert saved_note(app, 'c')['archived'] is True
    c.press('Hide note')
    wait_until(lambda: titles(app) == ['a'], what='c hidden')
    hidden_list(app, a)
    assert cards(app) == []
    choose(app, 'Archive')
    wait_until(lambda: cards(app) == ['c', 'b'], what='c first in the archive')


def test_C13_unarchive_puts_the_note_first_in_the_hidden_notes(app):
    a = first_of(app, note('a'),
                   note('b', hidden=True, archived=True, x=600),
                   note('h', hidden=True, x=1000))
    hidden_list(app, a)
    choose(app, 'Archive')
    wait_until(lambda: cards(app) == ['b'], what='the archive')
    card_button(app, 'b', 'Unarchive')
    wait_until(lambda: cards(app) == [], what='b gone from the archive')
    wait_until(lambda: saved_note(app, 'b').get('archived') is False, what='b saved unarchived')
    choose(app, 'Hidden notes')
    wait_until(lambda: cards(app) == ['b', 'h'], what='b first in the hidden notes')


def test_C14_archived_notes_are_not_counted_or_listed_in_the_tray_as_hidden(app):
    a = first_of(app, note('a'),
                   note('h', hidden=True, x=600),
                   note('z', hidden=True, archived=True, x=1000))
    a.press('Note menu')
    row = next(i for i in menu_items(app) if i.get_name().startswith('Hidden notes'))
    assert '1' in row.get_name() and '2' not in row.get_name(), row.get_name()
    app.inp.key('esc')
    assert tray_hidden(app)[0] == 'Hidden Notes (1)'
    assert [label for _i, label, _s in tray_hidden(app)[1]] == ['h', '---', 'Show All']


def test_C15_show_all_leaves_the_archive_alone(app):
    a = first_of(app, note('a', x=40, w=400),
                   note('h', hidden=True, x=500, w=400),
                   note('z', hidden=True, archived=True, x=960, w=400))
    hidden_list(app, a)
    choose(app, 'Show all')
    wait_until(lambda: titles(app) == ['a', 'h'], what='the hidden note shown')
    settle(0.5)
    assert titles(app) == ['a', 'h']


def test_C16_with_only_archived_notes_and_none_shown_ynote_makes_a_new_note(app):
    app.write_notes([note('z', hidden=True, archived=True)])
    app.start()
    wait_until(lambda: len(app.notes()) == 1, what='a note')
    assert titles(app) == ['Untitled']
    assert saved_note(app, 'z')['hidden'] is True


def test_C17_find_in_all_notes_finds_archived_notes_tagged_so(app):
    a = first_of(app, note('a', 'here'),
                   note('z', 'the old needle', hidden=True, archived=True, x=900))
    a.click_text(10, 8)
    app.inp.key('ctrl+f')
    app.inp.key('alt+a')
    app.inp.type('needle')

    def shown():
        texts = [name(x) for x in find_all(a.frame, lambda x: True, limit=200) if showing(x)]
        texts += [Atspi.Text.get_text(x, 0, -1) for x in find_all(
            a.frame, lambda x: x.get_text_iface() is not None, limit=200)]
        return ' | '.join(t for t in texts if t)
    wait_until(lambda: 'needle' in shown() and 'archived' in shown(),
               what=lambda: f'the archived note found: {shown()[:600]}')



def test_C18_hidden_notes_opens_at_the_pointer_that_chose_it(app):
    a = first_of(app, note('a', x=100, y=80, w=800, h=500), note('h', hidden=True))
    x, y, _w, _h = a.box
    # A right click on the title bar, far left of the Note menu button.
    app.inp.click(x + 120, y + 15, button=3)
    item = wait_until(lambda: next((i for i in menu_items(app) if i.get_name().startswith('Hidden notes')), None),
                      what='Hidden notes in the menu')
    px, py = center(item)
    app.inp.click(px, py)
    wait_until(lambda: cards(app) == ['h'], what='the hidden notes')
    # Centered below it.
    mx, my, mw, _mh = extents(menu(app))
    assert abs(mx + mw / 2 - px) < 10 and abs(my - py) < 30, ((mx, my, mw), (px, py))


def tray_labels(app):
    return [label for _i, label, _s in tray_menu(app)]


def test_Y1_the_tray_menu_has_the_actions_then_the_notes_in_submenus_then_quit_apart(app):
    a, b, c = started(app, note('a', x=40, w=400), note('b', x=500, w=400), note('c', x=960, w=400))
    c.press('Hide note')
    expected = ['New Note', 'Bring All to Front', 'Open Notes (2)', 'Hidden Notes (1)', '---', 'Quit']
    wait_until(lambda: tray_labels(app) == expected, what=f'the tray menu {expected}')
    # With none hidden, no Hidden Notes; with none open, no Open Notes, nor
    # Bring All to Front.
    shown_c = next(i for _i, label, sub in tray_menu(app) if label.startswith('Hidden')
                   for i, item, _s in sub if item == 'c')
    tray_click(app, shown_c)
    expected = ['New Note', 'Bring All to Front', 'Open Notes (3)', '---', 'Quit']
    wait_until(lambda: tray_labels(app) == expected, what=f'the tray menu {expected}')
    for n in (a, b, c):
        n.press('Hide note')
    expected = ['New Note', 'Hidden Notes (3)', '---', 'Quit']
    wait_until(lambda: tray_labels(app) == expected, what=f'the tray menu {expected}')


def test_Y2_open_notes_in_the_tray_lists_them_by_name_and_brings_one_forward(app):
    b, a = started(app, note('b', x=40, w=400), note('a', x=500, w=400))
    into(b)
    wait_until(app.note('b').active, what='b active')
    sub = wait_until(lambda: next((s for _i, label, s in tray_menu(app)
                                   if label.startswith('Open Notes')), None), what='Open Notes')
    assert [label for _i, label, _s in sub] == ['a', 'b'], sub
    # A person takes a moment to choose. The menu is brought up to date
    # 300 ms after a note is left, as a was, and what it lists stays.
    settle(0.5)
    tray_click(app, sub[0][0])
    wait_until(app.note('a').active, what='a brought forward')


def test_D1_alt_left_and_right_snap_to_half_the_screen(app):
    (t,) = started(app, note('t', x=400, y=200))
    into(t)
    app.inp.key('alt+left')
    wait_until(lambda: t.box[0] == 0 and t.box[2] == SCREEN_W // 2, what='the left half')
    app.inp.key('alt+right')
    wait_until(lambda: t.box[0] == SCREEN_W // 2, what='the right half')


def test_D2_alt_up_and_down_alone_move_the_note_up_and_down(app):
    (t,) = started(app, note('t', x=400, y=300, h=300))
    into(t)
    x, y, w, h = t.box
    app.inp.key('alt+up')
    wait_until(lambda: t.box[1] < y, what='moving up')
    assert (t.box[0], t.box[2]) == (x, w)
    app.inp.key('alt+down')
    wait_until(lambda: t.box[1] == y, what='moving back down')


def test_D3_two_arrows_send_a_note_to_a_corner(app):
    (t,) = started(app, note('t', x=400, y=300, h=300))
    into(t)
    app.inp.chord(['alt'], ['right', 'down'])
    wait_until(lambda: t.box[0] + t.box[2] >= SCREEN_W - 2
               and t.box[1] + t.box[3] >= SCREEN_H - 2, what='the bottom right corner')


def test_D5_a_collapsed_note_snaps_to_its_new_width(app):
    (t,) = started(app, note('t', x=400, y=200, w=500))
    t.press('Collapse')
    wait_until(lambda: t.box[3] < 60, what='collapsing')
    x, y, w, h = t.box
    app.inp.click(x + 150, y + h // 2)
    app.inp.key('alt+left')
    wait_until(lambda: t.box[0] == 0 and t.box[2] == SCREEN_W // 2, what='the left half')
    assert t.box[3] < 60


def test_B8b_a_note_without_a_title_shows_untitled(app):
    (t,) = started(app, note('t'))
    into(t)
    app.inp.key('F2')
    app.inp.key('ctrl+a')
    app.inp.key('backspace')
    app.inp.key('enter')
    saved_field(app, 'title', '', note_id='t')
    from tests.e2e.driver import find_all, name, showing
    wait_until(lambda: find_all(t.frame, lambda a: name(a) == 'Untitled' and showing(a)),
               what='the title shown as Untitled')


def test_B6b_a_see_through_note_stays_see_through_as_it_is_drawn_again(app, inp):
    # A compositor, which seeing through needs; behind the note, the empty
    # screen. WebKit 2.50 (Ubuntu 22.04), drawing in software, painted over
    # what it had painted, so a faded page turned solid once anything in it
    # was drawn again: there the whole window fades, its title bar too.
    with compositor():
        app.write_notes([{'id': 'test', 'title': 'test', 'text': 'hello', 'x': 100, 'y': 80,
                          'w': 420, 'h': 420, 'opacity': 0.4, 'solid_in_use': False}])
        app.start()
        # The snap brings its own WebKit, newer than Ubuntu 22.04's.
        page_fades = app.webkit_version() >= (2, 52)
        note = WebNote(app, app.note('test').frame)
        note.click_text(60, 8)
        inp.type(' world, drawn again')
        inp.move(900, 700)
        x, y, w, h = note.box
        seen = None

        def see_through():
            nonlocal seen
            shot = screenshot('/tmp/e2e-see-through.png', (x - 20, y, w + 20, h))
            behind = pixel(shot, 5, h / 2)
            body = pixel(shot, 20 + w / 2, h / 2)
            bar = pixel(shot, 20 + w / 2, 14)
            # The yellow paper at 40% over what is behind; solid, it is
            # (255, 245, 162), and the title bar (243, 214, 75).
            paper, title = (255, 245, 162), (243, 214, 75)
            expected = [0.4 * p + 0.6 * b for p, b in zip(paper, behind)]
            faded = [0.4 * t + 0.6 * b for t, b in zip(title, behind)]
            seen = (body, expected, bar)
            return (all(abs(v - e) < 12 for v, e in zip(body, expected))
                    and (min(bar[:2]) > 200 if page_fades
                         else all(abs(v - e) < 12 for v, e in zip(bar, faded))))
        wait_until(see_through, what=lambda: f'the note seen through: {seen}')



def solid_under_a_compositor(app, inp, **fields):
    """The note's body shows the paper's color, solid, with the pointer over
    the note and the note in use, under a compositor, behind it the empty
    screen."""
    with compositor():
        app.write_notes([dict({'id': 'test', 'title': 'test', 'text': 'hello', 'x': 100, 'y': 80,
                               'w': 420, 'h': 420}, **fields)])
        app.start()
        note = WebNote(app, app.note('test').frame)
        note.click_text(60, 8)
        x, y, w, h = note.box
        paper = (255, 245, 162)
        body = None

        def solid():
            nonlocal body
            body = pixel(screenshot('/tmp/e2e-in-use.png', (x, y, w, h)), w / 2, h / 2)
            return all(abs(v - p) < 12 for v, p in zip(body, paper))
        wait_until(solid, what=lambda: f'the body solid: {body}, the paper {paper}')


def test_B6c_a_note_in_use_shows_whole_with_solid_while_in_use_on(app, inp):
    solid_under_a_compositor(app, inp, opacity=0.4)


def test_B6d_a_note_at_0_percent_shows_whole_while_in_use(app, inp):
    solid_under_a_compositor(app, inp, opacity=0.0, solid_in_use=False)


def test_B6e_opacity_from_the_note_menu_is_saved(app, inp):
    from tests.e2e.web import start
    note = start(app, 'hello')
    note.press('Note menu')
    slider = wait_until(lambda: next((a for a in find_all(menu(app), lambda a: role(a) == 'slider')
                                      if showing(a)), None), what='the opacity slider')
    x, y, w, h = extents(slider)
    inp.click(x + 1, y + h / 2)                # the slider's left end
    wait_until(lambda: app.saved_note('test').get('opacity', 1) <= 0.1, what='the opacity saved low')


def hidden_titled(app, *titles):
    """A note shown, and notes of these titles hidden in turn, the last
    hidden first in the list; Hidden notes open, its field taking keys."""
    shown = [note('shown', x=40, w=300)]
    others = [note(t, x=380 + 340 * i, w=300) for i, t in enumerate(titles)]
    notes = started(app, *shown, *others)
    for n in notes[1:]:
        n.press('Hide note')
    wait_until(lambda: len(app.notes()) == 1, what='the notes hidden')
    hidden_list(app, notes[0])
    wait_until(lambda: len(cards(app)) == len(titles), what='every hidden note listed')
    # The field has the keys, the window active: keys, and the key that
    # turns Korean on, sent before were lost.
    def field_has_keys():
        window = menu(app)
        return window.get_state_set().contains(Atspi.StateType.ACTIVE) and find_all(
            window, lambda a: name(a) == 'Find by title' and a.get_state_set().contains(Atspi.StateType.FOCUSED))
    wait_until(field_has_keys, what='the field taking keys')
    return notes[0]


def test_C20_typing_in_hidden_notes_keeps_the_notes_whose_title_holds_it(app, inp):
    hidden_titled(app, 'board-build', 'yocto', 'Board-flash')
    inp.type('board')
    wait_until(lambda: cards(app) == ['Board-flash', 'board-build'], what='the board notes alone')
    inp.key('down')                       # the second
    inp.key('enter')
    app.note('board-build')
    assert not menu_open(app)


def test_C21_enter_shows_the_first_note_found(app, inp):
    hidden_titled(app, 'board-build', 'yocto')
    inp.type('yoc')
    wait_until(lambda: cards(app) == ['yocto'], what='yocto alone')
    inp.key('enter')
    app.note('yocto')


def test_C22_nothing_found_says_so(app, inp):
    hidden_titled(app, 'board-build', 'yocto')
    inp.type('qqq')
    wait_until(lambda: cards(app) == [] and 'No notes found' in [i.get_name() for i in menu_items(app)],
               what='no card, and it says so')


def test_C23_the_archive_is_found_in_by_title_too(app, inp):
    shown = hidden_titled(app, 'board-build', 'yocto')
    card_button(app, 'board-build', 'Archive')
    card_button(app, 'yocto', 'Archive')
    wait_until(lambda: cards(app) == [], what='both archived')
    choose(app, 'Archive')
    wait_until(lambda: len(cards(app)) == 2, what='the archive listed')
    inp.type('yoc')                       # the field has the keys again
    wait_until(lambda: cards(app) == ['yocto'], what='yocto alone')


def test_C24_what_is_typed_stays_as_a_found_note_is_archived(app, inp):
    hidden_titled(app, 'board-build', 'yocto', 'board-flash')
    inp.type('board')
    wait_until(lambda: cards(app) == ['board-flash', 'board-build'], what='the board notes alone')
    card_button(app, 'board-flash', 'Archive')
    wait_until(lambda: cards(app) == ['board-build'], what='the other board note alone')


def test_C25_ctrl_o_opens_hidden_notes_below_the_title_bar_its_field_taking_keys(app, inp):
    a, b, c = started(app, note('shown', x=100, y=80, w=600, h=400),
                      note('board-build', x=760, w=300), note('yocto', x=1100, w=300))
    b.press('Hide note')
    c.press('Hide note')
    wait_until(lambda: len(app.notes()) == 1, what='the notes hidden')
    x, y, w, _h = a.box
    # The pointer in the text, where a list chosen with it would open.
    inp.click(x + 100, y + 200)
    inp.key('ctrl+o')
    wait_until(lambda: cards(app) == ['yocto', 'board-build'], what='the hidden notes')
    mx, my, mw, _mh = extents(menu(app))
    assert x <= mx and mx + mw <= x + w + 300 and abs(my - (y + 34)) < 30, ((mx, my, mw), a.box)
    inp.type('yoc')
    wait_until(lambda: cards(app) == ['yocto'], what='yocto alone')
    inp.key('enter')
    app.note('yocto')


def test_C19_a_long_title_wraps_in_its_card_and_ends_in_an_ellipsis(app, inp):
    long = 'A very long note title about the staging rollout of orders-api and report-worker, ' * 2
    n = first_of(app, note('shown'), dict(note('b'), title=long.strip(), hidden=True))
    hidden_list(app, n)
    box = extents(menu(app))
    card = wait_until(lambda: next((i for i in menu_items(app) if i.get_name().startswith('A very')), None),
                      what='the long card')
    x, y, w, h = extents(card)
    assert x + w <= box[0] + box[2], ((x, w), box)
    # Two lines, not one cut off nor the whole title.
    assert 30 < h < 60, h
