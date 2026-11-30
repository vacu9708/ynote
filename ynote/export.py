"""Every note as a Markdown file of its own, in a new folder, its images in
an images folder beside the files: to read the notes in another app, keep
them in git, or take them along.

A note's file is named after its title, or its first line when it has none.
Nothing already on disk is written over: the folder is new, and notes whose
names come out the same get a number.
"""
import os
import re
import shutil

from .config import UNTITLED_LABEL
from .convert import doc_text, state_of
from .images import doc_image_files
from .markdown import image_markdown, to_markdown

IMAGES_FOLDER = 'images'
# Bytes, under the 255 most file systems allow for a name, with room for a
# number and .md; Korean takes three bytes a character.
NAME_BYTES = 200


def file_stem(title, text=''):
    """A file name, without .md, for a note: its title, else its first line,
    with what a file name cannot hold made a dash."""
    name = (title or '').strip()
    if not name:
        name = next((line.strip() for line in text.split('\n') if line.strip()), '')
    name = re.sub(r'[/\x00-\x1f\x7f]', '-', name)
    name = re.sub(r'\s+', ' ', name).strip().lstrip('.').strip()
    name = name.encode('utf-8')[:NAME_BYTES].decode('utf-8', 'ignore').strip()
    return name or UNTITLED_LABEL


def unique_path(path):
    """path, or path with a number after it when that is taken: never one on
    disk."""
    if not os.path.lexists(path):
        return path
    number = 2
    while os.path.lexists(f'{path} {number}'):
        number += 1
    return f'{path} {number}'


def note_markdown(doc):
    """A note's document as Markdown, its images linked in the images
    folder."""
    state = state_of((doc or {}).get('content') or [])
    markdown = to_markdown(state, lambda meta: image_markdown(meta, IMAGES_FOLDER))
    return markdown.rstrip('\n') + '\n'


def export_notes(notes, images_dir, folder):
    """Write notes, a list of {'title', 'doc'}, into folder, which is made
    and must not exist yet. Returns the files written, in the notes' order."""
    os.makedirs(folder)
    taken = set()
    written = []
    images = set()
    for note in notes:
        doc = note.get('doc') or {}
        stem = file_stem(note.get('title'), doc_text(doc))
        name, number = stem, 2
        # Case alike, as a folder copied to macOS or Windows would see it.
        while name.casefold() in taken:
            name, number = f'{stem} {number}', number + 1
        taken.add(name.casefold())
        path = os.path.join(folder, name + '.md')
        with open(path, 'w', encoding='utf-8') as f:
            f.write(note_markdown(doc))
        written.append(path)
        images |= doc_image_files(doc)
    copied = [name for name in sorted(images)
              if os.path.isfile(os.path.join(images_dir, name))]
    if copied:
        os.makedirs(os.path.join(folder, IMAGES_FOLDER))
        for name in copied:
            shutil.copyfile(os.path.join(images_dir, name),
                            os.path.join(folder, IMAGES_FOLDER, name))
    return written
