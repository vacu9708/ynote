"""The `ynote` commands that read and change the notes of the running
Ynote, for an AI agent such as Claude Code or Codex, or a script: `ynote notes`,
`ynote read NOTE`, and the rest (see ynote --help). Each is one request to
the app over D-Bus (agent.py).

`ynote install-claude-skill` and `ynote install-codex-skill` put the skill
that teaches Claude Code, or Codex, these commands into its skills folder.
"""
import argparse
import json
import os
import shutil
import sys

from gi.repository import Gio, GLib

from .agent import COMMANDS as REQUESTS, INTERFACE, OBJECT_PATH, SNAPS
from .config import APP_ID

SKILL_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'skill', 'SKILL.md')
# How long a request waits for the app, in ms.
CALL_TIMEOUT_MS = 20000

COMMANDS = REQUESTS + ('install-claude-skill', 'install-codex-skill')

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
  delete NOTE              deletes a note, for good: nothing brings it back
  current                  what is selected, with its note, or else the line at the
                           caret of the note last in use
  select NOTE TEXT [--to TEXT] [--nth N]
                           point at TEXT in a note on screen: lit, scrolled to, and
                           selected, up to the end of --to when given; the note does not
                           take the focus. TEXT is as the note shows it, not Markdown;
                           --nth chooses one of several places. It ends when the user
                           selects or edits something else
  select NOTE --clear      stop pointing
  wait NOTE [--ask TEXT] [--choices WORD ...] [--timeout SECONDS]
                           wait for the user's reply in a note on screen: a box below its
                           text, shown while waiting, with TEXT above it and a button for
                           each WORD, takes what they write; Enter, or a button, sends it,
                           with what they selected in the note, and how they changed the
                           note. Waits as long as it takes, unless --timeout; stopping the
                           command ends the wait and takes the box away
  screens                  the monitors, left to right: number, work area x y width
                           height, name, primary
  info NOTE                how a note is: state, pinned, collapsed, color, text size,
                           place and size, the screen's work area
  set NOTE [--pin|--unpin] [--collapse|--expand] [--color NAME] [--font-size N] [PLACE]
                           how a note looks (colors: yellow orange pink purple blue
                           green gray; text size 8 to 32)

PLACE, for new and set, where a note is and how large, on the screen's work area
(info prints it):
  --size WIDTH HEIGHT      its size, at least 180 x 120
  --at X Y                 its place, its top left
  --screen N               on screen N (`ynote screens` lists them, left to right); with
                           --at, X and Y are from that screen's top left, else it is
                           centered there
  --beside NOTE            next to another note on screen
  --snap WHERE             in a column or a corner of its screen (or of --screen), as Alt
                           and the arrows do: left, right, top-left, top-right,
                           bottom-left, bottom-right
  install-claude-skill     teach Claude Code these commands (~/.claude/skills/ynote)
  install-codex-skill      teach Codex these commands (~/.agents/skills/ynote)

In Markdown, a fence names a code block's title and whether it is collapsed,
```bash title="Build" collapsed; an image is ![name](path to its file).'''


def _place(parser):
    parser.add_argument('--size', nargs=2, type=int, metavar=('WIDTH', 'HEIGHT'))
    parser.add_argument('--beside', metavar='NOTE')
    parser.add_argument('--screen', type=int, metavar='N')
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
    commands.add_parser('screens')
    select = commands.add_parser('select')
    select.add_argument('note')
    select.add_argument('text', nargs='?')
    select.add_argument('--to')
    select.add_argument('--nth', type=int)
    select.add_argument('--clear', action='store_true', default=None)
    wait = commands.add_parser('wait')
    wait.add_argument('note')
    wait.add_argument('--ask')
    wait.add_argument('--choices', nargs='+', metavar='WORD')
    wait.add_argument('--timeout', type=int)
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
    commands.add_parser('install-codex-skill')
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


def install_skill(tool):
    """Copy the skill into the user's skills folder of `tool`, Claude Code or Codex."""
    if tool == 'Claude Code':
        skills = os.path.join(os.environ.get('CLAUDE_CONFIG_DIR') or os.path.expanduser('~/.claude'), 'skills')
    else:
        skills = os.path.expanduser('~/.agents/skills')
    folder = os.path.join(skills, 'ynote')
    os.makedirs(folder, exist_ok=True)
    target = os.path.join(folder, 'SKILL.md')
    shutil.copyfile(SKILL_FILE, target)
    print(f'Installed the Ynote skill for {tool}: {target}')


def _print_reply(reply):
    """What the user replied, in sections an agent reads: the choice they
    pressed, what they wrote, what they selected, then each change they made
    to the note."""
    if reply.get('choice'):
        print(f"chose: {reply['choice']}")
    if reply['text'] or not reply.get('choice'):
        print('reply:')
        print(reply['text'] or '(nothing written: Enter alone)')
    if reply.get('quote'):
        print('selected:')
        print(reply['quote'])
    for change in reply['changes']:
        kind = change['kind']
        if kind in ('ticked', 'cleared'):
            print(f"{kind}: {change['line']}")
        elif kind == 'added':
            after = change['after']
            print('added at the top:' if after is None else f'added after the line {after}:')
            print('\n'.join(change['lines']))
        elif kind == 'changed':
            print('changed:')
            print('\n'.join(['- ' + line for line in change['from']] + ['+ ' + line for line in change['to']]))
        else:
            print('removed:')
            print('\n'.join(change['lines']))


def main(args):
    options = _parser().parse_args(args)
    command = options.command
    if command in ('install-claude-skill', 'install-codex-skill'):
        install_skill('Claude Code' if command == 'install-claude-skill' else 'Codex')
        return 0
    request = {key: value for key, value in vars(options).items() if value is not None}
    request['cwd'] = os.getcwd()
    if command in ('new', 'write', 'append', 'insert'):
        request['markdown'] = _input('Markdown')
    elif command == 'code':
        text = _input('code')
        request['text'] = text[:-1] if text.endswith('\n') else text
    if command != 'wait':
        wait = CALL_TIMEOUT_MS
    elif options.timeout:
        wait = options.timeout * 1000 + CALL_TIMEOUT_MS
    else:
        wait = 2 ** 31 - 1   # as long as it takes
    reply = _call(request, wait)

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
        print('Deleted')
    elif command in ('info', 'set'):
        for key in ('id', 'title', 'state', 'pinned', 'collapsed', 'color', 'font_size',
                    'x', 'y', 'width', 'height', 'work_area', 'screen'):
            value = reply[key]
            if isinstance(value, list):
                value = ' '.join(str(part) for part in value)
            print(f'{key}\t{str(value).lower() if isinstance(value, bool) else value}')
    elif command == 'screens':
        for screen in reply['screens']:
            print('\t'.join([str(screen['n']), f"{screen['x']} {screen['y']} {screen['width']} {screen['height']}",
                            screen['name'] or '-', 'primary' if screen['primary'] else '']))
    elif command == 'wait':
        _print_reply(reply)
    elif command == 'select':
        print('Cleared' if options.clear else 'Pointed')
    elif command == 'current':
        print('\t'.join([reply['id'], reply['title']]))
        if reply.get('selection'):
            print('line at the caret:' if reply['caret'] else 'selected:')
            print(reply['selection'])
    return 0
