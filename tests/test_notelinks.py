import pytest

from ynote import notelinks
from ynote.notelinks import PREFIX, AmbiguousTitle, href_for, note_href, note_id, title_of


@pytest.fixture
def notes():
    notelinks.set_notes(lambda: [('n1', 'Plan B'), ('n2', 'plan b'), ('n3', 'Log'), ('n4', 'LOG'), ('n5', 'Twice'),
                                 ('n6', 'Twice'), ('n7', ' Spaced ')])
    yield
    notelinks.set_notes(None)


def test_an_id_comes_back_from_its_address():
    for nid in ['3f2c-11', 'a/b?c#d', '한글', 'x y']:
        href = note_href(nid)
        assert href.startswith(PREFIX) and note_id(href) == nid, href
        assert not any(c in href[len(PREFIX):] for c in ' ()[]#?"<>/'), href


def test_only_a_link_to_a_note_names_one():
    assert note_id('https://example.com/') is None
    assert note_id('file:///a/b') is None
    assert note_id(PREFIX) is None


def test_a_title_in_the_same_case_is_found_first_then_one_in_any_case(notes):
    assert href_for('Plan B') == note_href('n1')
    assert href_for('plan b') == note_href('n2')
    assert href_for('Spaced') == note_href('n7')
    assert href_for('nothing') is None and href_for('  ') is None


def test_a_title_several_notes_have_is_not_guessed_unless_asked(notes):
    for title in ['Twice', 'PLAN B', 'log']:
        with pytest.raises(AmbiguousTitle):
            href_for(title)
    assert href_for('Twice', first=True) == note_href('n5')


def test_a_title_is_known_by_its_id_only_with_the_notes(notes):
    assert title_of('n3') == 'Log' and title_of('gone') is None
    notelinks.set_notes(None)
    assert title_of('n3') is None and href_for('Log') is None
