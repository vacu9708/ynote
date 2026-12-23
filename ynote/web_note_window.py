"""A note: a frameless GTK window holding a web view, in which
web/src draws the whole note, its bars and its ProseMirror editor.

The window does what only the window can: where it is, its size, staying on
top, hiding, snapping with Alt and the arrows. The page asks for those by
messages (see _on_message()), and the window tells the page how the note
looks through window.ynote (see web/src/note.js). Its menus are shown by
the popup window (web_popup.py). For now this window is used only when
YNOTE_WEB is set (see config.WEB).
"""
import datetime
import os
import shutil
import subprocess
import sys
import time
import uuid

import gi
gi.require_version('Gtk', '3.0')
gi.require_version('Gdk', '3.0')
gi.require_version('WebKit2', '4.1')
from gi.repository import Gdk, Gio, GLib, GObject, Gtk, WebKit2

from . import __version__, dialogs, run, wslg
from .wslg import WSLG
from .dialogs import file_dialog
from .config import CONF_DIR, FORMAT, IMAGES_DIR, SETTINGS_FILE, UNTITLED_LABEL, display_path
from .files import display_name, file_uri, files_slice, is_image, path_of
from .images import doc_image_files
from .storage import load_json, save_json
from .convert import doc_format, doc_text, linkify, migrate, note_doc, well_formed
from .search import find_matches
from .models import DEFAULT_NOTE, normalize_note_data
from .snap import snap_rect
from .styles import PALETTE
from .web_popup import popup
from .web_view import call_js, new_web_view, page_fades, page_uri, run_js, unhandled
from .convert import blocks_of, state_of
from .markdown import from_markdown, is_all_code, to_markdown, to_plain
from .notelinks import PREFIX, note_id

PAGE_URI = page_uri('note.html')
IMAGES_URI = GLib.filename_to_uri(IMAGES_DIR, None) + '/'

# Where the whole window fades, its title bar too (page_fades()), it fades
# no further than this, or a note at 0% could not be found.
MIN_WINDOW_OPACITY = 0.2
# A window still clear this long after it was made shows anyway, drawn or
# not, so a page that never says it was drawn cannot leave its note unseen.
PAINT_TIMEOUT_MS = 3000
# Under WSLg, how long the first notch of the wheel waits for the next, which
# tells its way: notches of one gesture come about 300 ms apart.
FIRST_NOTCH_MS = 600

# As tall as the page's title bar (--bar-h in note.css): a collapsed note.
TITLE_BAR_HEIGHT = wslg.px(34)
# The smallest a note is resized to: room for the title bar's buttons and a
# title, and for a few lines between the bars.
MIN_WIDTH = wslg.px(180)
MIN_HEIGHT = wslg.px(120)


# The page's resize edges, by the names it sends.
EDGES = {
    'n': Gdk.WindowEdge.NORTH, 's': Gdk.WindowEdge.SOUTH,
    'e': Gdk.WindowEdge.EAST, 'w': Gdk.WindowEdge.WEST,
    'ne': Gdk.WindowEdge.NORTH_EAST, 'nw': Gdk.WindowEdge.NORTH_WEST,
    'se': Gdk.WindowEdge.SOUTH_EAST, 'sw': Gdk.WindowEdge.SOUTH_WEST,
}

SNAP_KEYS = {
    Gdk.KEY_Left: 'left', Gdk.KEY_Right: 'right',
    Gdk.KEY_Up: 'up', Gdk.KEY_Down: 'down',
}

# Find's toggles: match case, regular expression, and All notes.
FIND_OPTIONS = ('caseSensitive', 'regex', 'all')


def find_options():
    settings = load_json(SETTINGS_FILE)
    found = settings.get('find') if isinstance(settings, dict) else None
    return {k: bool(found.get(k)) for k in FIND_OPTIONS} if isinstance(found, dict) else {}


def save_find_options(options):
    save_setting('find', options)


def save_setting(key, value):
    settings = load_json(SETTINGS_FILE)
    if not isinstance(settings, dict):
        settings = {}
    settings[key] = value
    try:
        save_json(settings, SETTINGS_FILE)
    except OSError as e:
        print(f'ynote: could not save settings: {e}', file=sys.stderr)


def toolbar_shown():
    """Whether every note shows its bottom bar of tools, which a user of the
    keys and Markdown may hide: it does, unless Toolbar was turned off."""
    settings = load_json(SETTINGS_FILE)
    return not isinstance(settings, dict) or settings.get('toolbar', True) is not False


EMOJI_RECENT = 24


def emoji_recent():
    settings = load_json(SETTINGS_FILE)
    found = settings.get('emoji_recent') if isinstance(settings, dict) else None
    return [e for e in found if isinstance(e, str)][:EMOJI_RECENT] if isinstance(found, list) else []


def add_recent_emoji(emoji):
    """Put emoji first among the recent ones, kept in settings.json."""
    recent = emoji_recent()
    if emoji:
        recent = ([emoji] + [e for e in recent if e != emoji])[:EMOJI_RECENT]
        settings = load_json(SETTINGS_FILE)
        if not isinstance(settings, dict):
            settings = {}
        settings['emoji_recent'] = recent
        try:
            save_json(settings, SETTINGS_FILE)
        except OSError as e:
            print(f'ynote: could not save settings: {e}', file=sys.stderr)
    return recent


# The font sizes a note takes, as the note menu's (web/src/menus.js).
MIN_FONT_SIZE, MAX_FONT_SIZE = 8, 32

# A link opened again sooner than this (seconds) is a click that came twice.
CLICK_AGAIN_AFTER = 1.0


def _ctrl_only(event):
    mods = event.state & Gtk.accelerator_get_default_mod_mask()
    return mods == Gdk.ModifierType.CONTROL_MASK


def _alt_only(event):
    mods = event.state & Gtk.accelerator_get_default_mod_mask()
    return mods == Gdk.ModifierType.MOD1_MASK


def _no_amount(event):
    """A smooth scroll of 0, as GTK gives the first after the pointer comes
    into a window (PostItApp.scroll_amount())."""
    if event.direction != Gdk.ScrollDirection.SMOOTH:
        return False
    _ok, dx, dy = event.get_scroll_deltas()
    return dx == 0 and dy == 0



def copied_blocks(fragment):
    """The blocks a copied fragment holds. A selection ending at a line's
    start, or starting at one's end, holds that line, empty: it is not
    copied."""
    nodes = blocks_of(fragment.get('content') or [])
    for end, at in (('openEnd', -1), ('openStart', 0)):
        if (fragment.get(end) and len(nodes) > 1 and nodes[at].get('type') in ('paragraph', 'heading')
                and not nodes[at].get('content')):
            nodes.pop(at)
    return nodes


def lone_image(fragment):
    """The file of the one image a copied fragment holds, with no text
    beside it, so other apps get the picture; else None."""
    found = []

    def walk(nodes):
        for node in nodes or []:
            if node.get('type') == 'image':
                found.append(node)
            elif node.get('type') == 'text' and node.get('text', '').strip():
                found.append(None)
            walk(node.get('content'))
    walk(fragment.get('content'))
    if len(found) != 1 or found[0] is None:
        return None
    path = os.path.join(IMAGES_DIR, os.path.basename((found[0].get('attrs') or {}).get('file', '')))
    return path if os.path.isfile(path) else None

# WSLg: Weston's window manager draws no frame, yet maximizes as if there were one.

# Weston has no "always on top", but each note is a Windows window there, and
# Windows can be asked: the window whose title is the note's, set topmost.
TOPMOST_SCRIPT = r'''
Add-Type @"
using System;using System.Text;using System.Runtime.InteropServices;
public class YT{
 public delegate bool P(IntPtr h,IntPtr l);
 [DllImport("user32")]public static extern bool EnumWindows(P p,IntPtr l);
 [DllImport("user32")]public static extern int GetWindowText(IntPtr h,StringBuilder s,int n);
 [DllImport("user32")]public static extern int GetClassName(IntPtr h,StringBuilder s,int n);
 [DllImport("user32")]public static extern bool SetWindowPos(IntPtr h,IntPtr a,int x,int y,int cx,int cy,uint f);
 public static void Set(string end,bool on){EnumWindows((h,x)=>{var c=new StringBuilder(64);GetClassName(h,c,64);if(c.ToString()!="RAIL_WINDOW")return true;var t=new StringBuilder(512);GetWindowText(h,t,512);if(t.ToString().EndsWith(end))SetWindowPos(h,(IntPtr)(on?-1:-2),0,0,0,0,0x13);return true;},IntPtr.Zero);}
}
"@
[YT]::Set($env:YNOTE_WIN_TITLE + ' (' + $env:WSL_DISTRO_NAME + ')', $env:YNOTE_WIN_TOP -eq '1')
'''


# Win+Down on a note Win+Up maximized: Windows does not know the note is
# maximized (_app_maximize()), so it minimizes it, and WSLg tells the note
# nothing of it. This watches the note's window for that, restores it, and
# says "restore" on its output; it ends when its input does.
MINIMIZE_SCRIPT = r'''
Add-Type @"
using System;using System.Text;using System.Runtime.InteropServices;
public class YM{
 public delegate bool P(IntPtr h,IntPtr l);
 [DllImport("user32")]public static extern bool EnumWindows(P p,IntPtr l);
 [DllImport("user32")]public static extern int GetWindowText(IntPtr h,StringBuilder s,int n);
 [DllImport("user32")]public static extern int GetClassName(IntPtr h,StringBuilder s,int n);
 [DllImport("user32")]public static extern bool IsIconic(IntPtr h);
 [DllImport("user32")]public static extern bool ShowWindow(IntPtr h,int c);
 public static bool Restore(string end){bool did=false;EnumWindows((h,x)=>{var c=new StringBuilder(64);GetClassName(h,c,64);if(c.ToString()!="RAIL_WINDOW")return true;var t=new StringBuilder(512);GetWindowText(h,t,512);if(t.ToString().EndsWith(end)&&IsIconic(h)){ShowWindow(h,9);did=true;}return true;},IntPtr.Zero);return did;}
}
"@
$end = $env:YNOTE_WIN_TITLE + ' (' + $env:WSL_DISTRO_NAME + ')'
$in = [Console]::OpenStandardInput()
$buf = New-Object byte[] 1
$read = $in.ReadAsync($buf, 0, 1)
while (-not $read.IsCompleted) {
  if ([YM]::Restore($end)) { [Console]::Out.WriteLine('restore'); [Console]::Out.Flush() }
  Start-Sleep -Milliseconds 150
}
'''


class WebNoteWindow(Gtk.ApplicationWindow):
    def __init__(self, app, data: dict):
        super().__init__(application=app)
        self.app = app
        # The note as it was saved: what this Ynote does not know of it, as
        # fields a newer one added, is saved again as it was (to_dict()).
        self._saved = dict(data)
        data = normalize_note_data(data)
        self.note_id = data['id']
        self.title = data['title']
        self.sort_order = data['sort_order']
        self.archived = data['archived']
        self._on_top = data['on_top']
        self._font_size = data['font_size']
        self._color = data['color']
        self._opacity = data['opacity']
        self._solid_in_use = data['solid_in_use']
        self._body_opacity = 1.0
        self._hovered = False
        self._collapsed = data['collapsed']
        self._expanded_height = data['h']
        self._normal_geometry = None
        self._app_maximized = False
        self._wm_maximized = False
        self._watcher = None
        self._seen_geometry = None
        self._first_notch = self._first_notch_id = None
        self._save_id = None
        self._snap_held = []
        self._snap_pending_move = None
        self._press = None
        self._ready = False
        # Whether the page has been drawn. Shown before, the window was black
        # for a moment on a desktop, so it stays clear until then.
        self._painted = False
        # Each wait for the page to be drawn: its number, and its timer.
        self._paint_wait = 0
        self._paint_timer = None
        self._hidden_count = 0
        self._focus_on_load = False
        # The content, as the page last sent it. A note of the old format is
        # converted once, here, and saved in the new form from then on; one
        # of an older format goes through its migrations. Addresses are made
        # links once in a note saved before they were.
        # A note this Ynote cannot read is locked: a newer Ynote's format
        # ('newer'), or a document that is not one or fails to convert, or
        # that the page cannot read (_do_unreadable()) ('unreadable'). It
        # shows read-only with a notice, its document is never changed, and
        # it is saved again as it was; images are then never cleaned up.
        self._locked = None
        fmt = self._saved.get('format', FORMAT if 'doc' in self._saved else 0)
        if not isinstance(fmt, int) or isinstance(fmt, bool) or not 0 <= fmt <= FORMAT:
            self._locked = 'newer'
        doc = self._saved.get('doc')
        if not self._locked:
            try:
                # Ynote 1's, format 0, converted to format 1 by note_doc().
                doc = migrate(doc, fmt) if 'doc' in self._saved else note_doc(data)
                if not well_formed(doc):
                    raise ValueError('not a document')
                doc = linkify(doc)
            except Exception as e:
                print(f'ynote: note {self.note_id!r} could not be read ({e}); kept unchanged',
                      file=sys.stderr)
                self._locked = 'unreadable'
        if self._locked:
            # What search, export, and images read of it: the document when
            # it is shaped as one, else nothing.
            self._page_doc = self._saved.get('doc')
            doc = doc if well_formed(doc) else {'type': 'doc', 'content': []}
            app._keep_all_images = True
        else:
            self._page_doc = doc
        self._doc = doc
        self._seen_images = doc_image_files(self._doc)

        self.set_decorated(False)
        self.set_app_paintable(True)
        screen = self.get_screen()
        visual = screen.get_rgba_visual()
        self._composited = visual is not None and screen.is_composited()
        if self._composited:
            self.set_visual(visual)
        self.set_skip_pager_hint(True)
        self.set_wmclass('ynote', 'Ynote')
        self.set_title(self.title or UNTITLED_LABEL)

        self.view = new_web_view(self._on_message, 'note.html')
        self.view.connect('button-press-event', self._on_press)
        self.view.connect('scroll-event', self._on_scroll)
        self.view.connect('web-process-terminated', self._on_crash)
        # Files dropped from another app become links (_on_drag_drop()).
        self._drop = None
        self.view.connect('drag-drop', self._on_drag_drop)
        self.view.connect('drag-data-received', self._on_drag_data)
        self.add(self.view)

        self.connect('key-press-event', self._on_key_press)
        self.connect('key-release-event', self._on_key_release)
        self.connect('configure-event', self._on_configure)
        self.connect('window-state-event', self._on_window_state)
        self.connect('delete-event', self._on_delete)
        self.connect('focus-in-event', lambda *_: self.app._on_note_focus_in(self))
        self.connect('focus-out-event', self._on_focus_out)
        # Whether the note is in use, for Solid while in use.
        self.add_events(Gdk.EventMask.ENTER_NOTIFY_MASK | Gdk.EventMask.LEAVE_NOTIFY_MASK)
        self.connect('enter-notify-event', self._on_crossing, True)
        self.connect('leave-notify-event', self._on_crossing, False)
        self.connect('notify::is-active', lambda *_: self._apply_opacity())

        # A note saved smaller than it can be used opens at the least size.
        w, h = max(data['w'], MIN_WIDTH), max(data['h'], MIN_HEIGHT)
        self._expanded_height = h
        self.set_default_size(w, TITLE_BAR_HEIGHT if self._collapsed else h)
        self.move(data['x'], data['y'])
        # Where the note shows again after it is hidden: the window manager
        # would place a window shown again anew.
        self._shown_at = (data['x'], data['y'])
        self.connect('show', lambda *_: self.move(*self._shown_at))
        self.connect('map-event', self._on_map)
        if self._collapsed:
            self._lock_size(True, w)
        self.view.show()
        self._await_paint()
        if not data.get('hidden'):
            self.show()
        self.set_keep_above(self._on_top)
        if self._on_top:
            self._windows_topmost(1500)
        self._apply_min_size()
        self._apply_opacity()

    # --- talking to the page ----------------------------------------------

    def _send(self, **props):
        """Tell the page how the note looks now, such as its title."""
        if self._ready:
            call_js(self.view, 'ynote.set', props)

    def _look(self):
        app = self.app
        return {'title': self.title, 'noteId': self.note_id, 'noteTitles': app.note_titles(),
                'pinned': self._on_top,
                'collapsed': self._collapsed, 'fontSize': self._font_size,
                'opacity': self._opacity, 'solidInUse': self._solid_in_use,
                'toolbar': toolbar_shown(),
                'bodyOpacity': self._body_opacity,
                'composited': self._composited,
                'color': self._color, 'maximized': self.is_maximized(),
                'hiddenCount': self._hidden_count,
                'version': __version__, 'notesPath': display_path(CONF_DIR),
                'findOptions': find_options(),
                'emojiRecent': emoji_recent(),
                'autostart': {'available': bool(getattr(app, 'autostart_available', False)),
                              'enabled': bool(getattr(app, 'autostart_available', False)
                                              and app.autostart_enabled())}}

    def _on_message(self, message):
        kind = message.get('type', '')
        handler = getattr(self, '_do_' + kind.replace('-', '_'), None)
        if handler is None:
            unhandled(kind, 'note.html')
            return
        handler(message)

    def _do_ready(self, _message):
        self._ready = True
        call_js(self.view, 'ynote.load', dict(self._look(), doc=self._page_doc if self._locked else self._doc,
                                              locked=self._locked, imagesUrl=IMAGES_URI,
                                              paintWait=self._paint_wait))
        if self._focus_on_load:
            run_js(self.view, 'ynote.focus()')

    def _await_paint(self):
        """Keep the window clear until the page says it is drawn, or until
        PAINT_TIMEOUT_MS, if it never says."""
        if self._composited:
            self._painted = False
            self._paint_wait += 1
            self.set_opacity(0.0)
            if self._paint_timer is not None:
                GLib.source_remove(self._paint_timer)
            self._paint_timer = GLib.timeout_add(PAINT_TIMEOUT_MS, self._paint_timed_out)

    def reveal(self):
        """A note made ahead, hidden (app._make_spare()), about to be shown
        as a new note: clear until the page, shown, is drawn again."""
        self._await_paint()

    def _on_map(self, *_args):
        if self._ready and not self._painted:
            run_js(self.view, f'ynote.shown({self._paint_wait})')
        return False

    def get_position(self):
        """Where the note is, (x, y), as move() takes it: the top left of the
        note itself, its window being undecorated.

        Gtk.Window.get_position() gives the top left of the frame the window
        manager reports. Weston, in WSLg, reports a frame of its own around
        a window with no decorations, so the position read was off from the
        one moved to, by that frame, and a note moved to where it was shifted
        each time."""
        window = self.get_window()
        if window is not None and self.get_visible():
            ok, x, y = window.get_origin()
            if ok:
                return x, y
        return Gtk.ApplicationWindow.get_position(self)

    def place(self, x, y):
        """Move the note, and show it there, as a note hidden is shown
        where it was."""
        self._shown_at = (x, y)
        self.move(x, y)

    def _do_painted(self, message):
        """The page has drawn its note: the window shows it, at its opacity.
        An answer to an earlier wait is too early for this one."""
        if message.get('wait') == self._paint_wait:
            self._show_painted()

    def _paint_timed_out(self):
        self._paint_timer = None
        self._show_painted()
        return False

    def _show_painted(self):
        if self._paint_timer is not None:
            GLib.source_remove(self._paint_timer)
            self._paint_timer = None
        if not self._painted:
            self._painted = True
            self.set_opacity(1.0)
            self._apply_opacity()

    def _do_changed(self, message):
        if self._locked:
            return
        self._doc = message['doc']
        self._seen_images |= doc_image_files(self._doc)
        self._queue_save()

    def _do_unreadable(self, message):
        # The page could not read the document: it is kept as saved.
        if not self._locked:
            print(f"ynote: note {self.note_id!r} could not be read ({message.get('error', '')}); "
                  'kept unchanged', file=sys.stderr)
            self._locked = 'unreadable'
            self.app._keep_all_images = True

    def _do_title(self, message):
        self._set_title(message.get('title', ''))

    def _set_title(self, title):
        # What its links showed: its title, or untitled, its first line.
        old = [self.title, '' if self.title else self.first_text(40) or UNTITLED_LABEL]
        self.title = title.strip()
        self.set_title(self.title or UNTITLED_LABEL)
        self._queue_save()
        self.app._rebuild_indicator_menu()
        self.app.note_renamed(self.note_id, old, self.title or self.first_text(40) or UNTITLED_LABEL)

    def note_renamed(self, href, old, new):
        """The links to a note renamed, with old text as their text, take
        new as their text."""
        if self._ready:
            call_js(self.view, 'ynote.noteRenamed', href, old, new)

    def rename(self, title):
        """Give the note a title, as Rename does."""
        self._set_title(title)
        self._send(title=self.title)

    def agent_edit(self, edit_id, doc, seen, kept):
        """Make the note's content doc, as `ynote` asks (agent.py), if it
        holds seen and kept, when given. The page answers with agent-done."""
        call_js(self.view, 'ynote.agentEdit', edit_id, doc, seen, kept)

    def _do_agent_done(self, message):
        self.app.agent.edited(message.get('id'), message.get('error'))

    def agent_selection(self, request_id):
        """Ask the page what is selected, or the line at the caret, as `ynote
        current` does (agent.py). The page answers with agent-selection."""
        call_js(self.view, 'ynote.agentSelection', request_id)

    def agent_wait(self, request_id, ask, choices=()):
        """Show the reply box below the text, as `ynote wait` waits for the
        user's reply (agent.py); the page answers with agent-reply."""
        call_js(self.view, 'ynote.agentWait', request_id, ask, list(choices))

    def agent_end_wait(self):
        call_js(self.view, 'ynote.agentEndWait')

    def _do_agent_reply(self, message):
        self.app.agent.replied(message.get('id'), message)

    def _do_reply_paste(self, _message):
        """A paste into the reply box: text, as a paste into the find bar."""
        text = self.app.rich_clipboard_plain()
        if text is None:
            text = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).wait_for_text()
        if text:
            call_js(self.view, 'ynote.pasteReply', text)

    def agent_point(self, request_id, request):
        """Ask the page to point at a place, or stop, as `ynote select` does
        (agent.py). The page answers with agent-point."""
        call_js(self.view, 'ynote.agentPoint', request_id, request)

    def _do_agent_point(self, message):
        self.app.agent.pointed(message.get('id'), message)

    def _do_agent_selection(self, message):
        self.app.agent.selected(message.get('id'), message.get('fragment'), message.get('caret'))

    # --- how a note looks, as `ynote set` sets it (agent.py) ----------------------

    def rect(self):
        """Where the note is and how large, (x, y, width, height): as it is
        open, not maximized or collapsed to its title bar."""
        x, y = self.get_position()
        w, h = self.get_size()
        if self.is_maximized() and self._normal_geometry:
            x, y, w, h = self._normal_geometry
        if self._collapsed:
            h = self._expanded_height
        return x, y, w, h

    def work_area(self):
        """The work area, (x, y, width, height), of the monitor the note is
        on, or of the primary."""
        win = self.get_window()
        if win is not None:
            return wslg.work_area(win.get_display().get_monitor_at_window(win))
        return self.app._work_areas()[1]

    def put(self, x, y, width, height):
        """Move the note to x, y, and size it width by height, as snapping
        does: moved once the new size is applied, or the window manager keeps
        the note on screen by its old size."""
        self._shown_at = (x, y)
        if tuple(self.get_size()) == (width, height):
            self.move(x, y)
            return
        self._snap_pending_move = (x, y, width, height)
        self.resize(width, height)
        GLib.timeout_add(300, self._apply_snap_move)

    def set_pinned(self, on):
        if on != self._on_top:
            self._do_pin(None)

    def set_collapsed(self, on):
        if on != self._collapsed:
            self._do_collapse(None)

    def set_color(self, name):
        self._do_set_color({'color': name})

    def set_font_size(self, size):
        self._font_size = min(MAX_FONT_SIZE, max(MIN_FONT_SIZE, size))
        self._send(fontSize=self._font_size)
        self._queue_save()

    def _do_move(self, _message):
        if self._press and not self.is_maximized():
            button, x, y, time = self._press
            self.begin_move_drag(button, x, y, time)

    def _do_resize(self, message):
        edge = EDGES.get(message.get('edge'))
        if edge is None or not self._press or self._collapsed or (WSLG and self.is_maximized()):
            return
        button, x, y, time = self._press
        self.begin_resize_drag(edge, button, x, y, time)

    def is_maximized(self):
        if WSLG:
            return self._app_maximized
        return Gtk.ApplicationWindow.is_maximized(self)

    def _do_maximize(self, _message):
        if self._collapsed:
            return
        if WSLG:
            self._app_maximize(None if self._app_maximized else self.get_position() + self.get_size())
            return
        if self.is_maximized():
            self.unmaximize()
            return
        # to_dict() saves this while maximized, so the next start does not
        # open at the size of the screen.
        self._normal_geometry = self.get_position() + self.get_size()
        self.maximize()

    def _app_maximize(self, normal):
        """Under WSLg, Weston's own maximize leaves the note shifted by its
        invisible frame, partly clipped and with a title bar that takes no
        clicks: the note is made as large as the work area, and back to
        normal, a rectangle, by itself. normal is None to go back."""
        if normal is None:
            self._app_maximized = self._wm_maximized = False
            self._watch_minimize(False)
            self.put(*self._normal_geometry)
        else:
            self._normal_geometry = normal
            self._app_maximized = True
            self.put(*self.work_area())
        self._send(maximized=self._app_maximized)
        self._queue_save()

    def _do_collapse(self, _message):
        if self._collapsed:
            self._expand()
        elif not self.is_maximized():
            self._collapse()
        self._queue_save()

    def _windows_topmost(self, delay=0):
        """Under WSLg, keep the note above the other windows, or let it go, as
        Windows sees it."""
        if not WSLG:
            return
        title, on = self.get_title() or '', self._on_top

        def run():
            env = dict(os.environ, YNOTE_WIN_TITLE=title, YNOTE_WIN_TOP='1' if on else '0',
                       WSLENV=os.environ.get('WSLENV', '') + ':YNOTE_WIN_TITLE:YNOTE_WIN_TOP:WSL_DISTRO_NAME')
            try:
                subprocess.Popen(wslg.launcher() + ['-NoProfile', '-NonInteractive', '-Command', TOPMOST_SCRIPT],
                                 env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL)
            except OSError:
                pass
            return False
        GLib.timeout_add(delay, run)

    def _watch_minimize(self, on):
        """Under WSLg, see to it that Win+Down on a note Win+Up maximized
        takes it back to its size, as it does a maximized window, and does not
        minimize it."""
        if self._watcher:
            proc, self._watcher = self._watcher, None
            try:
                proc.stdin.close()
            except OSError:
                pass
        if not (WSLG and on):
            return
        env = dict(os.environ, YNOTE_WIN_TITLE=self.get_title() or '',
                   WSLENV=os.environ.get('WSLENV', '') + ':YNOTE_WIN_TITLE:WSL_DISTRO_NAME')
        try:
            proc = subprocess.Popen(wslg.launcher() + ['-NoProfile', '-NonInteractive', '-Command', MINIMIZE_SCRIPT],
                                    env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                    stderr=subprocess.DEVNULL)
        except OSError:
            return
        self._watcher = proc

        def restored(_fd, _condition):
            line = proc.stdout.readline()
            if not line:
                return False
            if self._watcher is proc and self._app_maximized:
                self._app_maximize(None)
            return True
        GLib.io_add_watch(proc.stdout.fileno(), GLib.IO_IN | GLib.IO_HUP, restored)

    def _do_pin(self, _message):
        self._on_top = not self._on_top
        self.set_keep_above(self._on_top)
        self._windows_topmost()
        self._send(pinned=self._on_top)
        self._queue_save()

    def _do_set_color(self, message):
        if message.get('color') in PALETTE:
            self._color = message['color']
            self._send(color=self._color)
            self._queue_save()

    def _do_set_opacity(self, message):
        self._opacity = min(1.0, max(0.0, float(message.get('opacity', 1))))
        self._apply_opacity(preview=True)
        self._queue_save()

    def _do_set_toolbar(self, message):
        self.app.set_toolbar(bool(message.get('value')))

    def _do_set_solid_in_use(self, message):
        self._solid_in_use = bool(message.get('value'))
        self._apply_opacity()
        self._queue_save()

    def _on_crossing(self, _window, event, inside):
        # Moving onto the web view inside the window is not leaving it.
        if event.detail == Gdk.NotifyType.INFERIOR:
            return False
        if inside:
            self.app.pointer_entered()
        self._hovered = inside
        self._apply_opacity()
        return False

    def _apply_opacity(self, preview=False):
        """Everything below the title bar fades alike, text too; the title
        bar stays solid, so a note is found and moved at any opacity, 0%
        too. While the note is in use, and Solid while in use is on, the rest
        is solid as well; while the opacity is being set, it shows it. At 0%
        it is solid while in use whatever the setting, or its text could not
        be seen at all. Where the page cannot fade (page_fades()), the whole
        window does, its title bar too, down to MIN_WINDOW_OPACITY. Seeing
        through needs a compositor."""
        if not self._composited or not self._painted:
            return
        in_use = (self._hovered or self.is_active()
                  or popup().owner is self)
        solid_in_use = self._solid_in_use or self._opacity <= 0.001
        solid = solid_in_use and in_use and not preview
        value = 1.0 if solid else self._opacity
        if not page_fades():
            self.set_opacity(max(value, MIN_WINDOW_OPACITY))
            return
        if value != self._body_opacity:
            self._body_opacity = value
            self._send(bodyOpacity=value)

    def _do_set_font_size(self, message):
        self._font_size = min(MAX_FONT_SIZE, max(MIN_FONT_SIZE, int(message.get('size', 14))))
        self._queue_save()

    def _do_new_note(self, _message):
        self.app.new_note(near=self)

    def _do_hide(self, _message):
        self.hide_note()

    def hide_note(self):
        self._close_my_popup()
        self.app.agent.note_left(self, 'hid')
        self.hide()
        self.app.put_first_in_hidden([self])
        self.app._rebuild_indicator_menu()
        self._queue_save()

    def _do_delete(self, _message):
        self._close_my_popup()
        self.app.delete_note(self.note_id)

    def _do_hidden_notes(self, message):
        self.show_hidden_list(by_keys=bool(message.get('keys')))

    def show_hidden_list(self, by_keys=False):
        """The hidden notes, in a menu centered below the pointer, which has
        just chosen Hidden notes in the note's menu, opened from its button or
        by a right click anywhere on the title bar. Opened by Ctrl+O, or
        chosen by keys with the pointer away from the note and its menu, the
        list hangs below the title bar."""
        x, y = self.get_position()
        width, height = self.get_size()
        anchor = (x + max(0, width - 300), y + TITLE_BAR_HEIGHT, 0, 0)
        centered = False
        seat = None if by_keys else self.get_display().get_default_seat()
        if seat is not None:
            _screen, px, py = seat.get_pointer().get_position()
            menu = popup()
            mx, my = menu.get_position()
            mw, mh = menu.get_size()
            if _inside((px, py), (x, y, width, height)) or _inside((px, py), (mx, my, mw, mh)):
                anchor, centered = (px, py, 0, 0), True
        show_hidden_list(self.app, anchor, centered)

    def _do_autostart(self, _message):
        if getattr(self.app, 'autostart_available', False):
            self.app.set_autostart(not self.app.autostart_enabled())
            self._send(autostart=self._look()['autostart'])

    def _do_export_markdown(self, _message):
        """Ask where to make the folder of every note as Markdown."""
        self._close_my_popup()
        dialog = file_dialog(self, 'Export All Notes as Markdown',
                             Gtk.FileChooserAction.SAVE, '_Export')
        documents = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DOCUMENTS)
        dialog.set_current_folder(documents if documents and os.path.isdir(documents)
                                  else os.path.expanduser('~'))
        dialog.set_current_name(f'Ynote notes {datetime.date.today().isoformat()}')
        path = dialog.get_filename() if dialogs.run(dialog, self) == Gtk.ResponseType.ACCEPT else None
        dialog.destroy()
        if path:
            self.app.export_markdown(path, self)

    def _do_quit(self, _message):
        self.app.quit_app()

    def _do_clipboard(self, message):
        command = message.get('command')
        if command in ('copy', 'cut'):
            self.copy(message.get('slice') or {})
        elif command == 'copy-plain':
            text = to_plain(copied_blocks(message.get('slice') or {})).rstrip('\n')
            # An image alone has none: the clipboard stays as it was.
            if text:
                self.app.set_plain_clipboard(text)
        elif command in ('paste', 'paste-plain'):
            self.paste(plain=command == 'paste-plain')

    # --- the clipboard: other apps get Markdown, or code as it
    # is; a note gets what was copied exactly, while Ynote still owns the
    # clipboard. Markdown from another app pastes in with its formats.

    def copy(self, fragment):
        """Keep what the page copied for a paste into a note, and put it on
        the clipboard as Markdown, or as it is when it is all code; and its
        text alone, for a paste as plain text and for the find bar."""
        nodes = copied_blocks(fragment)
        markdown = None if is_all_code(nodes) else to_markdown(nodes).rstrip('\n')
        state = state_of(nodes)
        self.app.set_rich_clipboard(dict(state, slice=fragment), markdown, image=lone_image(fragment),
                                    plain=to_plain(nodes).rstrip('\n'))

    def _do_find_paste(self, _message):
        """A paste into the find bar: the text of what a note copied, not the
        Markdown other apps get; what another app copied, as it is."""
        text = self.app.rich_clipboard_plain()
        if text is None:
            text = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).wait_for_text()
        if text:
            call_js(self.view, 'ynote.pasteFind', text)

    def paste(self, plain=False):
        rich = None if plain else self.app.rich_clipboard_state()
        if rich and rich.get('slice'):
            # Code takes the text other apps get: a table as a Markdown
            # table, not each cell's text on a line of its own.
            call_js(self.view, 'ynote.pasteSlice', rich['slice'], self.app.rich_clipboard_text())
            return
        clipboard = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        # What a note copied is its text alone, not the Markdown other apps get.
        copied = self.app.rich_clipboard_plain() if plain else None
        if not plain:
            # Files copied in a file manager, as dropped.
            uris = clipboard.wait_for_uris()
            if uris and all(path_of(u) for u in uris) and self.insert_files(uris):
                return
        if not plain and self._paste_clipboard_image(clipboard):
            return
        text = clipboard.wait_for_text() if copied is None else copied
        if not text:
            return
        if plain:
            call_js(self.view, 'ynote.pasteText', text)
            return
        blocks = from_markdown(text, first_note=True) or [{'type': 'paragraph'}]
        # A paragraph at either end joins the line it is pasted into; a list,
        # heading, or code block there starts a line of its own.
        open_start = 1 if blocks[0]['type'] == 'paragraph' else 0
        open_end = 1 if blocks[-1]['type'] == 'paragraph' else 0
        call_js(self.view, 'ynote.pasteSlice',
                {'content': blocks, 'openStart': open_start, 'openEnd': open_end}, text)

    def _do_copy_text(self, message):
        clipboard = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        clipboard.set_text(message.get('text') or '', -1)

    def _do_open_link(self, message):
        url = message.get('url', '')
        if not url.startswith(('http://', 'https://', 'file://', PREFIX)):
            return
        # The same link again within a moment is a click that came twice,
        # not a second tab wanted (as Run, _do_run()).
        now = time.monotonic()
        last = getattr(self, '_last_link', None)
        self._last_link = (url, now)
        if last and last[0] == url and now - last[1] < CLICK_AGAIN_AFTER:
            return
        if url.startswith(PREFIX):
            self.app.open_note_link(note_id(url), self)
        elif url.startswith('file://'):
            self.app.open_file(url, self)
        else:
            self.app.open_uri(url)

    def _do_note_list(self, _message):
        """The notes a link can go to, for the [[ list the page shows."""
        call_js(self.view, 'ynote.noteList', self.app.note_list(but=self))

    def _do_new_linked_note(self, message):
        """[[Title]] for a note not there yet: a note made with that title,
        hidden, and the id the page linked to."""
        self.app.new_linked_note(str(message.get('id') or ''), str(message.get('title') or ''), self)

    def _do_show_in_folder(self, message):
        self.app.show_in_folder(message.get('url', ''), self)

    def _do_copy_link(self, message):
        """A link's address for other apps: a file's or a folder's path, as a
        terminal takes it, else the address."""
        url = message.get('url') or ''
        Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(path_of(url) or url, -1)

    # --- files and folders: dropped, pasted, or chosen, a link each -------

    def _on_drag_drop(self, view, context, x, y, time):
        """Files dropped from another app, as from a file manager: their
        addresses are asked for, and come to _on_drag_data(). WebKit put a
        file's address in as text, and a page cannot read it. A drag from a
        note, as of text moved, is WebKit's own."""
        if Gtk.drag_get_source_widget(context) is not None:
            return False
        target = next((t for t in context.list_targets() if t.name() == 'text/uri-list'), None)
        if target is None:
            return False
        self._drop = (context, x, y)
        view.drag_get_data(context, target, time)
        return True

    def _on_drag_data(self, view, context, _x, _y, data, _info, time):
        if self._drop is None or self._drop[0] is not context:
            return
        # The addresses asked for at the drop are this window's, not WebKit's.
        GObject.signal_stop_emission_by_name(view, 'drag-data-received')
        _context, x, y = self._drop
        self._drop = None
        uris = [u for u in (data.get_uris() or []) if u.startswith(('file://', 'http://', 'https://'))]
        Gtk.drag_finish(context, self.insert_files(uris, at=(x, y)), False, time)

    def insert_files(self, uris, at=None, links=False):
        """Links to files and folders, and images a note shows, at the
        point at, (x, y) in the page, or at the cursor. An image is copied
        into the images folder, as a pasted one is, unless links is set, as
        for File…. Whether anything was put in."""
        entries = []
        for uri in uris:
            path = path_of(uri)
            if path is None:
                entries.append(('link', uri, uri))
            elif not links and is_image(path) and os.path.isfile(path):
                entries.append(('image', self._copy_image(path), display_name(path)))
            else:
                entries.append(('link', file_uri(path, os.path.isdir(path) or None), display_name(path)))
        if not entries:
            return False
        content, text = files_slice(entries)
        call_js(self.view, 'ynote.insertFiles', content, text, list(at) if at else None)
        return True

    def _choose_files(self, folders):
        """File… and Folder…: links to those chosen, at the cursor."""
        self._close_my_popup()
        if folders:
            dialog = file_dialog(self, 'Link to Folders', Gtk.FileChooserAction.SELECT_FOLDER, '_Link')
        else:
            dialog = file_dialog(self, 'Link to Files', Gtk.FileChooserAction.OPEN, '_Link')
        dialog.set_select_multiple(True)
        # Where the last ones were chosen, else home: it opened on Recent,
        # which lists no folders.
        start = getattr(self.app, 'last_linked_folder', None)
        dialog.set_current_folder(start if start and os.path.isdir(start) else os.path.expanduser('~'))
        uris = dialog.get_uris() if dialogs.run(dialog, self) == Gtk.ResponseType.ACCEPT else []
        dialog.destroy()
        files = [u for u in uris if path_of(u)]
        if files:
            self.app.last_linked_folder = os.path.dirname(path_of(files[0]))
            self.insert_files(files, links=True)

    def _do_choose_file(self, _message):
        self._choose_files(folders=False)

    def _do_choose_folder(self, _message):
        self._choose_files(folders=True)

    def _do_run(self, message):
        commands = run.commands_of(message.get('commands') or '')
        if commands is None:
            return
        # A double click on Run runs once by the button, which stays pressed
        # (views.js); from the right-click menu, each Run is meant.
        if message.get('terminal', True) is False:
            self.app.runs.start(commands, self.note_id, str(message.get('run') or ''), self.title)
            return
        try:
            run.run_in_terminal(commands)
            self.app.let_window_up()
        except run.NoTerminal:
            dialog = Gtk.MessageDialog(
                message_type=Gtk.MessageType.WARNING,
                buttons=Gtk.ButtonsType.OK, text='No terminal to run the commands in')
            dialog.format_secondary_text(
                'Install a terminal, such as GNOME Terminal, or run the commands '
                'without one from the code block\'s right-click menu.')
            dialog.connect('response', lambda d, _r: d.destroy())
            dialogs.show(dialog, self)

    def _do_run_gone(self, message):
        # The page holds these runs no longer (runs.js).
        self.app.runs.release(self.note_id, message.get('runs') or [])

    def _do_run_stop(self, message):
        for r in self.app.runs.find(self.note_id, message.get('runs') or []):
            self.app.runs.stop(r)

    def _do_run_output(self, message):
        found = self.app.runs.find(self.note_id, [message.get('run')])
        if found:
            self.app.show_run_output(found[-1], self)

    def set_run_state(self, page_id, state, status=None):
        """A run of a code block of this note changed: running, stopping,
        unresponsive, or done (run.Run); done, with the status it failed
        with, else None."""
        if self._ready:
            call_js(self.view, 'ynote.runState', page_id, state, status)

    def _do_choose_image(self, _message):
        dialog = file_dialog(self, 'Insert Image', Gtk.FileChooserAction.OPEN, '_Open')
        image_filter = Gtk.FileFilter()
        image_filter.set_name('Images')
        image_filter.add_pixbuf_formats()
        dialog.add_filter(image_filter)
        if dialogs.run(dialog, self) == Gtk.ResponseType.ACCEPT:
            self.insert_image_file(dialog.get_filename())
        dialog.destroy()

    def insert_image_file(self, path):
        """Copy an image into the images folder and put it at the cursor."""
        call_js(self.view, 'ynote.insertImage', self._copy_image(path), os.path.basename(path))

    def _copy_image(self, path):
        """A copy of an image in the images folder, by a name of its own."""
        ext = os.path.splitext(path)[1].lower() or '.png'
        name = self._new_image_name(ext)
        shutil.copyfile(path, os.path.join(IMAGES_DIR, name))
        return name

    def _new_image_name(self, ext):
        """A name for an image about to be written, counted as in use at
        once: a save before the page has put it in, as of another note,
        cleaned up its file as used by no note."""
        name = str(uuid.uuid4()) + ext
        os.makedirs(IMAGES_DIR, exist_ok=True)
        self._seen_images.add(name)
        return name

    # --- menus, which the popup window shows --------------------------------

    def _do_popup(self, message):
        """Show a menu the page made, hung from a rectangle of the page."""
        window = self.view.get_window()
        if window is None:
            return
        _ok, ox, oy = window.get_origin()
        a = message.get('anchor') or {}
        k = wslg.scale()
        anchor = (ox + round(a.get('x', 0) * k), oy + round(a.get('y', 0) * k),
                  round(a.get('width', 0) * k), round(a.get('height', 0) * k))
        popup().open(self, message.get('spec') or {}, anchor,
                     side=message.get('side', 'below'),
                     takes_input=message.get('input', True))

    def _do_popup_close(self, _message):
        self._close_my_popup()

    def _do_popup_key(self, message):
        if popup().owner is self:
            popup().key(message.get('key', ''))

    # --- finding in every note (the find bar's All notes) ----------------

    def _do_search_all(self, message):
        """The matches of a query in every note, this one first, then the
        others shown, then the hidden ones, for the find bar's list."""
        query = message.get('query', '')
        notes = self.app.searchable_notes(first=self)
        matches = find_matches(notes, query, case_sensitive=bool(message.get('caseSensitive')),
                               regex=bool(message.get('regex')))
        # Which of its note's matches each is, for the note to find that one.
        seen = {}
        results = []
        for m in matches:
            nth = seen.get(m.note_id, 0)
            seen[m.note_id] = nth + 1
            results.append({'id': m.note_id, 'title': m.title, 'snippet': m.snippet,
                            'tag': self.app.tag_of(m.note_id) if m.hidden else None,
                            'start': m.mark[0], 'end': m.mark[1], 'nth': nth})
        call_js(self.view, 'ynote.allResults', query, results)

    def _do_find_options(self, message):
        """Find's toggles, kept for every note and the next start."""
        options = {k: bool(v) for k, v in (message.get('options') or {}).items()
                   if k in FIND_OPTIONS}
        save_find_options(options)
        for note in self.app.notes.values():
            if note is not self:
                note._send(findOptions=options)

    def _do_emoji_used(self, message):
        """An emoji chosen goes first among the recent, for every note."""
        recent = add_recent_emoji(message.get('emoji', ''))
        for note in self.app.notes.values():
            note._send(emojiRecent=recent)

    def _do_open_match(self, message):
        """Show the note of a match chosen in the list, finding the query in
        it, at the match chosen."""
        note = self.app.notes.get(message.get('id'))
        if note is None:
            return
        if note is not self:
            self.app.show_note(note.note_id)
        note.find(message.get('query', ''), int(message.get('nth') or 0))

    def find(self, query, nth=0):
        """Open the find bar on this note with a query, at its nth match."""
        if self._ready:
            call_js(self.view, 'ynote.find', query, nth)

    def _close_my_popup(self):
        if popup().owner is self:
            popup().close()

    def popup_pick(self, item_id, value=None):
        call_js(self.view, 'ynote.popupPick', item_id, value)

    def popup_change(self, item_id, value):
        call_js(self.view, 'ynote.popupChange', item_id, value)

    def popup_closed(self):
        self._apply_opacity()
        if self._ready:
            run_js(self.view, 'ynote.popupClosed()')

    def _on_crash(self, _view, reason):
        print(f'ynote: the page of {self.title!r} stopped ({reason}); reloading',
              file=sys.stderr)
        self._ready = False
        # The page loaded again knows no run it held.
        self.app.runs.release(self.note_id)
        self.view.load_uri(PAGE_URI)

    # --- window -------------------------------------------------------------

    def _on_press(self, _view, event):
        # A move or a resize starts from where the button went down, which
        # only GTK knows; the page asks for it once the pointer moves.
        self._press = (event.button, int(event.x_root), int(event.y_root), event.time)
        return False

    def _on_scroll(self, _view, event):
        if os.environ.get('YNOTE_DEBUG'):
            _ok, dx, dy = event.get_scroll_deltas()
            print(f'ynote: scroll {event.direction} delta {dx},{dy} state {int(event.state)} '
                  f'stop {getattr(event, "is_stop", None)} time {event.time} in {self.title!r} '
                  f'active {self.is_active()}', file=sys.stderr, flush=True)
        # Ctrl + scroll makes the text larger or smaller, as in a browser: a
        # step for each notch, a touchpad's small amounts adding up to one.
        if _ctrl_only(event):
            self._zoom_amount = getattr(self, '_zoom_amount', 0.0) + self.app.scroll_amount(event)
            steps = int(self._zoom_amount)
            if steps:
                self._zoom_amount -= steps
                size = min(MAX_FONT_SIZE, max(MIN_FONT_SIZE, self._font_size - steps))
                if size != self._font_size:
                    self._font_size = size
                    self._send(fontSize=size)
                    self._queue_save()
            return True
        # Alt + scroll steps through the notes (PostItApp.scroll_notes()).
        if not _alt_only(event):
            # The first notch after the pointer comes in, which GTK gives no
            # amount, goes to the page as a notch the way the wheel went:
            # the page would not move for it.
            if WSLG:
                return self._scroll_wslg(event)
            if _no_amount(event):
                dy = self.app.scroll_amount(event)
                if dy:
                    self._scroll_notch(event, dy)
                return True
            return False
        dy = self.app.scroll_amount(event)
        if dy:
            self.app.scroll_notes(self, dy, event.time)
        return True

    def _scroll_wslg(self, event):
        """Under WSLg every gesture of the wheel starts with a scroll of no
        amount, which is its first notch, and has no way. The next scroll of
        the gesture has: the first notch is held for it, and goes the way it
        does. A gesture of one notch has no next, and no way: it is let go, as
        a notch the wrong way is worse than none."""
        if _no_amount(event):
            self._drop_first_notch()
            self._first_notch = event.copy()
            self._first_notch_id = GLib.timeout_add(FIRST_NOTCH_MS, self._first_notch_alone)
            return True
        if event.direction != Gdk.ScrollDirection.SMOOTH:
            return False
        _ok, _dx, dy = event.get_scroll_deltas()
        if dy:
            way = 1 if dy > 0 else -1
            if self._first_notch is not None:
                first = self._first_notch
                self._drop_first_notch()
                self._scroll_notch(first, way)
        return False

    def _drop_first_notch(self):
        if self._first_notch_id:
            GLib.source_remove(self._first_notch_id)
        self._first_notch = self._first_notch_id = None

    def _first_notch_alone(self):
        self._first_notch = self._first_notch_id = None
        return False

    def _scroll_notch(self, event, dy):
        """A notch of the wheel at event, down for dy more than 0, given to
        the page as GTK gives a wheel's."""
        notch = Gdk.Event.new(Gdk.EventType.SCROLL)
        notch.window = event.window
        notch.send_event = 1
        notch.time = event.time
        notch.x, notch.y = event.x, event.y
        notch.x_root, notch.y_root = event.x_root, event.y_root
        notch.state = event.state
        notch.direction = Gdk.ScrollDirection.DOWN if dy > 0 else Gdk.ScrollDirection.UP
        notch.set_device(event.get_device())
        notch.set_source_device(event.get_source_device())
        self.view.event(notch)

    def _on_key_press(self, _window, event):
        # Alt + arrow snaps the note into a column (see snap.py).
        key = SNAP_KEYS.get(event.keyval)
        if key is None or not _alt_only(event):
            return False
        if key in self._snap_held:
            self._snap_held.remove(key)
        self._snap_held.append(key)
        self._snap_to(self._snap_held)
        return True

    def _paste_clipboard_image(self, clipboard):
        """An image on the clipboard, such as a screenshot: a copy of it goes
        in the images folder and the image at the cursor."""
        if not clipboard.wait_is_image_available():
            return False
        pixbuf = clipboard.wait_for_image()
        if pixbuf is None:
            return False
        name = self._new_image_name('.png')
        pixbuf.savev(os.path.join(IMAGES_DIR, name), 'png', [], [])
        call_js(self.view, 'ynote.insertImage', name, 'Pasted image')
        return True

    def _on_key_release(self, _window, event):
        if os.environ.get('YNOTE_DEBUG') and event.keyval in (Gdk.KEY_Alt_L, Gdk.KEY_Alt_R):
            print(f'ynote: alt released in {self.title!r}', file=sys.stderr, flush=True)
        key = SNAP_KEYS.get(event.keyval)
        if key in self._snap_held:
            self._snap_held.remove(key)
        elif event.keyval in (Gdk.KEY_Alt_L, Gdk.KEY_Alt_R):
            self._snap_held.clear()
            self.app.end_note_switch()
        return False

    def _snap_to(self, keys):
        win = self.get_window()
        if win is None or self.is_maximized():
            return
        display = win.get_display()
        monitors = [display.get_monitor(i) for i in range(display.get_n_monitors())]
        areas = [wslg.work_area(monitor) for monitor in monitors]
        index = monitors.index(display.get_monitor_at_window(win))
        x, y, w, h = snap_rect(keys, self.get_position() + self.get_size(), areas, index)
        if tuple(self.get_size()) == (w, h):
            self.move(x, y)
            return
        # Moved once the new size is applied, or the window manager keeps the
        # note on screen by its old size.
        self._snap_pending_move = (x, y, w, h)
        if self._collapsed:
            self._lock_size(True, w)
        self.resize(w, h)
        GLib.timeout_add(300, self._apply_snap_move)

    def _apply_snap_move(self):
        if self._snap_pending_move is not None:
            x, y, _, _ = self._snap_pending_move
            self._snap_pending_move = None
            self.move(x, y)
        return False

    def _on_configure(self, _window, event):
        if self.get_visible() and not self.is_maximized():
            self._shown_at = self.get_position()
            if not Gtk.ApplicationWindow.is_maximized(self):
                self._seen_geometry = self.get_position() + self.get_size()
        pending = self._snap_pending_move
        if pending is not None and (event.width, event.height) == pending[2:]:
            self._apply_snap_move()
        self._queue_save()
        return False

    def _on_window_state(self, _window, event):
        if (WSLG and event.changed_mask & Gdk.WindowState.MAXIMIZED
                and event.new_window_state & Gdk.WindowState.MAXIMIZED):
            # Windows maximized the note (Win+Up, or a window dragged to the
            # top): the same broken state as Weston's, so it is undone, and the
            # note maximizes by itself.
            self.unmaximize()
            if not self._app_maximized and not self._collapsed and self._seen_geometry:
                self._app_maximize(self._seen_geometry)
                self._wm_maximized = True
                self._watch_minimize(True)
        self._send(maximized=self.is_maximized())
        return False

    def _on_focus_out(self, *_):
        self.app._on_note_focus_out()
        # Another window taking the focus ends the note's menu, as a click
        # outside it does, when the desktop did not let the menu grab.
        if popup().owner is self and not popup().grabbed:
            popup().close()
        return False

    def _on_delete(self, *_):
        self._do_hide(None)
        return True

    def _lock_size(self, locked, width=-1):
        # A collapsed note cannot be resized, so the window manager never
        # tiles or maximizes an empty note. Its height is asked for too: a
        # window that cannot be resized takes the size its child asks for,
        # and a web view asks for next to none, which left a 1px note.
        if locked:
            self.set_size_request(width, TITLE_BAR_HEIGHT)
        else:
            self.set_size_request(-1, -1)
        self.set_resizable(not locked)

    def _apply_min_size(self):
        """A note is never resized smaller than it can be used; collapsed,
        it is its title bar."""
        hints = Gdk.Geometry()
        hints.min_width = MIN_WIDTH
        hints.min_height = TITLE_BAR_HEIGHT if self._collapsed else MIN_HEIGHT
        self.set_geometry_hints(None, hints, Gdk.WindowHints.MIN_SIZE)

    def _collapse(self):
        width, height = self.get_size()
        self._expanded_height = height
        self._collapsed = True
        self._apply_min_size()
        self._send(collapsed=True)
        self._lock_size(True, width)
        self.resize(width, TITLE_BAR_HEIGHT)

    def _expand(self):
        self._collapsed = False
        self._apply_min_size()
        self._lock_size(False)
        self._send(collapsed=False)
        self.resize(self.get_size()[0], self._expanded_height)

    # --- what the app asks of a note ------------------------------------------

    def set_hidden_count(self, count):
        self._hidden_count = count
        self._send(hiddenCount=count)

    def show_unfocused(self):
        """Show the note and leave the focus to the window in use, as `ynote`
        does (agent.py): keys typed there, as the next words to an agent,
        stay there."""
        if self.get_visible():
            return

        def mapped(*_args):
            self.set_focus_on_map(True)
            self.disconnect(handler)
            # A window that did not take the focus opens behind the one in
            # use, unless that is Ynote's own: lifted above and let down, it
            # is on top of the others, as the focus stays where it was.
            if not self._on_top:
                self.set_keep_above(True)
                GLib.idle_add(self._let_down)
            return False
        self.set_focus_on_map(False)
        handler = self.connect('map-event', mapped)
        self.show()

    def _let_down(self):
        if not self._on_top:
            self.set_keep_above(False)
        return False

    def grab_text_focus(self):
        self.view.grab_focus()
        if self._ready:
            run_js(self.view, 'ynote.focus()')
        else:
            self._focus_on_load = True

    def first_text(self, chars=200):
        return doc_text(self._doc).strip()[:chars]

    def buffer_text(self):
        return doc_text(self._doc)

    def show_match(self, start, end):
        # Search comes with a later step.
        pass

    def history_image_files(self):
        # Every image the note has shown in this run: a superset of those its
        # undo history holds, which the page keeps to itself. Cleaned up on
        # the next start, when there is no history.
        return set(self._seen_images)

    def _queue_save(self):
        if self._save_id:
            GLib.source_remove(self._save_id)
        self._save_id = GLib.timeout_add(600, self._save)

    def _save(self):
        self._save_id = None
        self.app.save_all()
        return False

    def to_dict(self) -> dict:
        x, y = self.get_position()
        w, h = self.get_size()
        if self.is_maximized() and self._normal_geometry:
            x, y, w, h = self._normal_geometry
        if self._collapsed:
            h = self._expanded_height
        fields = dict(id=self.note_id, x=x, y=y, w=w, h=h, title=self.title,
                      doc=self._doc, format=doc_format(self._doc), on_top=self._on_top,
                      hidden=not self.get_visible(), archived=self.archived,
                      sort_order=self.sort_order,
                      font_size=self._font_size, color=self._color,
                      opacity=self._opacity, solid_in_use=self._solid_in_use,
                      collapsed=self._collapsed)
        if self._locked:
            # As saved, but for where the note is and how it looks.
            kept = dict(self._saved)
            kept.update({k: v for k, v in fields.items() if k not in ('doc', 'format')})
            return kept
        # Fields this Ynote does not know, as a newer one's, stay; the old
        # format's, converted, go.
        known = set(DEFAULT_NOTE) | set(fields) | {'stack'}
        return dict({k: v for k, v in self._saved.items() if k not in known}, **fields)


def _inside(point, box):
    px, py = point
    x, y, w, h = box
    return x <= px < x + w and y <= py < y + h


def show_hidden_list(app, anchor, centered=False):
    """The hidden notes in a menu at anchor, a rectangle on the screen,
    from its left end or centered on it."""
    HiddenList(app, anchor, centered).show()


class HiddenList:
    """The hidden notes, the latest hidden first, or their archive, the
    latest archived first, in a menu: choosing a note shows it, and Show all
    shows every hidden note. A card's button archives its note, or in the
    archive puts it back among the hidden notes, and the list it is on
    changes in place; Archive and Hidden notes, at the foot, go from one
    list to the other."""

    def __init__(self, app, anchor, centered=False):
        self.app = app
        self.anchor = anchor
        self.centered = centered
        self.archive = False
        # What is typed in its field, finding notes by title: kept as the
        # list is shown again, after a card's button or going to the other
        # list.
        self.query = ''

    def show(self):
        hidden, archived = self.app.hidden_notes(), self.app.archived_notes()
        notes = archived if self.archive else hidden
        if self.archive:
            items = [{'header': 'Archive', 'icon': 'archive', 'count': len(archived)}]
            action = {'id': 'unarchive', 'icon': 'unarchive', 'title': 'Unarchive'}
        else:
            items = [{'header': 'Hidden notes', 'icon': 'hidden', 'count': len(hidden)}]
            action = {'id': 'archive', 'icon': 'archive', 'title': 'Archive'}
        items.append({'search': {'id': 'find', 'placeholder': 'Find by title', 'value': self.query}})
        for note_id, window in notes:
            # The title alone; an untitled note goes by its first line.
            items.append({'id': 'note:' + note_id,
                          'label': window.title or window.first_text(40) or UNTITLED_LABEL,
                          'colorName': window._color,
                          'action': dict(action, id=f"{action['id']}:{note_id}")})
        if not notes:
            items.append({'id': 'none', 'disabled': True,
                          'label': 'No archived notes' if self.archive else 'No hidden notes'})
        items.append({'sep': True})
        if self.archive:
            items.append({'id': 'to-hidden', 'icon': 'hidden', 'label': 'Hidden notes',
                          'md': str(len(hidden)), 'stay': True})
        else:
            items += [{'id': 'show-all', 'icon': 'open', 'label': 'Show all', 'disabled': not hidden},
                      {'id': 'to-archive', 'icon': 'archive', 'label': 'Archive',
                       'md': str(len(archived)), 'stay': True}]
        popup().open(self, {'items': items}, self.anchor, centered=self.centered)

    def popup_pick(self, item_id, _value=None):
        if item_id and item_id.startswith('note:'):
            self.app.show_note(item_id[len('note:'):])
        elif item_id == 'show-all':
            self.app.show_all()

    def popup_change(self, item_id, value):
        """A card's button, or the foot's way to the other list: the menu
        stays open, showing the list as it is now."""
        if item_id == 'find':
            self.query = value or ''
            return
        kind, _, note_id = (item_id or '').partition(':')
        if kind == 'archive':
            self.app.archive_note(note_id)
        elif kind == 'unarchive':
            self.app.unarchive_note(note_id)
        elif kind in ('to-archive', 'to-hidden'):
            self.archive = kind == 'to-archive'
        else:
            return
        self.show()

    def popup_closed(self):
        pass
