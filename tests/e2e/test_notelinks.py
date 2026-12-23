"""NL. Links from one note to another, [[Note Name]]. See BEHAVIORS.md."""
from tests.e2e.driver import active_title, name, quiet, wait_until
from tests.e2e.test_agent import ynote
from tests.e2e.web import NOTE, WebNote, assert_saved, choose, menu, menu_items, menu_open, saved_note

PLAN = {'id': 'plan', 'title': 'Plan B', 'text': 'the plan', 'x': 100, 'y': 450, 'w': 400, 'h': 250,
        'hidden': True}
LOG = {'id': 'log', 'title': 'Board log', 'text': 'boot log', 'x': 600, 'y': 450, 'w': 300, 'h': 200}
OLD = {'id': 'old', 'title': 'Old plan', 'text': 'the old one', 'hidden': True, 'archived': True}


def link_doc(note_id, text):
    """A paragraph holding a link to the note with note_id, then more text."""
    return {'type': 'doc', 'attrs': {'links': 1}, 'content': [{'type': 'paragraph', 'content': [
        {'type': 'text', 'text': text, 'marks': [{'type': 'link', 'attrs': {'href': 'ynote://note/' + note_id}}]},
        {'type': 'text', 'text': ' then more'}]}]}


def started(app, *others, click=True, **fields):
    """The note test, with fields, and the others; test clicked into at the
    end of its first line, unless not click, as for a link there."""
    app.write_notes([dict(NOTE, **fields)] + [dict(NOTE, **o) for o in others])
    app.start()
    note = WebNote(app, app.note('test').frame)
    note.wait_for_editor()
    if not click:
        return note
    note.click_text(0, 10)
    note.wait_for_keys()
    app.inp.key('end')
    quiet()
    return note


def links(app, note_id='test'):
    """Each link in the saved note: its text and address."""
    found = []

    def walk(node):
        for mark in node.get('marks') or []:
            if mark['type'] == 'link':
                found.append((node['text'], mark['attrs']['href']))
        for child in node.get('content') or []:
            walk(child)
    walk(saved_note(app, note_id)['doc'])
    return found


def items(app):
    return [name(i) for i in menu_items(app)]


def titles(app):
    return sorted(n.title for n in app.notes())


def dialog_text(app):
    return ' '.join(app.texts_in(app.dialog()))


def test_NL1_double_brackets_list_the_other_notes_narrowed_as_typed_and_enter_links_the_first(app, inp):
    started(app, PLAN, LOG, OLD)
    inp.type('see [[')
    menu(app)
    wait_until(lambda: len(items(app)) == 3, what=lambda: f'every other note: {items(app)}')
    assert not any(i.startswith('test') for i in items(app))
    inp.type('pla')
    wait_until(lambda: [i.split()[0] for i in items(app)] == ['Plan', 'Old', 'New'],
               what=lambda: f'Plan B, Old plan, then New note: {items(app)}')
    inp.key('enter')
    wait_until(lambda: links(app) == [('Plan B', 'ynote://note/plan')], what='the link to Plan B')
    assert_saved(app, "paragraph('see ' 'Plan B'[link])", last_line=False)


def test_NL2_double_brackets_typed_whole_link_to_the_note_titled_so_whatever_the_case(app, inp):
    started(app, PLAN)
    inp.type('see [[plan b]] now')
    wait_until(lambda: links(app) == [('Plan B', 'ynote://note/plan')], what='the link to Plan B')
    assert_saved(app, "paragraph('see ' 'Plan B'[link] ' now')", last_line=False)


def test_NL3_a_name_no_note_has_offers_a_new_note_which_is_made_hidden_and_linked(app, inp):
    started(app, PLAN)
    inp.type('[[Gate check')
    wait_until(lambda: items(app) == ['New note “Gate check”'], what=lambda: f'New note: {items(app)}')
    inp.key('enter')
    made = wait_until(lambda: next((n for n in app.saved() if n.get('title') == 'Gate check'), None),
                      what='the note made')
    assert made['hidden'] and titles(app) == ['test']
    wait_until(lambda: links(app) == [('Gate check', 'ynote://note/' + made['id'])], what='the link to it')


def test_NL4_double_brackets_typed_whole_for_a_name_no_note_has_make_that_note(app, inp):
    started(app)
    inp.type('[[Gate check]]')
    made = wait_until(lambda: next((n for n in app.saved() if n.get('title') == 'Gate check'), None),
                      what='the note made')
    wait_until(lambda: links(app) == [('Gate check', 'ynote://note/' + made['id'])], what='the link to it')


def test_NL5_a_click_on_a_link_shows_the_hidden_note_and_brings_it_forward(app, inp):
    note = started(app, PLAN, click=False, doc=link_doc('plan', 'Plan B'), w=520, h=300, x=400, y=100)
    assert titles(app) == ['test']
    inp.click(*note.text_point(20, 10))
    wait_until(lambda: active_title(inp) == 'Plan B', what='the note linked to, in front')
    assert titles(app) == ['Plan B', 'test']


def test_NL6_a_note_renamed_has_the_links_to_it_follow_but_one_with_text_of_its_own(app, inp):
    other = {'id': 'other', 'title': 'other', 'hidden': True, 'doc': link_doc('plan', 'Plan B')}
    started(app, PLAN, other, click=False, doc={'type': 'doc', 'attrs': {'links': 1}, 'content': [
        link_doc('plan', 'Plan B')['content'][0], link_doc('plan', 'the plan')['content'][0]]})
    ynote(app, 'rename', 'Plan B', 'Plan C')
    wait_until(lambda: [t for t, _ in links(app)] == ['Plan C', 'the plan'], what='the links in test')
    wait_until(lambda: [t for t, _ in links(app, 'other')] == ['Plan C'], what='the link in a hidden note')


def test_NL7_a_link_to_a_note_deleted_says_so(app, inp):
    note = started(app, click=False, doc=link_doc('gone', 'Plan B'), w=520, h=300, x=400, y=100)
    inp.click(*note.text_point(20, 10))
    assert 'was deleted' in dialog_text(app)
    assert titles(app) == ['test']


def test_NL8_esc_closes_the_list_and_keeps_the_text(app, inp):
    started(app, PLAN)
    inp.type('[[Pl')
    menu(app)
    inp.key('esc')
    wait_until(lambda: not menu_open(app), what='the list to close')
    inp.type(' x')
    assert_saved(app, "paragraph('[[Pl x')", last_line=False)
    assert links(app) == []


def test_NL9_the_commands_read_and_write_a_link_to_a_note_as_double_brackets(app):
    started(app, PLAN, dict(PLAN, id='plan2', title='Twice'), dict(PLAN, id='plan3', title='Twice'))
    ynote(app, 'append', 'test', stdin='Back to [[Plan B]]\n')
    wait_until(lambda: links(app) == [('Plan B', 'ynote://note/plan')], what='the link to Plan B')
    assert ynote(app, 'read', 'test').stdout.endswith('Back to [[Plan B]]\n')
    failed = ynote(app, 'append', 'test', stdin='[[Twice]]\n', ok=False)
    assert '2 notes are titled' in failed.stdout + failed.stderr


def test_NL10_link_to_note_in_the_slash_menu_opens_the_list(app, inp):
    started(app, PLAN)
    inp.type('/note')
    wait_until(lambda: items(app)[:1] and items(app)[0].startswith('Link to note'),
               what=lambda: f'Link to note first: {items(app)}')
    inp.key('enter')
    wait_until(lambda: items(app)[:1] and items(app)[0].startswith('Plan B'), what=lambda: f'the notes: {items(app)}')
    assert_saved(app, 'paragraph()', last_line=False)
    inp.key('enter')
    wait_until(lambda: links(app) == [('Plan B', 'ynote://note/plan')], what='the link to Plan B')


def link_to_note(app, note):
    """＋'s Link to note, its list open."""
    note.press('More to insert')
    choose(app, 'Link to note')
    wait_until(lambda: items(app) and items(app)[-1].startswith('New note'), what='the list of notes')


def test_NL11_link_to_note_closed_with_nothing_chosen_leaves_nothing(app, inp):
    note = started(app, PLAN)
    inp.type('see ')
    link_to_note(app, note)
    inp.type('pl')
    inp.key('esc')
    wait_until(lambda: not menu_open(app), what='the list to close')
    note.wait_for_keys()
    link_to_note(app, note)
    note.click_text(200, 150)
    wait_until(lambda: not menu_open(app), what='the list to close')
    note.wait_for_keys()
    inp.type('x')
    assert_saved(app, "paragraph('see x')", last_line=False)


def test_NL12_a_name_no_note_has_in_link_to_note_makes_that_note(app, inp):
    note = started(app, PLAN)
    link_to_note(app, note)
    inp.type('Gate check')
    wait_until(lambda: items(app)[-1] == 'New note “Gate check”', what=lambda: f'New note: {items(app)}')
    inp.key('enter')
    made = wait_until(lambda: next((n for n in app.saved() if n.get('title') == 'Gate check'), None),
                      what='the note made')
    assert made['hidden']
    wait_until(lambda: links(app) == [('Gate check', 'ynote://note/' + made['id'])], what='the link to it')


def test_NL13_link_to_note_makes_the_text_selected_the_link(app, inp):
    note = started(app, PLAN, LOG)
    inp.type('see **this** now')
    inp.key('home')
    for _ in range(4):
        inp.key('right')
    for _ in range(4):
        inp.key('shift+right')
    link_to_note(app, note)
    inp.type('plan')
    inp.key('enter')
    wait_until(lambda: links(app) == [('this', 'ynote://note/plan')], what='the link to Plan B')
    # The bold stays on the text.
    assert_saved(app, "paragraph('see ' 'this'[strong,link] ' now')", last_line=False)
