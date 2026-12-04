"""TB. Hiding the bottom bar of tools, in a note or in every note. See
BEHAVIORS.md."""
import json
import os

from tests.e2e.driver import Atspi, center, find_all, name, role, settle, showing, wait_until
from tests.e2e.web import WebNote, menu, menu_open, pick_table, saved_note


def note(title, **fields):
    return dict({'id': title, 'title': title, 'text': title + ' text', 'x': 60, 'y': 80,
                 'w': 420, 'h': 360}, **fields)


def started(app, *notes):
    app.write_notes(list(notes))
    app.start()
    return [WebNote(app, app.note(n['title']).frame) for n in notes if not n.get('hidden')]


def bar_shown(n):
    """Whether the note shows its bottom bar: its ＋ is seen."""
    return any(name(b) == 'More to insert' and showing(b)
               for b in find_all(n.frame, lambda a: role(a) in ('button', 'push button', 'toggle button')))


def toggles(app):
    """The note menu's toggles, by label, as (node, checked)."""
    found = {}
    for a in find_all(menu(app), lambda a: role(a) in ('check menu item', 'check box', 'menu item')):
        if showing(a) and a.get_state_set().contains(Atspi.StateType.CHECKABLE):
            found[name(a)] = (a, a.get_state_set().contains(Atspi.StateType.CHECKED))
    return found


def flip(app, n, label):
    """Open the note's menu and click a toggle in it; the menu stays open."""
    if not menu_open(app):
        n.press('Note menu')
    node, _checked = wait_until(lambda: toggles(app).get(label), what=f'toggle {label!r}')
    app.inp.click(*center(node))
    settle(0.3)


def settings(app):
    path = os.path.join(app.conf, 'settings.json')
    if not os.path.exists(path):
        return {}
    with open(path) as f:
        return json.load(f)


def test_TB1_toolbar_in_the_note_menu_hides_every_notes_bottom_bar_and_a_new_notes(app):
    a, b = started(app, note('a'), note('b', x=520), note('h', hidden=True))
    assert bar_shown(a) and bar_shown(b)
    flip(app, a, 'Toolbar')
    wait_until(lambda: not bar_shown(a) and not bar_shown(b), what='both bars hidden')
    wait_until(lambda: settings(app).get('toolbar') is False, what='saved')
    app.inp.key('esc')
    a.click_text(5, 8)
    app.inp.key('ctrl+n')
    wait_until(lambda: len(app.notes()) == 3, what='a new note')
    new = next(n for n in app.notes() if n.title not in ('a', 'b'))
    settle(0.5)
    assert not bar_shown(WebNote(app, new.frame))
    # A hidden note shown has none either.
    a.press('Note menu')
    from tests.e2e.web import choose
    choose(app, 'Hidden notes')
    choose(app, 'h')
    h = WebNote(app, app.note('h').frame)
    settle(0.3)
    assert not bar_shown(h)


def write_settings(app, **values):
    os.makedirs(app.conf, exist_ok=True)
    with open(os.path.join(app.conf, 'settings.json'), 'w') as f:
        json.dump(values, f)


def test_TB2_notes_open_without_the_toolbar_once_it_is_off_and_get_it_back(app):
    write_settings(app, toolbar=False)
    a, b = started(app, note('a'), note('b', x=520))
    assert not bar_shown(a) and not bar_shown(b)
    flip(app, a, 'Toolbar')
    wait_until(lambda: bar_shown(a) and bar_shown(b), what='both bars back')
    assert settings(app).get('toolbar') is True
    # Every tool that fits shows again, as before it was hidden.
    names = [name(x) for x in find_all(a.frame, lambda x: role(x) in ('button', 'push button', 'toggle button'))
             if showing(x)]
    assert 'Bold' in names and 'Table' in names, names


def test_TB5_without_the_toolbar_find_and_slash_still_work(app):
    write_settings(app, toolbar=False)
    (a,) = started(app, note('a'))
    a.click_text(60, 8)
    app.inp.key('ctrl+f')
    wait_until(lambda: any(name(x) == 'Close (Esc)' and showing(x) for x in find_all(a.frame, lambda x: True, limit=400)),
               what='the find bar')
    app.inp.key('esc')
    app.inp.key('End')
    app.inp.key('Return')
    app.inp.type('/table')
    app.inp.key('Return')
    pick_table(app, note_id='a')
    wait_until(lambda: any(b['type'] == 'table' for b in saved_note(app, 'a')['doc']['content']),
               what='a table from /')


def test_TB6_a_collapsed_note_expands_still_without_the_toolbar(app):
    write_settings(app, toolbar=False)
    (a,) = started(app, note('a'))
    a.press('Collapse')
    settle(0.4)
    a.press('Expand')
    settle(0.4)
    assert not bar_shown(a)
