import os

from ynote.files import display_name, file_uri, files_slice, is_folder_uri, is_image, path_of

NAMES = ['display datasheet.pdf', '데이터시트 (v2).pdf', 'a#b%c?d.pdf', 'x[1] y.txt', 'it\'s & $HOME.md']


def test_a_path_comes_back_from_its_address_whatever_its_name_holds(tmp_path):
    for name in NAMES:
        path = str(tmp_path / name)
        open(path, 'w').close()
        uri = file_uri(path)
        assert path_of(uri) == path, uri
        # Nothing that ends an address or a Markdown link is left in it.
        assert not any(c in uri for c in ' ()[]#?"<>\''), uri


def test_a_folders_address_ends_with_a_slash(tmp_path):
    uri = file_uri(str(tmp_path))
    assert uri.endswith('/') and is_folder_uri(uri)
    assert path_of(uri) == str(tmp_path)
    assert not is_folder_uri(file_uri(str(tmp_path / 'gone.pdf')))
    assert file_uri(str(tmp_path / 'gone'), folder=True).endswith('/')


def test_only_this_computers_files_have_a_path():
    assert path_of('https://example.com/a.pdf') is None
    assert path_of('file://otherhost/a.pdf') is None
    assert path_of('file://localhost/home/a.pdf') == '/home/a.pdf'
    assert path_of('file:///') == '/'


def test_a_link_shows_the_files_or_folders_name():
    assert display_name('/home/u/SDK/display_datasheet.pdf') == 'display_datasheet.pdf'
    assert display_name('/home/u/SDK/') == 'SDK'
    assert display_name('/') == '/'


def test_images_are_told_by_their_name():
    assert is_image('/a/shot.PNG') and is_image('/a/b.jpeg') and is_image('/a/c.svg')
    assert not is_image('/a/datasheet.pdf') and not is_image('/a/noext')


def test_one_file_goes_into_the_line_and_several_each_on_its_own():
    one, text = files_slice([('link', 'file:///a/b%20c.pdf', 'b c.pdf')])
    assert one['openStart'] == 1 and one['openEnd'] == 1
    assert one['content'] == [{'type': 'paragraph', 'content': [
        {'type': 'text', 'text': 'b c.pdf', 'marks': [{'type': 'link', 'attrs': {'href': 'file:///a/b%20c.pdf'}}]}]}]
    assert text == '/a/b c.pdf'
    several, text = files_slice([('link', 'file:///a/x.pdf', 'x.pdf'), ('image', 'u.png', 'shot.png'),
                                 ('link', 'https://e.com', 'https://e.com')])
    assert len(several['content']) == 3
    assert several['content'][1]['content'][0] == {'type': 'image', 'attrs': {'file': 'u.png', 'name': 'shot.png'}}
    assert text == '/a/x.pdf\nshot.png\nhttps://e.com'


def test_a_non_utf8_name_survives(tmp_path):
    name = os.fsdecode(b'\xffbad.pdf')
    path = os.path.join(str(tmp_path), name)
    assert path_of(file_uri(path)) == path
