"""Every note as a Markdown file: its name, and nothing on disk written over."""
import os

from ynote.export import export_notes, file_stem, unique_path


def doc(*blocks):
    return {'type': 'doc', 'content': list(blocks)}


def para(*nodes):
    return {'type': 'paragraph', 'content': list(nodes)}


def text(t):
    return {'type': 'text', 'text': t}


def test_a_file_is_named_after_the_title_or_else_the_first_line():
    assert file_stem('Deploy', 'x') == 'Deploy'
    assert file_stem('', '\n  first line \nsecond') == 'first line'
    assert file_stem('', '') == 'Untitled'


def test_a_name_holds_no_slash_no_leading_dot_and_fits_a_file_system():
    assert file_stem('a/b\tc', '') == 'a-b-c'
    assert file_stem('..hidden', '') == 'hidden'
    long = file_stem('한' * 300, '')
    assert len(long.encode('utf-8')) <= 200 and set(long) == {'한'}


def test_a_taken_path_gets_a_number(tmp_path):
    path = str(tmp_path / 'notes')
    assert unique_path(path) == path
    os.makedirs(path)
    os.makedirs(path + ' 2')
    assert unique_path(path) == path + ' 3'


def test_notes_named_alike_get_numbers_and_images_are_copied(tmp_path):
    images = tmp_path / 'images'
    images.mkdir()
    (images / 'a.png').write_bytes(b'png')
    (images / 'unused.png').write_bytes(b'png')
    image = {'type': 'image', 'attrs': {'file': 'a.png', 'name': 'shot.png'}}
    out = tmp_path / 'out'
    written = export_notes([{'title': 'Same', 'doc': doc(para(text('one ')), para(image))},
                            {'title': 'same', 'doc': doc(para(text('two')))}],
                           str(images), str(out))

    assert [os.path.basename(p) for p in written] == ['Same.md', 'same 2.md']
    assert (out / 'Same.md').read_text() == 'one \n![shot.png](images/a.png)\n'
    assert os.listdir(out / 'images') == ['a.png']
