"""X. Alt+scroll on a GNOME desktop of its own, which stacks and focuses notes
otherwise than openbox, and gives a scroll after a note comes up under the
pointer no amount; a plain scroll there; and where it puts a note's dialog.
See BEHAVIORS.md."""
import os
import time

import pytest

from tests.e2e.driver import Atspi, steady, wait_until
from tests.e2e.gnome import ALT, Gnome, started
from tests.e2e.web import WebNote, menu_items, text_holding

pytestmark = [pytest.mark.gnome]

# A large note with two small ones on it, apart, and the pointer over the
# large one and one of the small: each step brings up a note, now under the
# pointer, now away from it.
NOTES = [
    {'id': 'a', 'title': 'a', 'text': 'a', 'x': 60, 'y': 40, 'w': 900, 'h': 760},
    {'id': 'b', 'title': 'b', 'text': 'b', 'x': 520, 'y': 380, 'w': 360, 'h': 320},
    {'id': 'c', 'title': 'c', 'text': 'c', 'x': 250, 'y': 300, 'w': 260, 'h': 260},
]
POINTER = (300, 350)


@pytest.fixture
def gnome(app):
    g = Gnome(os.path.join(app.home, 'mutter.log'))
    yield g
    app.quit()
    g.stop()


@pytest.fixture
def desk(app, gnome):
    started(app, gnome, NOTES)
    gnome.move(*POINTER)
    return gnome


def steps(g, notches):
    """Alt held, a notch at a time, down for 1 and up for -1 (one number
    for as many notches down): the active note and the top one after each."""
    if isinstance(notches, int):
        notches = [1] * notches
    seen = []
    g.key(ALT, True)
    for notch in notches:
        g.scroll(notch)
        seen.append((g.active(), g.stacking()[0]))
    g.key(ALT, False)
    return seen


def test_X9_every_alt_scroll_notch_steps_on_gnome(desk):
    first = desk.active()
    for round_ in range(2):
        seen = steps(desk, 3)
        active = [a for a, _top in seen]
        # Each notch a step: all three, back to the one it started from.
        assert len(set(active[:2] + [first])) == 3 and active[2] == first, (round_, first, seen)
        assert all(a == top for a, top in seen), seen


def test_X10_letting_go_of_alt_leaves_the_note_stepped_to_active_on_gnome(desk):
    first = desk.active()
    seen = steps(desk, 1)
    target = seen[0][0]
    assert target != first, seen
    time.sleep(0.8)
    assert desk.active() == target == desk.stacking()[0]


def test_X11_alt_scroll_up_steps_back_on_gnome(desk):
    first = desk.active()
    seen = steps(desk, [1, 1, -1, -1, -1, 1])
    active = [a for a, _top in seen]
    # Down twice to two other notes, up back to them and past the first to
    # the last, then down to the first again.
    assert active[2] == active[0] and active[3] == first, seen
    assert active[4] == active[1] and active[5] == first, seen
    assert all(a == top for a, top in seen), seen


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
