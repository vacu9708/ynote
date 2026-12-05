import os

from . import wslg


APP_ID = 'io.github.youngsikyang.ynote'

PACKAGE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(PACKAGE_DIR)
ICON_PATH = os.path.join(PROJECT_DIR, 'icon.png')

CONF_DIR = os.path.expanduser('~/.config/ynote')
NOTES_FILE = os.path.join(CONF_DIR, 'notes.json')
# The notes as Ynote 1 saved them, kept as they were when first opened in
# today's format, which Ynote 1 cannot read. Their images are kept too.
OLD_NOTES_FILE = os.path.join(CONF_DIR, 'notes-old.json')
# Copies of notes.json, one a day for the last days Ynote started.
BACKUPS_DIR = os.path.join(CONF_DIR, 'backups')
BACKUPS_KEPT = 7
# The form a note's document is saved in, saved with each note as 'format'.
# Raised when a change to it could not be read by the Ynote before: a note
# of a higher format, saved by a newer Ynote, is kept as it is, unchanged
# (web_note_window.py); a lower one goes through convert.MIGRATIONS. A note
# saved before formats were numbered, with a document, is format 1; one
# without, Ynote 1's, is 0. A note is saved in the lowest format that holds
# it (convert.doc_format()), so the Ynote before still reads all it can.
FORMAT = 3
IMAGES_DIR = os.path.join(CONF_DIR, 'images')
SETTINGS_FILE = os.path.join(CONF_DIR, 'settings.json')

# Per-user XDG autostart entry that starts Ynote at login.
AUTOSTART_FILE = os.path.expanduser('~/.config/autostart/ynote.desktop')

IMAGE_ANCHOR = '\uFFFC'

# A line break inside a line, as Shift+Enter makes in a list item: one
# character of the old format's text, which a document holds as a hard_break.
LINE_BREAK = '\u2028'

# Invisible sentinel used so an otherwise empty line can carry the code tag.
# Older versions used NBSP (\u00a0), which renders as a visible space.
CODE_ANCHOR = '\u2060'

# The padding of inline code: one of these at each end of it, in the body font.
# A figure space is about half an em wide, so the box has room for its padding
# and for a gap from the text beside it, and no line breaks next to it, so the
# padding never wraps apart from the code. It is copied out as a plain space.
CODE_PAD_CHAR = '\u2007'
# The padding before 1.14, an en space, after which a line could break.
OLD_CODE_PAD_CHAR = '\u2002'

# A line holding exactly this text is drawn as a divider, like in Markdown.
DIVIDER_TEXT = '---'

# List markers are plain text at the start of a line, after any indent, so
# a note stays readable as text and needs no extra saved fields.
BULLET_MARKER = '• '
CHECKBOX_MARKER = '\u2610 '        # ☐, an open to-do
CHECKED_MARKER = '\u2611 '         # ☑, a done to-do
# An item of a numbered list, in the old format: invisible, as today's
# clipboard is the only place it is (convert.state_of()).
NUMBER_MARKER = '\u2062 '
# A quote is a marker too, so it works like a list item: Enter continues it
# and an empty one ends it. As text, a bar before the line reads as a quote.
QUOTE_MARKER = '\u258d '          # ▍

# A section that folds away: its title line starts with one of these, open or
# folded, and a line holding only EXPAND_END ends it. What is between them is
# its content, of any kind. Sections can be inside sections.
EXPAND_OPEN = '\u25be '           # ▾
EXPAND_CLOSED = '\u25b8 '         # ▸
EXPAND_END = '\u2064'

# A line that starts with this invisible character is a row of a table, and
# its cells are separated by tabs. Like a list marker it is text, so a table
# is saved, undone, and copied between notes as its text. Consecutive rows are
# one table, and the first of them is its header.
TABLE_MARKER = '\u2063'

# Shown for a note without a title. Kept apart from NEW_NOTE_LABEL, the action
# that creates a note, so renaming one never changes the other.
UNTITLED_LABEL = 'Untitled'
NEW_NOTE_LABEL = 'New Note'

# The width and height of a new note, which is square, unless its bottom bar
# needs it wider.
NEW_NOTE_SIDE = wslg.px(260)


def display_path(path):
    """Show a path under the home directory as ~/..., for messages."""
    home = os.path.expanduser('~')
    if path.startswith(home + os.sep):
        return '~' + path[len(home):]
    return path
