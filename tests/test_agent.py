"""What the ynote commands do to a note's blocks (agent.py)."""
import pytest

from ynote.agent import AgentError, with_inserted
from ynote.markdown import from_markdown, to_markdown


def note(markdown):
    return {'type': 'doc', 'content': from_markdown(markdown)}


def test_a_block_goes_after_or_before_the_line_that_starts_one_with_no_blank_line_between():
    doc = note('line 1\nline 2\nline 3')

    after = with_inserted(doc, from_markdown('NEW'), 'line 2')
    before = with_inserted(doc, from_markdown('NEW'), 'line 2', after=False)

    assert to_markdown(after) == 'line 1\nline 2\nNEW\nline 3'
    assert to_markdown(before) == 'line 1\nNEW\nline 2\nline 3'


def test_a_list_or_a_quote_is_one_block_after_which_a_block_goes():
    doc = note('text\n- a\n- b\n> q1\n> q2')

    assert to_markdown(with_inserted(doc, from_markdown('NEW'), '- a')) == 'text\n- a\n- b\nNEW\n> q1\n> q2'


@pytest.mark.parametrize('line', ['- b', '> q2'])
def test_a_line_inside_a_list_or_a_quote_says_to_use_replace(line):
    doc = note('text\n- a\n- b\n\n> q1\n>\n> q2')

    with pytest.raises(AgentError, match='inside a list, a quote.*ynote replace'):
        with_inserted(doc, from_markdown('NEW'), line)


def test_a_line_no_block_starts_with_is_refused_and_so_is_one_two_start():
    doc = note('same\nsame')

    with pytest.raises(AgentError, match='No block of the note starts'):
        with_inserted(doc, from_markdown('NEW'), 'nope')
    with pytest.raises(AgentError, match='2 blocks'):
        with_inserted(doc, from_markdown('NEW'), 'same')


def test_note_changes_tell_lines_added_after_a_line_changed_removed_and_boxes_ticked():
    from ynote.agent import note_changes
    before = '# Build\n\nparse makes tokens\n\nrun them\n\n- [ ] Got it\n- [ ] Again, please\n\nold line'
    after = ('# Build\n\nparse makes tokens\n\nWhat is a token?\n\nrun them all\n\n'
             '- [x] Got it\n- [ ] Again, please')
    assert note_changes(before, after) == [
        {'kind': 'added', 'after': 'parse makes tokens', 'lines': ['What is a token?']},
        {'kind': 'changed', 'from': ['run them'], 'to': ['run them all']},
        {'kind': 'ticked', 'line': 'Got it'},
        {'kind': 'removed', 'lines': ['old line']},
    ]
    assert note_changes('a', 'b\n\na') == [{'kind': 'added', 'after': None, 'lines': ['b']}]
    assert note_changes('a\n\nb', 'a\n\n\nb') == []
