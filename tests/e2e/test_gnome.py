"""A GNOME desktop of its own, for what the default one cannot be: two
monitors, and where a note's dialog goes on them; and a plain scroll after
the pointer comes into a note. See BEHAVIORS.md."""
import os
import time

import pytest

from tests.e2e.driver import Atspi, steady, wait_until
from tests.e2e.gnome import ALT, Gnome, started
from tests.e2e.web import WebNote, menu_items, text_holding

pytestmark = [pytest.mark.gnome]


@pytest.fixture
def gnome(app):
    g = Gnome(os.path.join(app.home, 'mutter.log'))
    yield g
    app.quit()
    g.stop()


RIGHT, LEFT = 0xff53, 0xff51


@pytest.fixture
def gnome2(app):
    g = Gnome(os.path.join(app.home, 'mutter.log'), monitors=2)
    yield g
    app.quit()
    g.stop()


def alt_arrow(g, arrow):
    g.key(ALT, True)
    g.key(arrow, True)
    g.key(arrow, False)
    g.key(ALT, False)


def test_D4_alt_right_again_from_the_right_half_goes_to_the_next_monitor_on_gnome(app, gnome2):
    started(app, gnome2, [{'id': 'n', 'title': 'n', 'text': 'x', 'x': 100, 'y': 100, 'w': 420, 'h': 360}])
    alt_arrow(gnome2, RIGHT)
    wait_until(lambda: gnome2.frame('n')[0] == 800, what='the right half of the first monitor')
    assert gnome2.frame('n')[2] == 800
    alt_arrow(gnome2, RIGHT)
    wait_until(lambda: gnome2.frame('n')[0] == 1600, what='the left half of the second monitor')
    alt_arrow(gnome2, LEFT)
    wait_until(lambda: gnome2.frame('n')[0] == 800, what='back on the first monitor')


def test_D9_a_note_saved_on_the_second_monitor_opens_there(app, gnome2):
    started(app, gnome2, [{'id': 'n', 'title': 'n', 'text': 'x', 'x': 1700, 'y': 120, 'w': 420, 'h': 360}])
    assert gnome2.frame('n')[:2] == (1700, 120)


def press(accessible):
    """Do what a click on it does, its first action."""
    action = accessible.get_action_iface()
    action.do_action(0)


def dialog_box_for(app, x, item, title, placed):
    """Where a dialog opened from a note at x shows, on two monitors, once
    placed(it) holds."""
    g = Gnome(os.path.join(app.home, 'mutter.log'), monitors=2)
    try:
        started(app, g, [{'id': 'edge', 'title': 'edge', 'text': 'x',
                          'x': x, 'y': 100, 'w': 420, 'h': 360}])
        # Pressed through AT-SPI: X knows where GNOME's pointer is only over
        # an X window, so a move onto the second monitor cannot be checked.
        note = WebNote(app, app.note('edge').frame)
        press(note.button('Note menu' if item.startswith('Export') else 'More to insert'))
        press(wait_until(lambda: next((a for a in menu_items(app)
                                       if a.get_name().startswith(item)), None), what=item))
        g.wait_for_windows([title])
        # Ynote moves it once it shows.
        return wait_until(lambda: (lambda box: box if placed(box) else None)(g.frame(title)),
                          what=lambda: f'the dialog placed: {g.frame(title)}')
    finally:
        app.quit()
        g.stop()


def on_one_monitor(box):
    x, y, w, h = box
    return (x + w <= 1600 or x >= 1600) and 0 <= x and x + w <= 3200 and 0 <= y and y + h <= 1000


def test_X12_a_file_dialog_opens_on_the_notes_monitor_on_gnome(app):
    """A note at the left edge of the second of two monitors: GNOME centers
    its dialog on it, which put most of the dialog on the first monitor."""
    dialog_box_for(app, 1600, 'Export all', 'Export All Notes as Markdown',
                   lambda box: on_one_monitor(box) and box[0] >= 1600)


def test_X12b_a_file_dialog_of_a_note_at_the_first_monitors_right_edge_stays_on_it(app):
    dialog_box_for(app, 1600 - 420, 'File', 'Link to Files',
                   lambda box: on_one_monitor(box) and box[0] + box[2] <= 1600)


def test_X12c_a_file_dialog_of_a_note_across_two_monitors_is_on_one(app):
    dialog_box_for(app, 1600 - 210, 'Image', 'Insert Image', on_one_monitor)


def test_T24b_the_first_notch_after_the_pointer_comes_in_scrolls_up_too(app, gnome):
    started(app, gnome, [{'id': 'test', 'title': 'test', 'x': 100, 'y': 80, 'w': 420, 'h': 700,
                          'text': '\n'.join(f'line {i}' for i in range(200))},
                         {'id': 'other', 'title': 'other', 'text': 'o',
                          'x': 700, 'y': 80, 'w': 420, 'h': 700}])
    note = WebNote(app, app.note('test').frame)

    def top_of(needle):
        acc, at = text_holding(note, needle)
        return Atspi.Text.get_character_extents(acc, at, Atspi.CoordType.SCREEN).y
    gnome.move(300, 400)
    start = top_of('line 30')
    for _ in range(4):
        gnome.scroll(1)
    wait_until(lambda: top_of('line 30') != start, what='the note scrolled down')
    before = steady(lambda: top_of('line 30'), what='the scroll down to end')
    # Out of the note, over another, and into it again: the first notch
    # there, up.
    gnome.move(900, 400)
    gnome.move(300, 400)
    gnome.scroll(-1)
    wait_until(lambda: top_of('line 30') != before, what='the note scrolled up')
    moved = steady(lambda: top_of('line 30'), what='the scroll up to end') - before
    assert 65 <= moved <= 90, (before, moved)


FOREIGN = '''
import gi, sys
gi.require_version('Gtk', '3.0')
from gi.repository import Gtk
w = Gtk.Window(title='terminal stand-in')
w.set_default_size(700, 500)
w.move(40, 40)
w.connect('destroy', Gtk.main_quit)
w.show_all()
Gtk.main()
'''


def test_AG27_a_note_ynote_makes_with_none_open_shows_in_front_of_the_window_in_use(app, gnome):
    import subprocess
    from tests.e2e.test_agent import ynote
    started(app, gnome, [{'id': 'a', 'title': 'a', 'text': 'x', 'x': 900, 'y': 100, 'w': 420, 'h': 360}])
    ynote(app, 'hide', 'a')
    other = subprocess.Popen(['python3', '-c', FOREIGN], env=dict(os.environ, **gnome.env))
    try:
        gnome.wait_for_windows(['terminal stand-in'])
        wait_until(lambda: gnome.active() == 'terminal stand-in', what='the other app in use')
        ynote(app, 'new', 'Made', stdin='by a command\n')
        gnome.wait_for_windows(['Made'])
        wait_until(lambda: gnome.stacking()[0] == "Made", what=lambda: f"in front: {gnome.stacking()}")
        # Not only while it is lifted: it stays in front once let down.
        time.sleep(1)
        assert gnome.stacking()[0] == 'Made', gnome.stacking()
        # The keys stay where the user types them.
        assert gnome.active() == 'terminal stand-in'
    finally:
        other.terminate()


def test_AG34_screens_lists_the_monitors_and_a_note_is_put_on_one_by_its_number(app, gnome2):
    from tests.e2e.test_agent import ynote
    started(app, gnome2, [{'id': 'n', 'title': 'n', 'text': 'x', 'x': 100, 'y': 100, 'w': 420, 'h': 360}])
    lines = [line.split('\t') for line in ynote(app, 'screens').stdout.splitlines()]
    assert [(n, box) for n, box, *_ in lines] == [('1', '0 0 1600 1000'), ('2', '1600 0 1600 1000')]
    assert ynote(app, 'info', 'n').stdout.count('screen\t1') == 1
    ynote(app, 'set', 'n', '--screen', '2', '--snap', 'left')
    wait_until(lambda: gnome2.frame('n')[0] == 1600, what='the left column of the second screen')
    assert gnome2.frame('n')[2] == 800
    assert 'screen\t2' in ynote(app, 'info', 'n').stdout
    # Snapping again stays on its screen, as Alt and the arrow do not.
    ynote(app, 'set', 'n', '--snap', 'right')
    ynote(app, 'set', 'n', '--snap', 'right')
    wait_until(lambda: gnome2.frame('n')[0] == 2400, what='the right column of the second screen')
    ynote(app, 'new', 'Made', '--screen', '1', '--size', '500', '400', '--at', '30', '40', stdin='x\n')
    gnome2.wait_for_windows(['Made'])
    wait_until(lambda: gnome2.frame('Made')[:2] == (30, 40), what='at 30, 40 from the first screen')
    assert 'No screen 3' in ynote(app, 'set', 'n', '--screen', '3', ok=False).stderr
