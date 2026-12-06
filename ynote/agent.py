"""What the `ynote` commands (cli.py) ask of the running Ynote, as an AI
agent such as Claude Code or Codex asks it: read the notes, and change them as a
person does in the note. A note goes only when the user presses Delete
on the sheet the note shows for it (`ynote delete`).

The commands reach the app over D-Bus, one JSON request in and one JSON
reply out, so a change goes through the open note: a file written beside
it would be saved over by the app. A change is made in the note's page as
one step to undo, changing only what differs (note.js, agentEdit()).

A note is read and written as Markdown, as `ynote read` gives it:
its code blocks' titles in the fences, its images as paths to their files.
"""
import difflib
import json
import os
import re
import sys

from gi.repository import Gio, GLib

from . import wslg
from .config import APP_ID, IMAGES_DIR, UNTITLED_LABEL
from .convert import blocks_of, doc_text
from .files import file_uri, is_image, path_of
from .markdown import from_markdown, image_markdown, to_markdown
from .notelinks import AmbiguousTitle
from .snap import fit_in, place_beside, snap_in
from .styles import PALETTE

INTERFACE = APP_ID + '.Agent'
OBJECT_PATH = '/' + APP_ID.replace('.', '/') + '/Agent'
INTERFACE_XML = f'''<node>
  <interface name="{INTERFACE}">
    <method name="Call">
      <arg type="s" name="request" direction="in"/>
      <arg type="s" name="reply" direction="out"/>
    </method>
  </interface>
</node>'''
# How long an edit waits for the note's page to make it.
EDIT_TIMEOUT_MS = 10000
# How long `ynote set` waits for a note to get where it was put, and how often
# it looks: the window manager moves a window after the request, not at it.
PLACE_TIMEOUT_MS = 1000
PLACE_POLL_MS = 25
# What a request can ask: each is a method _<command> of Agent.
COMMANDS = ('notes', 'read', 'find', 'new', 'write', 'append', 'replace', 'insert', 'code',
            'rename', 'hide', 'show', 'archive', 'delete', 'current', 'select', 'wait', 'screens', 'info', 'set')
# The least height a note waited on is given, so its reply box and some of
# its text show together, more with choices; how many choices a wait offers,
# and how long one is.
WAIT_HEIGHT, WAIT_CHOICES_HEIGHT = 260, 34
WAIT_MAX_CHOICES, WAIT_CHOICE_LENGTH = 6, 40
# The arrows that snap a note, as Alt and them do, for each place `--snap` names.
SNAPS = {'left': ['left'], 'right': ['right'],
         'top-left': ['left', 'up'], 'top-right': ['right', 'up'],
         'bottom-left': ['left', 'down'], 'bottom-right': ['right', 'down']}
# The size a note made by a command has, when it is not given: wide enough to
# read what an agent writes, as the small square of a note typed into is not.
AGENT_NOTE_SIZE = (wslg.px(420), wslg.px(340))
# The least a note can be, as web_note_window.py has it.
MIN_NOTE_SIZE = (180, 120)
# How much of a note's first line `ynote notes` shows.
FIRST_LINE_CHARS = 80


_BOX_RE = re.compile(r'^(\s*(?:[-*+]|\d+[.)]) )\[([ xX])\] ')


def _similar(a, b):
    return difflib.SequenceMatcher(None, a, b, autojunk=False).ratio() >= 0.6


def note_changes(before, after):
    """How a note's Markdown changed, as what the user did, in the order of
    the note: lines added after a line ('after', None at the top), a line
    changed, boxes ticked or cleared, lines removed. Blank lines are left
    out; in a stretch that changed, a line much like one that was there is
    that line changed."""
    old = [line for line in before.split('\n') if line.strip()]
    new = [line for line in after.split('\n') if line.strip()]
    events = []
    for op, a1, a2, b1, b2 in difflib.SequenceMatcher(None, old, new, autojunk=False).get_opcodes():
        if op == 'equal':
            continue
        i = a1
        for j in range(b1, b2):
            k = next((k for k in range(i, a2) if _similar(old[k], new[j])), None)
            if k is None:
                events.append(('added', j))
                continue
            events.extend(('removed', old[g]) for g in range(i, k))
            events.append(('changed', old[k], new[j]))
            i = k + 1
        events.extend(('removed', old[g]) for g in range(i, a2))
    changes = []
    for event in events:
        last = changes[-1] if changes else None
        if event[0] == 'added':
            j = event[1]
            if last and last['kind'] == 'added' and last['_end'] == j:
                last['lines'].append(new[j])
                last['_end'] = j + 1
            else:
                changes.append({'kind': 'added', 'after': new[j - 1] if j else None,
                                'lines': [new[j]], '_end': j + 1})
        elif event[0] == 'removed':
            if last and last['kind'] == 'removed':
                last['lines'].append(event[1])
            else:
                changes.append({'kind': 'removed', 'lines': [event[1]]})
        else:
            _, was, now = event
            m, k = _BOX_RE.match(was), _BOX_RE.match(now)
            if m and k and _BOX_RE.sub('', was) == _BOX_RE.sub('', now):
                if (m.group(2) == ' ') != (k.group(2) == ' '):
                    changes.append({'kind': 'ticked' if k.group(2) != ' ' else 'cleared',
                                    'line': _BOX_RE.sub('', now)})
            else:
                changes.append({'kind': 'changed', 'from': [was], 'to': [now]})
    for change in changes:
        change.pop('_end', None)
    return changes


class AgentError(Exception):
    """A request that cannot be done, and why, for the one who asked."""


# --- Markdown ---------------------------------------------------------------

def note_markdown(doc):
    """A note's document as Markdown: code blocks with their titles, and
    images as paths to their files, which can be read."""
    return to_markdown((doc or {}).get('content') or [],
                       lambda attrs: image_markdown(attrs, IMAGES_DIR), heads=True)


def _path(target, cwd):
    """The path a link or an image in written Markdown names: an absolute
    path, a file:// address, or a path from cwd; None for an address."""
    if target.startswith('file://'):
        return path_of(target)
    if '://' in target or target.startswith(('mailto:', '#')):
        return None
    return os.path.normpath(os.path.join(cwd or '/', os.path.expanduser(target)))


def markdown_blocks(markdown, cwd=None, copy_image=None, end=True):
    """The blocks of a note holding Markdown: each image read from the file
    it names, copied in by copy_image(path), which gives its name in the
    images folder, unless it is in that folder already; each link to a path
    made a link to that file or folder. A note ends with a line to type on,
    as one pasted in does, unless end is false, for what goes in the middle."""
    def image(name, target):
        path = _path(target, cwd)
        if path is not None and os.path.dirname(path) == os.path.normpath(IMAGES_DIR):
            # The note's own, kept also when its file is gone, as it was.
            return {'file': os.path.basename(path), 'name': name}
        if path is None or not os.path.isfile(path) or not is_image(path):
            raise AgentError(f'No image at {target}')
        if copy_image is None:
            raise AgentError(f'No image at {target}')
        return {'file': copy_image(path), 'name': name}

    def linked(nodes):
        for node in nodes:
            for mark in node.get('marks') or []:
                if mark.get('type') == 'link':
                    path = _path(mark['attrs']['href'], cwd)
                    if path is not None and os.path.exists(path):
                        mark['attrs']['href'] = file_uri(path, os.path.isdir(path) or None)
            linked(node.get('content') or [])
    try:
        blocks = from_markdown(markdown, image)
    except AmbiguousTitle as e:
        raise AgentError(str(e)) from None
    linked(blocks)
    if end and (not blocks or blocks[-1].get('type') != 'paragraph'):
        blocks.append({'type': 'paragraph'})
    return blocks


def _code_blocks(node, title):
    """The code blocks in node, at any depth, titled title."""
    found = []
    for child in node.get('content') or []:
        if child.get('type') == 'code_block':
            if ((child.get('attrs') or {}).get('title') or '') == title:
                found.append(child)
        else:
            found.extend(_code_blocks(child, title))
    return found


def with_code(doc, title, text):
    """doc, a copy, with the code of the code block titled title made text."""
    doc = json.loads(json.dumps(doc))
    found = _code_blocks(doc, title)
    if not found:
        raise AgentError(f'No code block titled {title!r} in the note')
    if len(found) > 1:
        raise AgentError(f'{len(found)} code blocks are titled {title!r} in the note')
    block = found[0]
    if text:
        block['content'] = [{'type': 'text', 'text': text}]
    else:
        block.pop('content', None)
    return doc


def with_appended(doc, blocks):
    """doc's blocks with blocks after them, in place of the empty line a
    note ends with."""
    content = list((doc or {}).get('content') or [])
    if content and content[-1] == {'type': 'paragraph'}:
        content.pop()
    return content + blocks


def with_inserted(doc, blocks, line, after=True):
    """doc's blocks with blocks put after, or before, the one block that
    starts with the line of Markdown line: a heading, a paragraph, a list's
    first item."""
    line = (line or '').strip()
    if not line:
        raise AgentError('Give the line to insert after or before')
    content = list((doc or {}).get('content') or [])

    def first_line(block):
        return to_markdown([block], lambda attrs: image_markdown(attrs, IMAGES_DIR),
                           heads=True).split('\n')[0].strip()
    found = [i for i, block in enumerate(content) if first_line(block) == line]
    if not found:
        inside = to_markdown(content, lambda attrs: image_markdown(attrs, IMAGES_DIR), heads=True)
        if any(text.strip() == line for text in inside.split('\n')):
            raise AgentError('That line is inside a list, a quote, an expand, or a table: insert goes '
                             'between the blocks of a note. Put it in with `ynote replace`: make that '
                             'line, and the new one after it, the text (`- a` made `- a` and `- new`)')
        raise AgentError('No block of the note starts with that line: read it again (ynote read)')
    if len(found) > 1:
        raise AgentError(f'{len(found)} blocks of the note start with that line: give another')
    at = found[0] + (1 if after else 0)
    return content[:at] + blocks + content[at:]


def replaced(markdown, old, new, every=False):
    """markdown with old, which it holds exactly once, or at every place
    when every, made new."""
    if not old:
        raise AgentError('Give the text to replace')
    count = markdown.count(old)
    if count == 0:
        raise AgentError('The note does not hold that text: read it again (ynote read)')
    if every:
        return markdown.replace(old, new)
    if count > 1:
        raise AgentError(f'The note holds that text {count} times: give more of it, '
                         'so it is there once')
    return markdown.replace(old, new)


# --- the service ------------------------------------------------------------

class Agent:
    """The D-Bus object the `ynote` commands call, on the app's own name."""

    def __init__(self, app):
        self.app = app
        self._waiting = {}   # an edit sent to a page: its id, and its answer
        self._more = {}      # `current`, asking note after note: its id, the notes left, the first answer
        self._last_made = None   # the note a command made last
        self._replies = {}       # a note waited on for the user's reply, by its id: the request's id
        self._next_id = 0
        self._caller = None      # the connection and the name of whoever calls, while a request is handled

    def register(self, connection):
        info = Gio.DBusNodeInfo.new_for_xml(INTERFACE_XML).interfaces[0]
        # register_object() is deprecated in PyGObject 3.52, which has the
        # other; 3.42 (Ubuntu 22.04) has only it.
        register = getattr(connection, 'register_object_with_closures2', None) \
            or connection.register_object
        register(OBJECT_PATH, info, self._on_call, None, None)

    def _on_call(self, connection, sender, _path, _interface, _method, params, invocation):
        def answer(reply):
            invocation.return_value(GLib.Variant('(s)', (json.dumps(reply),)))
        try:
            request = json.loads(params.unpack()[0])
            self._caller = (connection, sender)
            reply = self.handle(request, answer)
        except AgentError as e:
            reply = {'error': str(e)}
        except Exception as e:  # noqa: BLE001 - the caller learns of it
            print(f'ynote: a request failed: {e!r}', file=sys.stderr)
            reply = {'error': f'Ynote could not do it: {e}'}
        if reply is not None:
            answer(reply)

    # --- requests ---------------------------------------------------------

    def handle(self, request, answer):
        """The reply to a request, or None when answer(reply) is called once
        the note has made the change."""
        command = request.get('command')
        if command not in COMMANDS:
            raise AgentError(f'Unknown command {command!r}')
        return getattr(self, '_' + command)(request, answer)

    def _notes(self, _request, _answer):
        notes = []
        for w in self.app.notes.values():
            first = next((line.strip() for line in doc_text(w._doc).split('\n') if line.strip()), '')
            notes.append({'id': w.note_id, 'title': w.title,
                          'state': self._state(w), 'first_line': first[:FIRST_LINE_CHARS]})
        return {'notes': notes}

    def _read(self, request, _answer):
        return {'markdown': note_markdown(self._note(request)._doc)}

    def _find(self, request, _answer):
        query = (request.get('text') or '').lower()
        if not query:
            raise AgentError('Give the text to find')
        matches = []
        for w in self.app.notes.values():
            for line in note_markdown(w._doc).split('\n'):
                if query in line.lower():
                    matches.append({'id': w.note_id, 'title': w.title, 'line': line})
        return {'matches': matches}

    def _new(self, request, answer):
        size = self._size(request) or AGENT_NOTE_SIZE
        beside = self._beside(request)
        if beside is None:
            # Beside the note made last, if it is on screen, else the one the
            # user used last: notes made one after another line up, not pile.
            last = self._last_made
            shown = self.app._notes_by_recency()
            beside = last if last is not None and last in shown else (shown[0] if shown else None)
        w = self.app.new_note(near=beside, take_focus=False, size=size)
        self._last_made = w
        w.rename(request.get('title') or '')
        if request.get('at') is not None or request.get('snap') or request.get('screen') is not None:
            self._arrange(w, request, placed=True)
        if not (request.get('markdown') or '').strip():
            return {'id': w.note_id}
        blocks = markdown_blocks(request['markdown'], request.get('cwd'), w._copy_image)
        return self._edit(w, blocks, answer, reply={'id': w.note_id}, fresh=True)

    def _write(self, request, answer):
        w = self._editable(request)
        blocks = markdown_blocks(request.get('markdown') or '', request.get('cwd'), w._copy_image)
        return self._edit(w, blocks, answer, kept=self._kept(w, request))

    def _append(self, request, answer):
        w = self._editable(request)
        blocks = markdown_blocks(request.get('markdown') or '', request.get('cwd'), w._copy_image)
        return self._edit(w, with_appended(w._doc, blocks), answer)

    def _replace(self, request, answer):
        w = self._editable(request)
        new = replaced(note_markdown(w._doc), request.get('old') or '', request.get('new') or '',
                       every=bool(request.get('all')))
        blocks = markdown_blocks(new, request.get('cwd'), w._copy_image)
        return self._edit(w, blocks, answer, kept=self._kept(w, request))

    def _insert(self, request, answer):
        w = self._editable(request)
        after = request.get('after') is not None
        # The line break that ends the input is not an empty line of its own.
        markdown = (request.get('markdown') or '').removesuffix('\n')
        blocks = markdown_blocks(markdown, request.get('cwd'), w._copy_image, end=False)
        content = with_inserted(w._doc, blocks, request['after'] if after else request.get('before'),
                                after)
        return self._edit(w, content, answer)

    def _code(self, request, answer):
        w = self._editable(request)
        doc = with_code(w._doc, request.get('title') or '', request.get('text') or '')
        return self._edit(w, doc['content'], answer)

    def _rename(self, request, _answer):
        self._note(request).rename(request.get('title') or '')
        return {}

    def _hide(self, request, _answer):
        w = self._note(request)
        if w.get_visible():
            w.hide_note()
        return {}

    def _show(self, request, _answer):
        w = self._note(request)
        if w.archived:
            self.app.unarchive_note(w.note_id)
        self.app.show_note(w.note_id, take_focus=False)
        return {}

    def _archive(self, request, _answer):
        w = self._note(request)
        if w.get_visible():
            w.hide_note()
        self.app.archive_note(w.note_id)
        return {}

    def _delete(self, request, _answer):
        """Delete a note, for good: its text and images go, and nothing brings
        them back."""
        self.app.delete_note(self._note(request).note_id)
        return {}

    def _info(self, request, _answer):
        return self._about(self._note(request))

    def _about(self, w):
        x, y, width, height = w.rect()
        return {'id': w.note_id, 'title': w.title, 'state': self._state(w), 'pinned': w._on_top,
                'collapsed': w._collapsed, 'color': w._color, 'font_size': w._font_size,
                'x': x, 'y': y, 'width': width, 'height': height, 'work_area': list(w.work_area() or []),
                'screen': next((n for n, s in enumerate(self.app.screens(), 1) if s['area'] == tuple(w.work_area() or ())), None)}

    def _set(self, request, answer):
        """How a note looks, as the note's own menu and keys set it: pinned
        on top, collapsed to its title bar, its color, its text size."""
        from .web_note_window import MAX_FONT_SIZE, MIN_FONT_SIZE   # not for the command's own start
        w = self._note(request)
        color, size = request.get('color'), request.get('font_size')
        self._size(request)
        if any(request.get(key) is not None for key in ('size', 'at', 'snap', 'beside', 'screen')) \
                and not w.get_visible():
            raise AgentError('Show the note first: only a note on screen has a place')
        if color is not None and color not in PALETTE:
            raise AgentError(f'No color {color!r}: one of {", ".join(PALETTE)}')
        if size is not None and not MIN_FONT_SIZE <= size <= MAX_FONT_SIZE:
            raise AgentError(f'The text size is {MIN_FONT_SIZE} to {MAX_FONT_SIZE}')
        if request.get('collapsed') is not None and not w.get_visible():
            raise AgentError('Show the note first: only a note on screen collapses')
        if request.get('pinned') is not None:
            w.set_pinned(request['pinned'])
        if request.get('collapsed') is not None:
            w.set_collapsed(request['collapsed'])
            if w._collapsed != request['collapsed']:
                raise AgentError('A maximized note does not collapse')
        if color is not None:
            w.set_color(color)
        if size is not None:
            w.set_font_size(size)
        target = self._arrange(w, request)
        if target is None:
            return self._about(w)
        # The reply says where the note is, once it is there: read at once,
        # it would give the place it was moved from.
        self._after_placed(w, target, answer)
        return None

    def _after_placed(self, w, target, answer):
        """Answer with how the note is once it is at target, (x, y, width,
        height), or, if the window manager puts it elsewhere, once
        PLACE_TIMEOUT_MS is up."""
        waited = [0]

        def look():
            waited[0] += PLACE_POLL_MS
            if tuple(w.rect()) == tuple(target) or waited[0] >= PLACE_TIMEOUT_MS:
                answer(self._about(w))
                return False
            return True
        if not look():
            return
        GLib.timeout_add(PLACE_POLL_MS, look)

    @staticmethod
    def _size(request):
        """The width and height a request gives, checked, or None."""
        size = request.get('size')
        if size is None:
            return None
        if any(side < least for side, least in zip(size, MIN_NOTE_SIZE)):
            raise AgentError(f'A note is at least {MIN_NOTE_SIZE[0]} wide and {MIN_NOTE_SIZE[1]} high')
        return tuple(size)

    def _beside(self, request, own=None):
        """The note a request puts the note, own, beside, or None."""
        if request.get('beside') is None:
            return None
        other = self._note(dict(request, note=request['beside']))
        if not other.get_visible():
            raise AgentError('Show the note to put it beside first')
        if other is own:
            raise AgentError('A note is not put beside itself')
        return other

    def _screen(self, request):
        """The work area of the screen a request names, or None."""
        number = request.get('screen')
        if number is None:
            return None
        screens = self.app.screens()
        if not 1 <= number <= len(screens):
            raise AgentError(f'No screen {number}: `ynote screens` lists them')
        return screens[number - 1]['area']

    def _screens(self, _request, _answer):
        return {'screens': [dict(zip(('x', 'y', 'width', 'height'), s['area']), n=n, name=s['name'],
                                 primary=s['primary'])
                            for n, s in enumerate(self.app.screens(), 1)]}

    def _arrange(self, w, request, placed=False):
        """Put the note where the request says: a screen, and a column or a
        corner of it, as the arrows with Alt, a place, or beside another
        note; size it, kept wholly on screen. placed: the note already is
        beside one."""
        areas = self.app._work_areas()[0]
        size, at, snap = self._size(request), request.get('at'), request.get('snap')
        area = self._screen(request)
        beside = self._beside(request, w)
        if not (size or at or snap or area or beside):
            return None
        if w.is_maximized():
            raise AgentError('A maximized note keeps its place: restore it first')
        x, y, width, height = w.rect()
        if size:
            if w._collapsed and not placed:
                raise AgentError('Expand the note first: a collapsed note has no height to set')
            width, height = size
        if snap:
            x, y, width, height = snap_in(SNAPS[snap], (x, y, width, height), area or w.work_area())
        elif beside is not None:
            x, y = place_beside(beside.rect(), (width, height), areas)
        elif area is not None:
            # At is from the screen's top left, as with a screen; else centered on it.
            ax, ay, aw, ah = area
            x, y = (ax + at[0], ay + at[1]) if at else (ax + (aw - width) // 2, ay + (ah - height) // 2)
        elif at:
            x, y = at
        if areas:
            x, y, width, height = fit_in((x, y, width, height), areas)
        if not placed or at or snap or area:
            w.put(x, y, width, height)
            return x, y, width, height
        return None

    def _current(self, request, answer):
        """What is selected, in the note last in use that has a selection,
        or else the line the caret is in, in the note last in use: what
        "this" and "this note" are to the user, whose keys are in another
        window as the agent is asked. A selection stays in its note when
        another note is clicked, so it is looked for in every note."""
        shown = self.app._notes_by_recency()
        if not shown:
            raise AgentError('No note is on screen')
        ready = [w for w in shown if w._ready]
        if not ready or ready[0] is not shown[0]:
            return self._about(shown[0])
        self._ask_selection(answer, ready, None)
        return None

    def _ask_selection(self, answer, notes, last_used):
        """Ask the first of notes what it has selected; `selected()` goes on
        to the rest while it has none, and last_used is the answer of the
        note last in use, given when no note has a selection."""
        w = notes[0]
        edit_id = self._pending(answer, self._about(w))
        self._more[edit_id] = (notes[1:], last_used)
        w.agent_selection(edit_id)

    def _select(self, request, answer):
        """Point at a place in a note: lit and scrolled to, without the
        focus, so what the user types stays where it is. Without text, or
        with clear, the pointing ends."""
        w = self._note(request)
        if not w.get_visible():
            raise AgentError('Show the note first: only a note on screen can be pointed at')
        if not request.get('clear') and not request.get('text'):
            raise AgentError('Say what to point at, or --clear')
        if request.get('to') and not request.get('text'):
            raise AgentError('--to goes with the text it ends')
        if not w._ready:
            raise AgentError('The note is not ready yet: try again')
        edit_id = self._pending(answer, {'id': w.note_id})
        w.agent_point(edit_id, {key: request.get(key) for key in ('text', 'to', 'nth', 'clear')})
        return None

    def pointed(self, edit_id, message):
        """The page pointed, or said why it could not."""
        waiting = self._waiting.pop(edit_id, None)
        if waiting is None:
            return
        answer, timer, reply = waiting
        self._stop(timer)
        error = message.get('error')
        if error == 'not-found':
            answer({'error': 'That text is not in the note: it is matched as the note shows it, '
                             'without Markdown marks such as ** or `, within one line'})
        elif error == 'many':
            answer({'error': f"That text is in {message.get('count')} places: say which with --nth N "
                             '(from 1, top down), or give more of it'})
        elif error == 'no-end':
            answer({'error': 'The --to text is not after the start'})
        elif error:
            answer({'error': 'The note could not point there'})
        else:
            answer(dict(reply, ok=True))

    def _wait(self, request, answer):
        """Wait for the user's reply in a note: a box below its text, shown
        while waiting, takes what they write, and what they selected in the
        note before; a choice they press sends at once, with what they wrote.
        The note is expanded and made tall enough to show the box, and does
        not take the focus."""
        w = self._note(request)
        if not w.get_visible():
            raise AgentError('Show the note first: only a note on screen can be answered in')
        if w.note_id in self._replies:
            raise AgentError('That note waits for a reply already')
        if not w._ready:
            raise AgentError('The note is not ready yet: try again')
        seconds = request.get('timeout')
        if seconds is not None and seconds < 1:
            raise AgentError('--timeout is 1 second or more')
        choices = [choice.strip() for choice in request.get('choices') or []]
        if len(choices) > WAIT_MAX_CHOICES or any(not 0 < len(c) <= WAIT_CHOICE_LENGTH for c in choices) \
                or len(set(choices)) != len(choices):
            raise AgentError(f'--choices are up to {WAIT_MAX_CHOICES} different words, each up to '
                             f'{WAIT_CHOICE_LENGTH} characters')
        if w._collapsed:
            w.set_collapsed(False)
        x, y, width, height = w.rect()
        least = WAIT_HEIGHT + (WAIT_CHOICES_HEIGHT if choices else 0)
        if height < least and not w.is_maximized():
            areas = self.app._work_areas()[0]
            rect = (x, y, width, least)
            w.put(*(fit_in(rect, areas) if areas else rect))

        def gave_up():
            self._replies.pop(w.note_id, None)
            w.agent_end_wait()
        connection, caller = self._caller
        watch = []

        def told(reply):
            if watch:
                Gio.bus_unwatch_name(watch[0])
            answer(reply)

        def gone(*_):
            # Whoever waits is gone, as its command was stopped: nobody is left
            # to hear the reply, so the box goes.
            if edit_id in self._waiting:
                self._stop(self._waiting.pop(edit_id)[1])
                gave_up()
                GLib.idle_add(Gio.bus_unwatch_name, watch[0])
        edit_id = self._pending(told, {'id': w.note_id}, seconds * 1000 if seconds else None, gave_up,
                                f'The user did not reply within {seconds} seconds')
        self._replies[w.note_id] = edit_id
        watch.append(Gio.bus_watch_name_on_connection(connection, caller, Gio.BusNameWatcherFlags.NONE,
                                                      lambda *_: None, gone))
        w.agent_wait(edit_id, request.get('ask') or '', choices)
        return None

    def replied(self, edit_id, message):
        """The user replied in the note: what they wrote, what they had
        selected, and how the note changed since the wait began."""
        waiting = self._waiting.pop(edit_id, None)
        if waiting is None:
            return
        answer, timer, reply = waiting
        self._stop(timer)
        self._replies.pop(reply.get('id'), None)
        quote = message.get('quote')
        answer(dict(reply, text=message.get('text') or '', choice=message.get('choice') or None,
                    quote=self._markdown(quote.get('content') or []) if quote else None,
                    changes=note_changes(self._markdown((message.get('before') or {}).get('content') or []),
                                         self._markdown((message.get('after') or {}).get('content') or []))))

    def note_left(self, w, how):
        """The note was hidden or deleted: a wait for its reply ends, and its
        reply box goes."""
        edit_id = self._replies.pop(w.note_id, None)
        waiting = self._waiting.pop(edit_id, None) if edit_id is not None else None
        if waiting is not None:
            w.agent_end_wait()
            self._stop(waiting[1])
            waiting[0]({'error': f'The user {how} the note instead of replying'})

    @staticmethod
    def _markdown(nodes):
        return to_markdown(blocks_of(nodes), lambda attrs: image_markdown(attrs, IMAGES_DIR),
                           heads=True).rstrip('\n')

    def selected(self, edit_id, fragment, caret):
        """The page told what is selected in it, or the line at the caret."""
        waiting = self._waiting.pop(edit_id, None)
        if waiting is None:
            return
        answer, timer, reply = waiting
        self._stop(timer)
        nodes = blocks_of((fragment or {}).get('content') or [])
        markdown = to_markdown(nodes, lambda attrs: image_markdown(attrs, IMAGES_DIR),
                               heads=True).rstrip('\n')
        found = dict(reply, selection=markdown, caret=bool(caret))
        rest, last_used = self._more.pop(edit_id, ([], None))
        if last_used is None:
            last_used = found          # the first note asked is the one last in use
        if not caret:
            answer(found)
        elif rest:
            self._ask_selection(answer, rest, last_used)
        else:
            answer(last_used)

    # --- notes ------------------------------------------------------------

    @staticmethod
    def _state(w):
        if w.get_visible():
            return 'shown'
        return 'archived' if w.archived else 'hidden'

    def _note(self, request):
        """The note a request names, by its id or its title."""
        name = (request.get('note') or '').strip()
        if name in self.app.notes:
            return self.app.notes[name]
        found = [w for w in self.app.notes.values()
                 if (w.title or UNTITLED_LABEL) == name]
        if not found:
            raise AgentError(f'No note titled {name!r}: `ynote notes` lists them')
        if len(found) > 1:
            raise AgentError(f'{len(found)} notes are titled {name!r}: name one by its id '
                             '(`ynote notes`)')
        return found[0]

    def _editable(self, request):
        w = self._note(request)
        if w._locked:
            raise AgentError('This note is kept as it was saved, unchanged: '
                             'this Ynote cannot edit it')
        return w

    @staticmethod
    def _kept(w, request):
        """The note as its Markdown reads back. An edit through Markdown
        needs it to be the note: what the Markdown did not keep would be
        lost elsewhere in it."""
        return {'type': 'doc', 'content': markdown_blocks(note_markdown(w._doc), request.get('cwd'))}

    def _edit(self, w, blocks, answer, reply=None, kept=None, fresh=False):
        """Make the note's content blocks, in its page, which first checks
        that the note still holds what they were made from, and holds kept,
        when given. A fresh note, just made, is not checked. Answered once
        the page has made it."""
        doc = {'type': 'doc', 'content': blocks}
        if not w._ready:
            if not fresh:
                raise AgentError('The note is still loading: try again in a moment')
            # The page, still loading, loads the content as it is then.
            w._doc = doc
            w._queue_save()
            return reply or {}
        edit_id = self._pending(answer, reply)
        w.agent_edit(edit_id, doc, None if fresh else w._doc, kept)
        return None

    @staticmethod
    def _stop(timer):
        if timer is not None:
            GLib.source_remove(timer)

    def _pending(self, answer, reply, timeout=EDIT_TIMEOUT_MS, gave_up=None,
                 silence='The note did not answer'):
        """The id of a request sent to a page, which answers it by that id
        within timeout (milliseconds; none is no limit), else is told not to
        have, as silence says; gave_up() is called then."""
        self._next_id += 1
        edit_id = self._next_id

        def timed_out():
            if self._waiting.pop(edit_id, None):
                if gave_up:
                    gave_up()
                answer({'error': silence})
            return False
        timer = GLib.timeout_add(timeout, timed_out) if timeout is not None else None
        self._waiting[edit_id] = (answer, timer, reply or {})
        return edit_id

    def edited(self, edit_id, error):
        """The page made the edit edit_id, or could not (error)."""
        waiting = self._waiting.pop(edit_id, None)
        if waiting is None:
            return
        answer, timer, reply = waiting
        self._stop(timer)
        if error == 'changed':
            answer({'error': 'The note was changed meanwhile: read it again, and try again'})
        elif error == 'not-kept':
            answer({'error': 'The note holds what its Markdown does not keep, which a change '
                             'through its Markdown would lose: nothing was changed. `ynote code` '
                             'and `ynote append` can still change it'})
        elif error:
            answer({'error': f'The note could not take it: {error}'})
        else:
            answer(reply)
