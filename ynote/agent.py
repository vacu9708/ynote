"""What the `ynote` commands (cli.py) ask of the running Ynote, as an AI
agent such as Claude Code asks it: read the notes, and change them as a
person does in the note. Nothing here deletes a note.

The commands reach the app over D-Bus, one JSON request in and one JSON
reply out, so a change goes through the open note: a file written beside
it would be saved over by the app. A change is made in the note's page as
one step to undo, changing only what differs (note.js, agentEdit()).

A note is read and written as Markdown, as `ynote read` gives it:
its code blocks' titles in the fences, its images as paths to their files.
"""
import json
import os
import sys

from gi.repository import Gio, GLib

from .config import APP_ID, IMAGES_DIR, UNTITLED_LABEL
from .convert import doc_text
from .files import file_uri, is_image, path_of
from .markdown import from_markdown, image_markdown, to_markdown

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
# What a request can ask: each is a method _<command> of Agent.
COMMANDS = ('notes', 'read', 'find', 'new', 'write', 'append', 'replace', 'code',
            'rename', 'hide', 'show')
# How much of a note's first line `ynote notes` shows.
FIRST_LINE_CHARS = 80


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


def markdown_blocks(markdown, cwd=None, copy_image=None):
    """The blocks of a note holding Markdown: each image read from the file
    it names, copied in by copy_image(path), which gives its name in the
    images folder, unless it is in that folder already; each link to a path
    made a link to that file or folder."""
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
    blocks = from_markdown(markdown, image)
    linked(blocks)
    # A note ends with a line to type on, as one pasted in does.
    if not blocks or blocks[-1].get('type') != 'paragraph':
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


def replaced(markdown, old, new):
    """markdown with old, which it holds exactly once, made new."""
    if not old:
        raise AgentError('Give the text to replace')
    count = markdown.count(old)
    if count == 0:
        raise AgentError('The note does not hold that text: read it again (ynote read)')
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
        self._next_id = 0

    def register(self, connection):
        info = Gio.DBusNodeInfo.new_for_xml(INTERFACE_XML).interfaces[0]
        # register_object() is deprecated in PyGObject 3.52, which has the
        # other; 3.42 (Ubuntu 22.04) has only it.
        register = getattr(connection, 'register_object_with_closures2', None) \
            or connection.register_object
        register(OBJECT_PATH, info, self._on_call, None, None)

    def _on_call(self, _connection, _sender, _path, _interface, _method, params, invocation):
        def answer(reply):
            invocation.return_value(GLib.Variant('(s)', (json.dumps(reply),)))
        try:
            request = json.loads(params.unpack()[0])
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
        w = self.app.new_note(take_focus=False)
        w.rename(request.get('title') or '')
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
        new = replaced(note_markdown(w._doc), request.get('old') or '', request.get('new') or '')
        blocks = markdown_blocks(new, request.get('cwd'), w._copy_image)
        return self._edit(w, blocks, answer, kept=self._kept(w, request))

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
        self.app.show_note(self._note(request).note_id, take_focus=False)
        return {}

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
        self._next_id += 1
        edit_id = self._next_id

        def timed_out():
            if self._waiting.pop(edit_id, None):
                answer({'error': 'The note did not answer'})
            return False
        timer = GLib.timeout_add(EDIT_TIMEOUT_MS, timed_out)
        self._waiting[edit_id] = (answer, timer, reply or {})
        w.agent_edit(edit_id, doc, None if fresh else w._doc, kept)
        return None

    def edited(self, edit_id, error):
        """The page made the edit edit_id, or could not (error)."""
        waiting = self._waiting.pop(edit_id, None)
        if waiting is None:
            return
        answer, timer, reply = waiting
        GLib.source_remove(timer)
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
