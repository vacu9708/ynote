"""The `ynote` commands that read and change the notes of the running
Ynote, for an AI agent such as Claude Code, or a script: `ynote notes`,
`ynote read NOTE`, and the rest (see ynote --help). Each is one request to
the app over D-Bus (agent.py). `ynote delete` only asks: a note goes when the
user presses Delete on the sheet it shows.

`ynote install-claude-skill` puts the skill that teaches Claude Code these
commands into Claude Code's skills folder.
"""
import argparse
import json
import os
import shutil
import sys

from gi.repository import Gio, GLib

from .agent import COMMANDS as REQUESTS, DELETE_TIMEOUT_MS, INTERFACE, OBJECT_PATH, SNAPS
from .config import APP_ID

SKILL_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'skill', 'SKILL.md')
# How long a request waits for the app, in ms.
CALL_TIMEOUT_MS = 20000

COMMANDS = REQUESTS + ('install-claude-skill',)

USAGE = '''ynote [--version]
       ynote COMMAND ...

Read and change the notes of the running Ynote. NOTE is a note's title, or
its id when titles repeat. Markdown and code are read from standard input.

  notes                    the notes: id, shown/hidden/archived, title, first line
  read NOTE                a note as Markdown
  find TEXT                the lines that hold TEXT: note id, title, line
  new TITLE [PLACE]        a new note holding the Markdown; prints its id. It opens
                           beside the note last in use, 420 x 340, unless PLACE
  write NOTE               a note made to hold the Markdown
  append NOTE              the Markdown added at the end of a note
  replace [--all] NOTE OLD NEW
                           text OLD, there once in the note's Markdown (with --all,
                           everywhere), made NEW
  insert NOTE --after LINE, insert NOTE --before LINE
                           the Markdown put after, or before, the block of the note
                           that starts with the line LINE
  code NOTE TITLE          the code of the code block titled TITLE made the input
  rename NOTE TITLE        a note given a title
  hide NOTE, show NOTE     a note hidden, or shown
  archive NOTE             a note put in the archive (show takes it out)
  delete NOTE              asks the user, on the note, to delete it, and waits for
                           their answer: only their press of Delete deletes it
  current                  the note last in use, and what is selected in it, or the
                           line at the caret
  select NOTE TEXT [--to TEXT] [--nth N]
                           point at TEXT in a note on screen: lit, scrolled to, and
                           selected, up to the end of --to when given; the note does not
                           take the focus. TEXT is as the note shows it, not Markdown;
                           --nth chooses one of several places. It ends when the user
                           selects or edits something else
  select NOTE --clear      stop pointing
  info NOTE                how a note is: state, pinned, collapsed, color, text size,
                           place and size, the screen's work area
  set NOTE [--pin|--unpin] [--collapse|--expand] [--color NAME] [--font-size N] [PLACE]
                           how a note looks (colors: yellow orange pink purple blue
                           green gray; text size 8 to 32)

PLACE, for new and set, where a note is and how large, on the screen's work area
(info prints it):
  --size WIDTH HEIGHT      its size, at least 180 x 120
  --at X Y                 its place, its top left
  --beside NOTE            next to another note on screen
  --snap WHERE             in a column or a corner, as Alt and the arrows do: left, right,
                           top-left, top-right, bottom-left, bottom-right
  install-claude-skill     teach Claude Code these commands (~/.claude/skills/ynote)

In Markdown, a fence names a code block's title and whether it is collapsed,
```bash title="Build" collapsed; an image is ![name](path to its file).'''


def _place(parser):
    parser.add_argument('--size', nargs=2, type=int, metavar=('WIDTH', 'HEIGHT'))
    parser.add_argument('--beside', metavar='NOTE')
    where = parser.add_mutually_exclusive_group()
    where.add_argument('--at', nargs=2, type=int, metavar=('X', 'Y'))
    where.add_argument('--snap', choices=sorted(SNAPS))


def _parser():
    parser = argparse.ArgumentParser(prog='ynote', usage=USAGE, add_help=False)
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('notes')
    commands.add_parser('read').add_argument('note')
    commands.add_parser('find').add_argument('text')
    new = commands.add_parser('new')
    new.add_argument('title')
    _place(new)
    commands.add_parser('write').add_argument('note')
    commands.add_parser('append').add_argument('note')
    replace = commands.add_parser('replace')
    replace.add_argument('--all', action='store_true', default=None)
    for name in ('note', 'old', 'new'):
        replace.add_argument(name)
    insert = commands.add_parser('insert')
    insert.add_argument('note')
    where = insert.add_mutually_exclusive_group(required=True)
    where.add_argument('--after')
    where.add_argument('--before')
    code = commands.add_parser('code')
    code.add_argument('note')
    code.add_argument('title')
    rename = commands.add_parser('rename')
    rename.add_argument('note')
    rename.add_argument('title')
    commands.add_parser('hide').add_argument('note')
    commands.add_parser('show').add_argument('note')
    commands.add_parser('archive').add_argument('note')
    commands.add_parser('delete').add_argument('note')
    commands.add_parser('current')
    select = commands.add_parser('select')
    select.add_argument('note')
    select.add_argument('text', nargs='?')
    select.add_argument('--to')
    select.add_argument('--nth', type=int)
    select.add_argument('--clear', action='store_true', default=None)
    commands.add_parser('info').add_argument('note')
    look = commands.add_parser('set')
    look.add_argument('note')
    for yes, no, name in (('--pin', '--unpin', 'pinned'), ('--collapse', '--expand', 'collapsed')):
        group = look.add_mutually_exclusive_group()
        group.add_argument(yes, dest=name, action='store_const', const=True)
        group.add_argument(no, dest=name, action='store_const', const=False)
    look.add_argument('--color')
    look.add_argument('--font-size', type=int)
    _place(look)
    commands.add_parser('install-claude-skill')
    return parser


def _input(what):
    if sys.stdin.isatty():
        raise SystemExit(f'ynote: give the {what} on standard input')
    return sys.stdin.read()


def _call(request, timeout=CALL_TIMEOUT_MS):
    """The app's reply to a request; exits when it is not running."""
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION)
        running = bus.call_sync('org.freedesktop.DBus', '/org/freedesktop/DBus',
                                'org.freedesktop.DBus', 'NameHasOwner',
                                GLib.Variant('(s)', (APP_ID,)), None, 0, -1, None).unpack()[0]
    except GLib.Error:
        running = False
    if not running:
        raise SystemExit('ynote: Ynote is not running: start it first')
    try:
        result = bus.call_sync(APP_ID, OBJECT_PATH, INTERFACE, 'Call',
                               GLib.Variant('(s)', (json.dumps(request),)),
                               GLib.VariantType('(s)'), 0, timeout, None)
    except GLib.Error as e:
        raise SystemExit(f'ynote: Ynote did not answer ({e.message}); '
                         'an older one may be running: quit it and start it again')
    reply = json.loads(result.unpack()[0])
    if 'error' in reply:
        raise SystemExit(f"ynote: {reply['error']}")
    return reply


def install_skill():
    folder = os.path.join(os.environ.get('CLAUDE_CONFIG_DIR') or os.path.expanduser('~/.claude'),
                          'skills', 'ynote')
    os.makedirs(folder, exist_ok=True)
    target = os.path.join(folder, 'SKILL.md')
    shutil.copyfile(SKILL_FILE, target)
    print(f'Installed the Ynote skill for Claude Code: {target}')


def main(args):
    options = _parser().parse_args(args)
    command = options.command
    if command == 'install-claude-skill':
        install_skill()
        return 0
    request = {key: value for key, value in vars(options).items() if value is not None}
    request['cwd'] = os.getcwd()
    if command in ('new', 'write', 'append', 'insert'):
        request['markdown'] = _input('Markdown')
    elif command == 'code':
        text = _input('code')
        request['text'] = text[:-1] if text.endswith('\n') else text
    reply = _call(request, DELETE_TIMEOUT_MS + CALL_TIMEOUT_MS if command == 'delete' else CALL_TIMEOUT_MS)

    if command == 'notes':
        for note in reply['notes']:
            print('\t'.join([note['id'], note['state'], note['title'], note['first_line']]))
    elif command == 'read':
        sys.stdout.write(reply['markdown'].rstrip('\n') + '\n')
    elif command == 'find':
        for match in reply['matches']:
            print('\t'.join([match['id'], match['title'], match['line']]))
    elif command == 'new':
        print(reply['id'])
    elif command == 'delete':
        if not reply['deleted']:
            raise SystemExit(f"ynote: the user did not delete the note: they chose {reply['answer']}")
        print('Deleted')
    elif command in ('info', 'set'):
        for key in ('id', 'title', 'state', 'pinned', 'collapsed', 'color', 'font_size',
                    'x', 'y', 'width', 'height', 'work_area'):
            value = reply[key]
            if isinstance(value, list):
                value = ' '.join(str(part) for part in value)
            print(f'{key}\t{str(value).lower() if isinstance(value, bool) else value}')
    elif command == 'select':
        print('Cleared' if options.clear else 'Pointed')
    elif command == 'current':
        print('\t'.join([reply['id'], reply['title']]))
        if reply.get('selection'):
            print('line at the caret:' if reply['caret'] else 'selected:')
            print(reply['selection'])
    return 0
