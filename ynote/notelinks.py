"""Links from one note to another, typed [[Note Name]].

A link to a note is a link mark like any other, with an address made of the
note's id: ynote://note/<id>. Its text is the note's title when it was
made, and follows the title as the note is renamed. A link to a note that
was deleted stays, shown as gone.

In Markdown such a link is [[Title]] when its text is the title of the note
it links to, else [text](ynote://note/<id>). Reading [[Title]] needs the
notes: the app gives them with set_notes(), a function returning each
note's (id, title), in the order a title shared by several is resolved in.
Without them, [[Title]] stays text, and every link to a note is written with
its address.
"""
from urllib.parse import quote, unquote

PREFIX = 'ynote://note/'

_notes = None


class AmbiguousTitle(ValueError):
    """[[Title]] names several notes: which one is not known."""

    def __init__(self, title, count):
        super().__init__(f'{count} notes are titled “{title}”: link to one with '
                         f'[{title}](ynote://note/ID), its id from `ynote notes`')
        self.title = title


def set_notes(notes):
    """notes: a function returning every note's (id, title), or None."""
    global _notes
    _notes = notes


def note_href(note_id):
    """The address of the link to the note with note_id."""
    return PREFIX + quote(note_id, safe='')


def note_id(href):
    """The id of the note a link's address names, or None for any other
    address."""
    if not href or not href.startswith(PREFIX) or len(href) == len(PREFIX):
        return None
    return unquote(href[len(PREFIX):])


def title_of(note_id_):
    """The title of the note with that id, or None when no note has it, or
    the notes are not known."""
    if _notes is None:
        return None
    return next((title for nid, title in _notes() if nid == note_id_), None)


def href_for(title, first=False):
    """The address of the link to the note titled title: the one in the
    same case before those that are not, else the one whatever the case.
    None when no note has the title, or the notes are not known. Several
    alike raise AmbiguousTitle, unless first, which takes the first."""
    title = title.strip()
    if _notes is None or not title:
        return None
    notes = list(_notes())
    for same in (lambda t: t == title, lambda t: t.casefold() == title.casefold()):
        found = [nid for nid, t in notes if same(t.strip())]
        if len(found) > 1 and not first:
            raise AmbiguousTitle(title, len(found))
        if found:
            return note_href(found[0])
    return None
