"""Links to files and folders on this computer, as a note holds them.

A link to a file is a link mark like any other, with a file:// address: a
folder's ends with /, so the page draws a folder's mark without asking the
disk. Every character that could end an address or a Markdown link, as a
space or a parenthesis, is escaped in it, and a name with anything else in
it, Korean too, comes back as it was.

A file dropped on a note or pasted from a file manager is a link, but an
image, which shows in the note as an image pasted does; one chosen with
File… is always a link (files_slice()).
"""
import mimetypes
import os
from urllib.parse import quote, unquote_to_bytes, urlsplit

# The images a note shows (GdkPixbuf and WebKit both read them).
IMAGE_TYPES = ('image/png', 'image/jpeg', 'image/gif', 'image/webp', 'image/bmp', 'image/svg+xml')


def file_uri(path, folder=None):
    """The file:// address of a path. A folder's ends with /; folder, when
    known, says whether it is one, else the disk does."""
    path = os.path.abspath(path)
    if folder is None:
        folder = os.path.isdir(path)
    uri = 'file://' + quote(os.fsencode(path), safe='/')
    if folder and not uri.endswith('/'):
        uri += '/'
    return uri


def path_of(uri):
    """The path of a file:// address on this computer, or None for any other
    address."""
    if not uri.startswith('file://'):
        return None
    parts = urlsplit(uri)
    if parts.netloc not in ('', 'localhost') or not parts.path.startswith('/'):
        return None
    path = os.fsdecode(unquote_to_bytes(parts.path))
    return path.rstrip('/') or '/'


def is_folder_uri(uri):
    return uri.startswith('file://') and uri.endswith('/')


def display_name(path):
    """What a link to a path shows: the file's or the folder's name."""
    return os.path.basename(path.rstrip('/')) or path


def is_image(path):
    """Whether a file is an image a note shows, by its name."""
    kind, _encoding = mimetypes.guess_type(path)
    return kind in IMAGE_TYPES


def files_slice(entries):
    """The slice a note takes for files, and the text code takes for them.

    entries: ('link', href, name) or ('image', file in the images folder,
    name). One goes into the line where it lands; several each on a line of
    their own, as several lines pasted do."""
    blocks, lines = [], []
    for kind, target, name in entries:
        if kind == 'image':
            node = {'type': 'image', 'attrs': {'file': target, 'name': name}}
            lines.append(name)
        else:
            node = {'type': 'text', 'text': name,
                    'marks': [{'type': 'link', 'attrs': {'href': target}}]}
            lines.append(path_of(target) or target)
        blocks.append({'type': 'paragraph', 'content': [node]})
    return {'content': blocks, 'openStart': 1, 'openEnd': 1}, '\n'.join(lines)
