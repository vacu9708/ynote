"""B. A note's window, C. hidden notes, D. arranging notes, Y. the tray, in Ynote 2.0:
see BEHAVIORS.md. These need the window manager the test container runs."""
import os
import subprocess

import pytest

from tests.e2e.driver import pixel, screenshot, settle, wait_until
from tests.e2e.web import (WebNote, autostart_on, choose, menu_items, saved_field, saved_note,
                           tray_click, tray_menu)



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
    import gi
    gi.require_version('WebKit2', '4.1')
    from gi.repository import WebKit2
    page_fades = (WebKit2.get_major_version(), WebKit2.get_minor_version()) >= (2, 52)
    compositor = subprocess.Popen(['xcompmgr', '-n'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        settle(0.5)
        app.write_notes([{'id': 'test', 'title': 'test', 'text': 'hello', 'x': 100, 'y': 80,
                          'w': 420, 'h': 420, 'opacity': 0.4, 'solid_in_use': False}])
        app.start()
        note = WebNote(app, app.note('test').frame)
        note.click_text(60, 8)
        inp.type(' world, drawn again')
        inp.move(900, 700)
        settle(0.8)
        x, y, w, h = note.box
        shot = screenshot('/tmp/e2e-see-through.png', (x - 20, y, w + 20, h))
        behind = pixel(shot, 5, h / 2)
        body = pixel(shot, 20 + w / 2, h / 2)
        bar = pixel(shot, 20 + w / 2, 14)
        # The yellow paper at 40% over what is behind; solid, it is
        # (255, 245, 162), and the title bar (243, 214, 75).
        paper, title = (255, 245, 162), (243, 214, 75)
        expected = [0.4 * p + 0.6 * b for p, b in zip(paper, behind)]
        assert all(abs(v - e) < 12 for v, e in zip(body, expected)), (body, expected)
        if page_fades:
            assert min(bar[:2]) > 200, bar
        else:
            faded = [0.4 * t + 0.6 * b for t, b in zip(title, behind)]
            assert all(abs(v - e) < 12 for v, e in zip(bar, faded)), (bar, faded)
    finally:
        compositor.terminate()
        compositor.wait()
