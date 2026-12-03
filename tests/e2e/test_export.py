"""Z. Exporting every note as Markdown: see BEHAVIORS.md. The save dialog is
GTK's own in the container, typed into as a person does."""
import os

from tests.e2e.driver import TestError, role, wait_until
from tests.e2e.web import WebNote, choose, fake_browser

ANCHOR = '￼'


def note(title, text='', **fields):
    return dict({'id': title or 'untitled', 'title': title, 'text': text or title,
                 'x': 100, 'y': 80, 'w': 500, 'h': 400}, **fields)


def export(app, notes, path):
    """Start with notes, export them all from the first one's menu into the
    folder path, as typed into the save dialog, and wait for the folder to
    open: returns what was opened."""
    opened = fake_browser(app.home, ('inode/directory',))
    app.write_notes(notes)
    app.start()
    shown = next(n for n in notes if not n.get('hidden'))
    WebNote(app, app.note(shown['title']).frame).press('Note menu')
    choose(app, 'Export all as Markdown…')
    def dialog():
        return next((w for w in app.windows() if role(w) in ('file chooser', 'dialog')), None)

    from tests.e2e.driver import Atspi, focused_text
    window = wait_until(dialog, what='the save dialog')
    wait_until(lambda: window.get_state_set().contains(Atspi.StateType.ACTIVE), what='the dialog in use')
    focused_text(window)                    # the name field
    app.inp.key('ctrl+a')
    app.inp.type(path)
    # The dialog lists names that complete what was typed, and a Return that
    # comes while that list is open only takes the name from it: as a person
    # does, Return again.
    for _ in range(4):
        app.inp.key('Return')
        try:
            wait_until(lambda: os.path.exists(opened) or not dialog(), timeout=1.5, what='the dialog to close')
            break
        except TestError:
            pass
    wait_until(lambda: os.path.exists(opened), what='the folder to open')
    with open(opened) as f:
        return f.read().strip()


def read(path, mode='r'):
    with open(path, mode, encoding=None if 'b' in mode else 'utf-8') as f:
        return f.read()


def test_Z1_every_note_hidden_ones_too_is_exported_into_a_new_folder_that_opens(app):
    folder = os.path.join(app.home, 'export')
    opened = export(app, [note('Deploy', 'kubectl apply'), note('k8s', 'restart', hidden=True)], folder)
    assert opened == folder
    assert sorted(os.listdir(folder)) == ['Deploy.md', 'k8s.md']
    assert read(os.path.join(folder, 'k8s.md')) == 'restart\n'


def test_Z2_a_file_holds_the_note_as_markdown_and_its_images_beside(app):
    images = os.path.join(app.conf, 'images')
    os.makedirs(images)
    with open(os.path.join(images, 'shot.png'), 'wb') as f:
        f.write(b'\x89PNG\r\n\x1a\n')
    folder = os.path.join(app.home, 'export')
    export(app, [note('t', 'Title\nsee this ' + ANCHOR, heading_ranges=[[0, 5]],
                      bold_ranges=[[10, 14]],
                      images=[{'file': 'shot.png', 'original_name': 'log.png', 'offset': 15}])],
           folder)
    assert read(os.path.join(folder, 't.md')) == '# Title\nsee **this** ![log.png](images/shot.png)\n'
    assert read(os.path.join(folder, 'images', 'shot.png'), 'rb') == b'\x89PNG\r\n\x1a\n'


def test_Z3_files_are_named_by_title_or_first_line_and_names_alike_get_a_number(app):
    folder = os.path.join(app.home, 'export')
    export(app, [note('Same', 'one'), note('same', 'two'), note('', 'first line\nmore'),
                 note('a/b', 'x')], folder)
    assert sorted(os.listdir(folder)) == ['Same.md', 'a-b.md', 'first line.md', 'same 2.md']
    assert read(os.path.join(folder, 'same 2.md')) == 'two\n'


def test_Z4_a_name_already_taken_is_never_written_over(app):
    # A folder there is not even offered: the dialog goes into it.
    taken = os.path.join(app.home, 'export')
    with open(taken, 'w') as f:
        f.write('mine')
    opened = export(app, [note('Deploy', 'kubectl apply')], taken)
    assert opened == taken + ' 2'
    assert read(taken) == 'mine'
    assert os.listdir(taken + ' 2') == ['Deploy.md']
