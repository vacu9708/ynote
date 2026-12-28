import datetime
import os
import shutil
import signal
import sys
import traceback
import uuid

import gi
gi.require_version('Gtk', '3.0')
gi.require_version('GdkPixbuf', '2.0')
from gi.repository import Gtk, Gdk, GdkPixbuf, GLib, Gio

from . import autostart, dialogs, focus, run, tray, wheel, wslg
from .agent import Agent
from .config import (
    APP_ID, AUTOSTART_FILE, CODE_ANCHOR, CODE_PAD_CHAR, CONF_DIR, EXPAND_END,
    ICON_PATH, IMAGES_DIR, NEW_NOTE_LABEL, NEW_NOTE_SIDE, NOTES_FILE,
    SETTINGS_FILE, TABLE_MARKER, UNTITLED_LABEL, display_path,
)
from .images import (
    cleanup_orphaned_images,
    referenced_image_files,
    state_image_files,
)
from .config import BACKUPS_DIR, BACKUPS_KEPT, FORMAT, OLD_NOTES_FILE
from .convert import changes_on_migrating
from .export import export_notes, unique_path
from .files import display_name, file_uri, path_of
from . import notelinks
from .notelinks import note_href
from .run import host_env
from .web_note_window import WebNoteWindow as NoteWindow, save_setting
from .search import Note
from .snap import center_at, keep_reachable, place_beside
from .storage import (
    UnreadableNotesError, back_up, back_up_daily, kept_copies, load_notes,
    save_notes, set_aside,
)

# How long Alt + scroll waits after bringing a note forward before the next.
SWITCH_PAUSE_MS = 200


def _debug(text):
    """A line on stderr with YNOTE_DEBUG set, to see what Alt+scroll does,
    and when the notes are stacked as saved."""
    if os.environ.get('YNOTE_DEBUG'):
        print(f'ynote: {text}', file=sys.stderr, flush=True)


class PostItApp(Gtk.Application):
    def __init__(self):
        super().__init__(
            application_id=APP_ID,
            flags=Gio.ApplicationFlags.FLAGS_NONE)
        self.notes: dict[str, NoteWindow] = {}
        # [[Title]] in Markdown, read and written, finds the notes here.
        notelinks.set_notes(lambda: [(nid, w.title) for nid, w in self.notes.items()])
        # The next new note, made ahead and hidden with its page loaded, as
        # loading one took up to a second (_make_spare()). Not a note yet:
        # nothing saves, lists, or shows it.
        self._spare = None
        self._indicator    = None
        self._tray_menu    = None
        # What the tray menu lists, as it was last built.
        self._tray_lists   = None
        self._menu_rebuild_id = None
        self._current_note = None
        # Notes in the order they last had the focus, the latest first.
        self._recent = []
        # Alt + scroll: the order it steps through while Alt is held, where
        # it is in it, and the amount scrolled toward the next step.
        self._switch_order = None
        self._switch_index = 0
        self._switch_amount = 0.0
        self._switch_time = None
        # Where the wheels were as the pointer last came into a note, and
        # the way the last scroll went, for a first scroll GTK gives no
        # amount for (scroll_amount()).
        self._wheels_at_entry = {}
        self._last_scroll = 1
        # The notes on top let down for another app's window (let_window_up()).
        self._above_let_down = False
        self._left_notes = False
        self._note_lost_focus = False
        self._active_came_back = False
        self._active_seen = 0
        self._root_watch = None
        self._rich_clipboard = None
        self._rich_clipboard_text = None
        self._rich_clipboard_owned = False
        self._ignore_next_clipboard_owner_change = False
        # Set when notes.json could not be read. Its images must survive until
        # the user restores the file, so cleanup is skipped for this run, and
        # later runs, while the file set aside cannot be read.
        self._keep_all_images = False
        # The day the last daily copy of the notes was kept: Ynote runs for
        # days, and the first save of a new day keeps one too.
        self._backed_up_on = datetime.date.today()
        # Notes read from notes.json that could not be opened. They are saved
        # back as they were read, so a bug in opening one never loses it.
        self._unopened_notes = []
        # Code blocks run without a terminal this session (run.Runs).
        self.runs = None

    def do_startup(self):
        Gtk.Application.do_startup(self)
        os.makedirs(CONF_DIR, exist_ok=True)
        os.makedirs(IMAGES_DIR, exist_ok=True)
        self.runs = run.Runs(self._run_changed)

        # Autostart runs the `ynote` command, so it only makes sense when the
        # package is installed, not for a bare source checkout.
        self.autostart_available = shutil.which('ynote') is not None
        autostart.enable_on_first_run(
            AUTOSTART_FILE, SETTINGS_FILE, self.autostart_available)

        settings = Gtk.Settings.get_default()
        if settings is not None:
            settings.set_property('gtk-tooltip-timeout', 0)

        if os.path.exists(ICON_PATH):
            Gtk.Window.set_default_icon_from_file(ICON_PATH)

        clipboard = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        clipboard.connect('owner-change', self._on_clipboard_owner_change)

        self._setup_status_icon()

        # What the `ynote` commands ask, as Claude Code does (agent.py).
        self.agent = Agent(self)
        connection = self.get_dbus_connection()
        if connection is not None:
            self.agent.register(connection)

        self._load()
        self.hold()
        GLib.idle_add(self._make_spare)

        signal.signal(signal.SIGTERM, lambda *_: self.quit_app())
        signal.signal(signal.SIGINT,  lambda *_: self.quit_app())
        signal.signal(signal.SIGHUP,  signal.SIG_IGN)  # survive terminal close

        quit_action = Gio.SimpleAction.new('quit', None)
        quit_action.connect('activate', lambda *_: self.quit_app())
        self.add_action(quit_action)

    def autostart_enabled(self):
        return autostart.is_enabled(AUTOSTART_FILE)

    def set_autostart(self, enabled):
        autostart.set_enabled(AUTOSTART_FILE, enabled)

    def do_activate(self):
        # Starting Ynote, also while it runs. From the bottom up, so the notes
        # keep how they are stacked.
        visible = self._stacking_order()
        if visible:
            for w in visible:
                w.present()
        else:
            self._open_with_none_shown()

    # ------------------------------------------------------------------ tray icon

    def _setup_status_icon(self):
        module = tray.load_app_indicator()
        if module is None:
            print('Ynote: the application indicator library is missing, so '
                  'there is no tray icon. Install gir1.2-ayatanaappindicator3-0.1.',
                  file=sys.stderr)
            return
        self._indicator = tray.make_indicator(module, ICON_PATH)
        self._rebuild_indicator_menu()

    def _show_notes(self):
        if any(w.get_visible() for w in self.notes.values()):
            self.raise_all()
        else:
            self.new_note()

    def _focus_note(self, note):
        try:
            from gi.repository import GdkX11
        except ImportError:
            note.present()
            return
        gdk_win = note.get_window()
        if gdk_win:
            gdk_win.focus(GdkX11.x11_get_server_time(gdk_win))

    def _on_note_focus_in(self, note=None):
        _debug(f'focus in {note.title if note else None!r}')
        self._back_on_top()
        if note is not None:
            self._current_note = note
            # The notes Alt + scroll passes over do not count as used.
            if self._switch_order is None:
                self._mark_recent(note)

    def _mark_recent(self, note):
        if note in self._recent:
            self._recent.remove(note)
        self._recent.insert(0, note)

    # --- an app's window over the notes on top -------------------------------
    # A window Ynote opens, a terminal to run a code block or show its output,
    # or the app a link opens, a file's, a folder's, or a page's, came up
    # behind a note on top, which kept it hidden. The notes on top are let
    # down until the user has been in another window, the one opened, and
    # comes back to a note; on top stays as set, saved, and shown on the pin.

    def let_window_up(self):
        on_top = [w for w in self.notes.values() if w._on_top]
        if not on_top:
            return
        # Watched from before they are let down: Ynote may be held up right
        # after, and hear of nothing until the user is back.
        self._watch_active_window()
        self._above_let_down = True
        self._left_notes = False
        self._note_lost_focus = False
        self._active_came_back = False
        self._active_seen = self._active_xid()
        for w in on_top:
            w.set_keep_above(False)

    @staticmethod
    def _active_xid():
        """The window the window manager says is in use, or 0 for none, as when
        a window of another display server is."""
        try:
            return Gdk.Screen.get_default().get_active_window().get_xid()
        except (AttributeError, TypeError):
            return 0

    def _watch_active_window(self):
        """Hear of each change of the window in use: X tells it as a change
        of a property of the root window."""
        if self._root_watch is not None:
            return
        root = Gdk.Screen.get_default().get_root_window()
        self._root_watch = Gtk.Invisible()
        self._root_watch.realize()
        self._root_watch.register_window(root)
        self._root_watch.connect('property-notify-event', self._on_root_property)
        root.set_events(root.get_events() | Gdk.EventMask.PROPERTY_CHANGE_MASK)

    def _on_root_property(self, _widget, event):
        if self._above_let_down and event.atom.name() == '_NET_ACTIVE_WINDOW':
            self._active_window_changed()
        return False

    def _active_window_changed(self):
        # Left for a window not Ynote's: another note, or a dialog, is not.
        active, before = self._active_xid(), self._active_seen
        self._active_seen = active
        ours = {w.get_window().get_xid() for w in Gtk.Window.list_toplevels() if w.get_window()}
        if active not in ours:
            self._left_notes = True
        elif active == before:
            self._active_came_back = True
        if any(w.is_active() for w in self.notes.values()):
            self._back_on_top()

    def _back_on_top(self):
        """The notes let down on top again, once a note is back in use. A busy
        Ynote hears that one was left, and is back, once both are over: the
        window in use changed, to the same one, and a note lost the focus. X
        tells the two in either order, so each asks here."""
        left = self._left_notes or (self._active_came_back and self._note_lost_focus)
        if self._above_let_down and left and self._active_xid() == self._active_seen:
            self._above_let_down = False
            for w in self.notes.values():
                if w._on_top:
                    w.set_keep_above(True)

    def _on_note_focus_out(self):
        self._note_lost_focus = True
        # An untitled note shows its first line in the tray menu. Leaving a note
        # is when that line may have changed, and the tray is opened from
        # outside the notes, so the menu is brought up to date here.
        if self._menu_rebuild_id is None:
            self._menu_rebuild_id = GLib.timeout_add(
                300, self._rebuild_after_focus_out)

    def _rebuild_after_focus_out(self):
        self._menu_rebuild_id = None
        self._rebuild_indicator_menu()
        return False

    def _run_changed(self, r):
        w = self.notes.get(r.note_id)
        if w is not None:
            w.set_run_state(r.page_id, r.state, r.status if r.failed else None)
        self._rebuild_indicator_menu()

    def show_run_output(self, r, parent=None):
        try:
            run.show_output(r.log)
            self.let_window_up()
        except run.NoTerminal:
            dialog = Gtk.MessageDialog(
                message_type=Gtk.MessageType.WARNING, buttons=Gtk.ButtonsType.OK,
                text='No terminal or text app to show the output in')
            dialog.format_secondary_text(f'The output is in {display_path(r.log)}.')
            dialog.connect('response', lambda d, _r: d.destroy())
            dialogs.show(dialog, parent)

    def _rebuild_indicator_menu(self):
        # Called whenever a note is hidden, shown, made, deleted, archived,
        # unarchived, or renamed.
        hidden = len(self.hidden_notes())
        for w in self.notes.values():
            w.set_hidden_count(hidden)
        self._send_note_titles()
        if self._indicator is None:
            return
        # The indicator keeps the one menu it was given and follows its items,
        # which is quieter than handing it a new menu each time.
        reuse = self._tray_menu is not None
        menu = self._tray_menu if reuse else Gtk.Menu()

        # Listed by the name the menu shows for each note.
        open_notes = sorted(
            ((tray.note_label(w.title, w.first_text()), nid, w)
             for nid, w in self.notes.items() if w.get_visible()),
            key=lambda item: (item[0].lower(), item[1]),
        )
        hidden_count = hidden
        # Latest hidden first, as in a note's menu.
        hidden_notes = [(tray.note_label(w.title, w.first_text()), nid, w)
                        for nid, w in self.hidden_notes()]
        # The code blocks running without a terminal, to follow or stop,
        # also once their note or block is gone.
        active = [(tray.run_label(r.commands, r.title), r.state, r)
                  for r in (self.runs.active() if self.runs else [])]
        # Built again only when it lists something else: its items are new
        # ones then, and one chosen just before would do nothing.
        lists = (open_notes, hidden_notes, active)
        if lists == self._tray_lists:
            return
        self._tray_lists = lists
        for child in menu.get_children():
            menu.remove(child)

        # A short menu, the same length however many notes there are: the
        # actions first, then the notes in a submenu each, open and hidden,
        # which the desktop draws by the icon and closes on a click
        # elsewhere (a list of Ynote's own could only guess where the icon
        # is, and on a Wayland desktop never sees that click), then Quit,
        # apart.
        new_note = Gtk.MenuItem(label=NEW_NOTE_LABEL)
        new_note.connect('activate', lambda _: self.new_note())
        menu.append(new_note)

        # The indicator library ignores a middle click when its target item is
        # hidden, so the item is there whenever there are notes to raise.
        show_item = Gtk.MenuItem(label=tray.RAISE_ALL_LABEL)
        show_item.connect('activate', lambda _: self._show_notes())
        menu.append(show_item)

        if open_notes:
            open_menu = Gtk.Menu()
            for label, nid, w in open_notes:
                item = Gtk.MenuItem(label=label)
                item.connect('activate', lambda _evt, note=w: (focus.present_now(note), note.grab_focus()))
                open_menu.append(item)
            open_item = Gtk.MenuItem(label=tray.open_notes_label(len(open_notes)))
            open_item.set_submenu(open_menu)
            menu.append(open_item)

        if hidden_count:
            hidden_menu = Gtk.Menu()
            for label, nid, _w in hidden_notes:
                item = Gtk.MenuItem(label=label)
                item.connect('activate', lambda _evt, note_id=nid: self.show_note(note_id))
                hidden_menu.append(item)
            hidden_menu.append(Gtk.SeparatorMenuItem())
            show_all = Gtk.MenuItem(label=tray.SHOW_ALL_LABEL)
            show_all.connect('activate', lambda _: self.show_all())
            hidden_menu.append(show_all)
            restore_item = Gtk.MenuItem(
                label=tray.hidden_notes_label(hidden_count))
            restore_item.set_submenu(hidden_menu)
            menu.append(restore_item)

        if active:
            runs_menu = Gtk.Menu()
            for label, state, r in active:
                actions = Gtk.Menu()
                output = Gtk.MenuItem(label='Show output')
                output.connect('activate', lambda _evt, r=r: self.show_run_output(r))
                actions.append(output)
                stop = Gtk.MenuItem(label='Force stop' if state == 'unresponsive' else 'Stop')
                stop.set_sensitive(state != 'stopping')
                stop.connect('activate', lambda _evt, r=r: self.runs.stop(r))
                actions.append(stop)
                item = Gtk.MenuItem(label=label)
                item.set_submenu(actions)
                runs_menu.append(item)
            runs_item = Gtk.MenuItem(label=tray.running_label(len(active)))
            runs_item.set_submenu(runs_menu)
            menu.append(runs_item)

        menu.append(Gtk.SeparatorMenuItem())
        quit_item = Gtk.MenuItem(label='Quit')
        quit_item.connect('activate', lambda _: self.quit_app())
        menu.append(quit_item)

        menu.show_all()
        show_item.set_visible(bool(open_notes))
        self._tray_menu = menu
        if not reuse:
            self._indicator.set_menu(menu)
        # A middle click raises the notes without opening the menu.
        self._indicator.set_secondary_activate_target(show_item)

    # ------------------------------------------------------------------ notes

    def _load(self):
        try:
            saved = load_notes(NOTES_FILE)
            if saved:
                # The notes as they were before this run opened them, to fall
                # back on if opening or saving them goes wrong.
                back_up(NOTES_FILE)
                try:
                    back_up_daily(NOTES_FILE, BACKUPS_DIR, BACKUPS_KEPT)
                except OSError as e:
                    print(f'ynote: could not keep a daily copy of the notes: {e}', file=sys.stderr)
                # Notes Ynote 1 saved open converted, and are saved anew in
                # today's format, which Ynote 1 cannot read: its file is kept
                # as it was, for going back to it.
                if any(isinstance(d, dict) and 'doc' not in d for d in saved):
                    shutil.copy2(NOTES_FILE, OLD_NOTES_FILE)
                    GLib.idle_add(self._save_converted)
                # Notes of an older format go through its migrations as they
                # open: the file as it was is kept beside, once per format.
                older = [d['format'] for d in saved if 'doc' in d
                         and isinstance(d.get('format'), int) and d['format'] < FORMAT
                         and changes_on_migrating(d['format'])]
                if older:
                    kept = os.path.join(BACKUPS_DIR, f'notes-format-{min(older)}.json')
                    if not os.path.exists(kept):
                        os.makedirs(BACKUPS_DIR, exist_ok=True)
                        shutil.copy2(NOTES_FILE, kept)
                    GLib.idle_add(self._save_converted)
        except UnreadableNotesError as e:
            # Never let the empty note below overwrite a file we could not
            # read: keep it aside and tell the user where it went.
            kept = set_aside(NOTES_FILE)
            print(f'ynote: could not read {NOTES_FILE} ({e}); kept it as {kept}',
                  file=sys.stderr)
            self._keep_all_images = True
            saved = None
            GLib.idle_add(self._warn_unreadable_notes, kept)
        if not saved:
            self.new_note(at_pointer=True)
            return
        self._open_saved(saved)

    def _save_converted(self):
        # Once open, the notes Ynote 1 saved are saved in today's format.
        self.save_all(include_history=False)
        return False

    def _open_saved(self, saved):
        areas, primary = self._work_areas()
        # Made from the bottom of the stack up, so the note that was on top
        # when Ynote quit opens on top again.
        for d in sorted(saved, key=self._saved_stack):
            if areas and all(k in d for k in ('x', 'y', 'w', 'h')):
                d['x'], d['y'] = keep_reachable(
                    (d['x'], d['y'], d['w'], d['h']), areas, primary)
            try:
                w = NoteWindow(self, d)
            except Exception:
                traceback.print_exc()
                self._unopened_notes.append(d)
                self._keep_all_images = True
                continue
            self.notes[w.note_id] = w
        # Until notes are used, the latest used is the one on top.
        self._recent = [w for w in reversed(list(self.notes.values()))
                        if w.get_visible()]
        self._restack_once_shown(list(reversed(self._recent)))
        if self._unopened_notes:
            GLib.idle_add(self._warn_unopened_notes,
                          len(self._unopened_notes))
        self._rebuild_indicator_menu()
        # Startup has no undo/redo history from the previous process, so only
        # images referenced by notes.json should survive.
        self._cleanup_orphaned_images([w.to_dict() for w in self.notes.values()],
                                      include_history=False)

    def _restack_once_shown(self, notes):
        """Stack the notes as saved once the window manager has shown them
        all. The order they are shown in does not decide it: a window manager
        may keep the first on top, as it has the focus."""
        waiting = {w: None for w in notes if not w.get_mapped()}

        def restack():
            shown = [w for w in notes if w.get_visible()]
            self._raise_in_order(shown)
            _debug(f'stacked as saved: {[w.title for w in shown]!r}')
            return False

        def mapped(w, _event):
            # Only the first showing counts: a note hidden and shown again
            # later is not restacked.
            w.disconnect(waiting.pop(w))
            if not waiting:
                GLib.idle_add(restack)
            return False

        if not waiting:
            if notes:
                GLib.idle_add(restack)
            return
        for w in waiting:
            waiting[w] = w.connect('map-event', mapped)

    @staticmethod
    def _saved_stack(d):
        stack = d.get('stack', 0)
        return stack if isinstance(stack, int) else 0

    def _stacking_order(self):
        """The visible notes from the bottom of the window stack to the top.

        The window manager tells the stack. Without one that does, and for
        notes it has not stacked yet, the latest used is on top."""
        visible = [w for w in self.notes.values() if w.get_visible()]
        screen = Gdk.Screen.get_default()
        stack = (screen.get_window_stack() or []) if screen else []
        by_window = {w.get_window(): w for w in visible if w.get_window()}
        stacked = [by_window[gw] for gw in stack if gw in by_window]
        rest = [w for w in reversed(self._notes_by_recency())
                if w not in stacked]
        return stacked + rest

    def _work_areas(self):
        """Every monitor's work area as (x, y, w, h), and the primary's."""
        display = Gdk.Display.get_default()
        if display is None or display.get_n_monitors() == 0:
            return [], None
        monitors = [display.get_monitor(i)
                    for i in range(display.get_n_monitors())]
        areas = []
        for m in monitors:
            areas.append(wslg.work_area(m))
        # X servers without a primary monitor set return None here.
        primary = display.get_primary_monitor()
        index = monitors.index(primary) if primary in monitors else 0
        return areas, areas[index]

    def screens(self):
        """The monitors, left to right, then top to bottom: each a dict with
        its work area (x, y, width, height), its name when it has one, and
        whether it is the primary."""
        display = Gdk.Display.get_default()
        if display is None:
            return []
        primary = display.get_primary_monitor()
        found = []
        for i in range(display.get_n_monitors()):
            monitor = display.get_monitor(i)
            a = wslg.work_area(monitor)
            name = ' '.join(part for part in (monitor.get_manufacturer(), monitor.get_model()) if part)
            found.append({'area': a, 'name': name,
                          'primary': monitor == primary})
        found.sort(key=lambda s: (s['area'][0], s['area'][1]))
        return found

    def set_toolbar(self, shown):
        """Toolbar: show or hide the bottom bar of every note, hidden ones and
        the one made ahead too, and of those made from now on."""
        save_setting('toolbar', bool(shown))
        for w in list(self.notes.values()) + ([self._spare] if self._spare else []):
            w._send(toolbar=bool(shown))

    def _make_spare(self):
        """Make the next new note ahead, its page loading while hidden, so
        New note shows one at once."""
        if self._spare is None:
            self._spare = NoteWindow(self, {'id': str(uuid.uuid4()), 'hidden': True,
                                            'w': NEW_NOTE_SIDE, 'h': NEW_NOTE_SIDE})
        return False

    def new_note(self, near=None, at_pointer=False, take_focus=True, size=None):
        """A new note, shown and typed into; without take_focus, shown and
        left to the window in use (show_unfocused()). It is square, unless it
        has a size, (width, height)."""
        w, self._spare = self._spare, None
        if w is None:
            d = {'id': str(uuid.uuid4()), 'w': NEW_NOTE_SIDE, 'h': NEW_NOTE_SIDE}
            if near is not None:
                d['x'], d['y'] = near.get_position()
            w = NoteWindow(self, d)
        else:
            w.reveal()
        # The window may be wider than its default size because of its
        # minimum width, so place it once that is known.
        size_now = w.get_size()
        natural = w.get_preferred_size()[1]
        areas, primary = self._work_areas()
        if size is None:
            # A new note is square: as tall as it is wide.
            side = max(size_now[0], natural.width, natural.height, NEW_NOTE_SIDE)
            size = (side, side)
        else:
            size = (max(size[0], natural.width), max(size[1], natural.height))
            if primary is not None:
                size = (min(size[0], primary[2]), min(size[1], primary[3]))
        w.resize(*size)
        pointer = self._at_pointer(size) if at_pointer else None
        if areas and near is not None:
            w.place(*place_beside(near.get_position() + near.get_size(), size, areas))
        elif pointer is not None:
            w.place(*pointer)
        elif primary is not None:
            n = len(self.notes)
            ax, ay, aw, ah = primary
            w.place(ax + (aw - size[0]) // 2 + (n * 30) % 90,
                    ay + (ah - size[1]) // 2 + (n * 25) % 75)
        elif near is not None:
            w.place(*near.get_position())
        self.notes[w.note_id] = w
        if take_focus:
            w.grab_text_focus()
            focus.present_now(w)
        else:
            w.show_unfocused()
        self.save_all()
        self._rebuild_indicator_menu()
        # The next one, made at once: its page, loading while this note is
        # typed in, did not slow the typing.
        GLib.idle_add(self._make_spare)
        return w

    def delete_note(self, note_id: str):
        if note_id in self.notes:
            self.agent.note_left(self.notes[note_id], 'deleted')
            self.notes.pop(note_id).destroy()
        if self.runs:
            self.runs.release(note_id)
        self.save_all()
        self._rebuild_indicator_menu()

    def show_note(self, note_id: str, take_focus=True):
        if note_id in self.notes:
            if take_focus:
                focus.present_now(self.notes[note_id])
            else:
                self.notes[note_id].show_unfocused()
        self._rebuild_indicator_menu()
        self.save_all()

    # --- links to notes, [[Note Name]] (notelinks.py) ---------------------

    def note_titles(self):
        """Every note's title by its id, for its links' text and for
        [[Title]] typed."""
        return {nid: w.title for nid, w in self.notes.items()}

    def _send_note_titles(self):
        """Tell every note the notes' titles, when they changed: a note made,
        deleted, or renamed."""
        titles = self.note_titles()
        if titles == getattr(self, '_titles_sent', None):
            return
        self._titles_sent = titles
        for w in list(self.notes.values()) + ([self._spare] if self._spare else []):
            w._send(noteTitles=titles)

    def note_list(self, but=None):
        """The notes a link can go to, for the [[ list: shown ones, then
        hidden ones, then archived ones, but the one asking."""
        windows = sorted((w for w in self.notes.values() if w is not but),
                         key=lambda w: (not w.get_visible(), not w.get_visible() and w.archived))
        return [{'id': w.note_id, 'title': w.title,
                 'label': w.title or w.first_text(40) or UNTITLED_LABEL, 'color': w._color,
                 'state': 'shown' if w.get_visible() else 'archived' if w.archived else 'hidden'}
                for w in windows]

    def open_note_link(self, note_id, parent=None):
        """Show the note a link goes to, hidden or archived too, and bring it
        forward; or say it was deleted."""
        if note_id in self.notes:
            self.show_note(note_id)
            return
        self._file_problem(parent, 'The note this link goes to was deleted',
                           'Ynote cannot show it. Take the link away, or link to another note.', None)

    def new_linked_note(self, note_id, title, near=None):
        """A note titled title, made for a link to it: hidden, first among
        the hidden notes, and placed beside the note linking to it for when
        it is shown."""
        if not note_id or note_id in self.notes:
            return
        d = {'id': note_id, 'title': (title or '').strip(), 'hidden': True,
             'w': NEW_NOTE_SIDE, 'h': NEW_NOTE_SIDE}
        areas, _primary = self._work_areas()
        if near is not None and areas:
            d['x'], d['y'] = place_beside(near.get_position() + near.get_size(),
                                          (NEW_NOTE_SIDE, NEW_NOTE_SIDE), areas)
        w = NoteWindow(self, d)
        self.notes[w.note_id] = w
        self.put_first_in_hidden([w])
        self.save_all()
        self._rebuild_indicator_menu()

    def note_renamed(self, note_id, old, new):
        """A note's links follow its new title: those whose text was its old
        title, or the first line it went by untitled, in every note."""
        old = [text for text in old if text]
        if not old or new in old:
            return
        for w in self.notes.values():
            w.note_renamed(note_href(note_id), old, new)

    def searchable_notes(self, first=None):
        # The searching note first, then visible notes, then hidden ones,
        # then archived ones.
        windows = sorted(self.notes.values(),
                         key=lambda w: (w is not first, not w.get_visible(),
                                        not w.get_visible() and w.archived))
        return [Note(w.note_id, w.title or UNTITLED_LABEL, not w.get_visible(),
                     w.buffer_text()) for w in windows]

    def reveal_match(self, note_id, start, end):
        w = self.notes.get(note_id)
        if w is None:
            return
        if not w.get_visible():
            self.show_note(note_id)
        w.present()
        w.show_match(start, end)

    def raise_all(self):
        # From the bottom up, so the notes keep how they are stacked.
        self._raise_in_order(self._stacking_order())

    def _raise_in_order(self, notes):
        """Bring the notes forward one after another, so the last is on top."""
        try:
            from gi.repository import GdkX11
            use_x11 = True
        except ImportError:
            use_x11 = False

        for w in notes:
            w.set_urgency_hint(False)
            gdk_win = w.get_window()
            if gdk_win and use_x11:
                ts = GdkX11.x11_get_server_time(gdk_win)
                gdk_win.focus(ts)
            else:
                w.present()

    def scroll_notes(self, under_pointer, dy, time):
        """Alt + scroll: step through the notes from the latest used, as
        Alt+Tab does. Scrolling down brings forward the note used before, so
        notes stacked in one place come up one after another.

        The order is fixed while Alt is held, so that the notes do not swap
        places as they come forward, and scrolling back retraces the steps.
        The note it stops on counts as the latest once Alt is let go. Amounts add up to one wheel notch before a step, and the scroll is
        ignored for SWITCH_PAUSE_MS after it. A touchpad swipe sends a stream
        of small amounts, which would otherwise race through every note."""
        if (self._switch_time is not None
                and (time - self._switch_time) & 0xFFFFFFFF < SWITCH_PAUSE_MS):
            self._switch_amount = 0.0
            return
        if dy * self._switch_amount < 0:
            self._switch_amount = 0.0
        self._switch_amount += dy
        if abs(self._switch_amount) < 1:
            return
        step = 1 if self._switch_amount > 0 else -1
        self._switch_amount = 0.0
        self._switch_time = time
        self._step_note(under_pointer, step, time)

    def _step_note(self, under_pointer, step, time):
        order = self._switch_order
        # Alt is let go in the note that has the focus. With none of the notes
        # having it, that may have gone unseen, so a new order is taken.
        if order is None or not any(w.is_active() for w in order):
            order = self._notes_by_recency()
            if len(order) < 2:
                return
            active = [w for w in order if w.is_active()]
            start = active[0] if active else under_pointer
            if start not in order:
                return
            self._switch_order = order
            self._switch_index = order.index(start)
        self._switch_index = (self._switch_index + step) % len(order)
        target = order[self._switch_index]
        _debug(f'step {step}: {[w.title for w in order]} at {self._switch_index}, '
               f'active {[w.title for w in order if w.is_active()]}, to {target.title!r}')
        self._current_note = target
        # With the scroll's own time, GNOME left the note behind while another
        # app had the focus, as right after a start until a note was clicked;
        # the X server's time now brings it forward, as from the tray.
        if not focus.present_at_server_time(target):
            target.present_with_time(time)

    def end_note_switch(self):
        """Alt was let go: the note Alt + scroll stopped on is the latest,
        and gets the focus, as Alt+Tab gives it: GNOME brings a note forward
        while Alt is held, but keeps the focus where it was."""
        if self._switch_order is None:
            return
        target = self._switch_order[self._switch_index]
        self._switch_order = None
        self._mark_recent(target)
        _debug(f'alt let go: focus to {target.title!r}, active {target.is_active()}')
        if target.get_visible() and not target.is_active():
            if not focus.present_at_server_time(target):
                target.present()

    def pointer_entered(self):
        """The pointer came into a note: where the wheels are, for the first
        scroll there (scroll_amount())."""
        self._wheels_at_entry = wheel.positions()

    def scroll_amount(self, event):
        """How far a scroll goes, in notches, down positive. GTK on X11
        measures a smooth scroll from the one before it, and starts over as
        the pointer comes into a window: the first scroll after that, as
        after a start, or after Alt+scroll brings up a note under the
        pointer, gives 0, marked as a stop. Its way comes from where the
        X server has the wheel now and had it as the pointer came in; where
        that tells nothing, it counts as a notch the way the last one went,
        down at first, or every other notch would be lost. Xwayland passes
        on no touchpad stop, so on X11 a scroll of 0 is only ever that."""
        direction = event.direction
        if direction == Gdk.ScrollDirection.SMOOTH:
            _ok, dx, dy = event.get_scroll_deltas()
            if dx == 0 and dy == 0:
                now = wheel.positions()
                dy = (wheel.turned(self._wheels_at_entry, now, wheel.device_id(event))
                      or self._last_scroll)
                self._wheels_at_entry = now
                _debug(f'scroll of no amount taken as {dy}')
        elif direction == Gdk.ScrollDirection.DOWN:
            dy = 1
        elif direction == Gdk.ScrollDirection.UP:
            dy = -1
        else:
            dy = 0
        if dy:
            self._last_scroll = 1 if dy > 0 else -1
        return dy

    def _notes_by_recency(self):
        visible = [w for w in self.notes.values() if w.get_visible()]
        used = [w for w in self._recent if w in visible]
        return used + [w for w in visible if w not in used]

    def show_all(self):
        """Every hidden note shown; the archive stays as it is."""
        for _, w in self.hidden_notes():
            w.show()
            w.present()
        self._rebuild_indicator_menu()
        self.save_all()

    def hide_all(self):
        newly_hidden = [w for w in self.notes.values() if w.get_visible()]
        for w in newly_hidden:
            w.hide()
        self.put_first_in_hidden(newly_hidden)
        self._rebuild_indicator_menu()
        self.save_all()

    def hidden_notes(self, archived=False):
        """The hidden notes, the latest hidden first, without the archived
        ones; or with archived, the archive, the latest archived first."""
        return sorted(
            [(nid, w) for nid, w in self.notes.items()
             if not w.get_visible() and w.archived == archived],
            key=lambda item: (
                item[1].sort_order,
                item[1].title.lower(),
                item[0],
            ),
        )

    def archived_notes(self):
        return self.hidden_notes(archived=True)

    def archive_note(self, note_id):
        """Move a hidden note to the top of the archive."""
        w = self.notes.get(note_id)
        if w is None or w.archived:
            return
        w.archived = True
        self.put_first_in_hidden([w])
        self._rebuild_indicator_menu()
        self.save_all()

    def unarchive_note(self, note_id):
        """Move a note from the archive to the top of the hidden notes."""
        w = self.notes.get(note_id)
        if w is None or not w.archived:
            return
        w.archived = False
        self.put_first_in_hidden([w])
        self._rebuild_indicator_menu()
        self.save_all()

    def tag_of(self, note_id):
        """How find's All notes tags a note not on screen."""
        w = self.notes.get(note_id)
        return 'archived' if w is not None and w.archived else 'hidden'

    def move_hidden_note(self, note_id, direction):
        note = self.notes.get(note_id)
        if note is None or note.get_visible():
            return

        siblings = self.hidden_notes()
        index = next((i for i, (nid, _) in enumerate(siblings)
                      if nid == note_id), None)
        if index is None:
            return

        target = index + direction
        if target < 0 or target >= len(siblings):
            return

        siblings[index], siblings[target] = siblings[target], siblings[index]
        self._assign_sort_order(siblings)
        self.save_all()
        self._rebuild_indicator_menu()

    def put_first_in_hidden(self, windows):
        """Move just-hidden windows to the top of the hidden list, or of the
        archive for an archived one, as one shown from it goes back there.

        Each list runs from the most recently hidden note down, so a note
        hidden now goes first and the rest keep their order below it.
        """
        ids = {id(w): nid for nid, w in self.notes.items()}
        for archived in (False, True):
            moved = [w for w in windows if w.archived == archived]
            first = {id(w) for w in moved}
            rest = [(nid, w) for nid, w in self.hidden_notes(archived) if id(w) not in first]
            self._assign_sort_order([(ids.get(id(w)), w) for w in moved] + rest)

    def _assign_sort_order(self, notes):
        for index, (_, note) in enumerate(notes):
            note.sort_order = float(index)

    def _open_with_none_shown(self):
        """Starting Ynote when no note is on screen: with no hidden note it
        makes a new one, at the pointer, and with hidden ones it shows the
        latest hidden where it was, as an app shows its window, so a note is
        not made beside ones that are only hidden. The others are in its
        menu's Hidden notes. A list of Ynote's own, opened at the pointer,
        is not: from the desktop's app grid or dock, a Wayland desktop tells
        an X app nothing of where the pointer is."""
        hidden = self.hidden_notes()
        if not hidden:
            self.new_note(at_pointer=True)
        else:
            self.show_note(hidden[0][0])

    def _at_pointer(self, size):
        """(x, y) that centers a window of size on the pointer, inside the
        work area of the monitor it is on, or None when that is not known.
        On Wayland an X11 app may only know where the pointer last was over
        one of its windows."""
        display = Gdk.Display.get_default()
        seat = display.get_default_seat() if display is not None else None
        areas, primary = self._work_areas()
        if seat is None or not areas:
            return None
        _screen, x, y = seat.get_pointer().get_position()
        return center_at((x, y), size, areas, primary)

    def set_rich_clipboard(self, state, text=None, image=None, plain=''):
        """Keep state for a paste into a note, and put text, or the state's
        own text, on the clipboard for other apps; or the picture in the
        file image, when an image alone was copied."""
        self._rich_clipboard = state
        self._rich_clipboard_owned = True
        self._ignore_next_clipboard_owner_change = True

        clipboard = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        if text is None:
            text = state.get('text', '').replace(CODE_ANCHOR, '')
            text = text.replace(CODE_PAD_CHAR, '').replace(TABLE_MARKER, '')
            text = text.replace(EXPAND_END, '')
        self._rich_clipboard_text = text
        self._rich_clipboard_plain = plain
        picture = None
        if image:
            try:
                picture = GdkPixbuf.Pixbuf.new_from_file(image)
            except GLib.Error:
                picture = None
        if picture is not None:
            clipboard.set_image(picture)
        else:
            clipboard.set_text(text, -1)
        GLib.idle_add(self._finish_rich_clipboard_claim)

    def set_plain_clipboard(self, text):
        """Put text alone on the clipboard: a paste into a note takes it too,
        not what a note copied before."""
        self._rich_clipboard = None
        self._rich_clipboard_text = None
        self._rich_clipboard_owned = False
        Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(text, -1)

    def _finish_rich_clipboard_claim(self):
        self._ignore_next_clipboard_owner_change = False
        return False

    def _on_clipboard_owner_change(self, *_):
        if self._ignore_next_clipboard_owner_change:
            self._ignore_next_clipboard_owner_change = False
            return
        self._rich_clipboard = None
        self._rich_clipboard_text = None
        self._rich_clipboard_owned = False

    def rich_clipboard_state(self):
        if not self._rich_clipboard_owned:
            return None
        return self._rich_clipboard

    def rich_clipboard_plain(self):
        """The text of what a note copied, without Markdown."""
        if not self._rich_clipboard_owned:
            return None
        return getattr(self, '_rich_clipboard_plain', None)

    def rich_clipboard_text(self):
        """The text other apps get for what a note copied."""
        if not self._rich_clipboard_owned:
            return None
        return getattr(self, '_rich_clipboard_text', None)

    def _warn_unreadable_notes(self, kept):
        open_folder = 1
        dialog = Gtk.MessageDialog(
            message_type=Gtk.MessageType.WARNING, buttons=Gtk.ButtonsType.NONE,
            text='Ynote could not read your notes')
        dialog.format_secondary_text(
            f'Your notes file was kept as {display_path(kept)}, and Ynote '
            'started with an empty note. To get your notes back, quit Ynote, '
            'fix that file and rename it to notes.json, then start Ynote again.')
        dialog.add_button('Open Folder', open_folder)
        dialog.add_button('OK', Gtk.ResponseType.OK)
        dialog.set_default_response(Gtk.ResponseType.OK)
        response = dialogs.run(dialog, next(iter(self.notes.values()), None))
        dialog.destroy()
        if response == open_folder:
            self.open_uri(GLib.filename_to_uri(CONF_DIR, None))
        return False

    def _warn_unopened_notes(self, count):
        dialog = Gtk.MessageDialog(
            message_type=Gtk.MessageType.WARNING, buttons=Gtk.ButtonsType.OK,
            text=f'Ynote could not open {count} of your notes')
        dialog.format_secondary_text(
            'They are kept unchanged in notes.json and will open again once '
            'the problem is fixed. Run ynote in a terminal to see the error.')
        dialogs.run(dialog, next(iter(self.notes.values()), None))
        dialog.destroy()
        return False

    def _launch_context(self):
        """How an app Ynote opens is started: with the host's environment."""
        context = Gdk.Display.get_default().get_app_launch_context()
        for key, value in host_env().items():
            if value is None:
                context.unsetenv(key)
            else:
                context.setenv(key, value)
        return context

    def open_uri(self, uri):
        """Open a link or folder in the user's default app."""
        try:
            Gio.AppInfo.launch_default_for_uri(uri, self._launch_context())
            self.let_window_up()
        except GLib.Error as e:
            print(f'ynote: could not open {uri}: {e.message}', file=sys.stderr)

    # --- links to files and folders (files.py) -----------------------------

    def open_file(self, uri, parent=None):
        """Open a linked file in its default app, or a folder in the file
        manager. A program is never run: a link, as a note pasted from
        elsewhere holds, could run anything. Says so when the file is gone,
        or no app opens it."""
        path = path_of(uri)
        if path is None:
            return
        if not os.path.exists(path):
            self._file_missing(path, parent)
            return
        if os.path.isdir(path):
            self.open_uri(file_uri(path, folder=True))
            return
        file = Gio.File.new_for_path(path)
        try:
            kind = file.query_info('standard::content-type', Gio.FileQueryInfoFlags.NONE,
                                   None).get_content_type()
        except GLib.Error as e:
            self._file_problem(parent, f'Ynote could not open “{display_name(path)}”', e.message, path)
            return
        if Gio.content_type_can_be_executable(kind) and not Gio.content_type_is_a(kind, 'text/plain'):
            self._file_problem(parent, f'“{display_name(path)}” is a program',
                               'Ynote does not run programs from a link. Show it in its folder '
                               'to run it from there.', path)
            return
        app = Gio.AppInfo.get_default_for_type(kind, False)
        if app is None:
            self._file_problem(parent, f'No app opens “{display_name(path)}”',
                               'Show it in its folder to choose an app for it.', path)
            return
        try:
            app.launch([file], self._launch_context())
            self.let_window_up()
        except GLib.Error as e:
            self._file_problem(parent, f'Ynote could not open “{display_name(path)}”', e.message, path)

    def show_in_folder(self, uri, parent=None):
        """The file manager, showing a linked file or folder chosen in the
        folder it is in, or that folder where it cannot."""
        path = path_of(uri)
        if path is None:
            return
        if not os.path.exists(path):
            self._file_missing(path, parent)
            return
        folder = os.path.dirname(path) or '/'

        def done(bus, result):
            try:
                bus.call_finish(result)
            except GLib.Error:
                self.open_uri(file_uri(folder, folder=True))
        bus = Gio.bus_get_sync(Gio.BusType.SESSION)
        self.let_window_up()
        bus.call('org.freedesktop.FileManager1', '/org/freedesktop/FileManager1',
                 'org.freedesktop.FileManager1', 'ShowItems',
                 GLib.Variant('(ass)', ([file_uri(path)], '')), None,
                 Gio.DBusCallFlags.NONE, 3000, None, done)

    def _file_missing(self, path, parent):
        self._file_problem(parent, f'Ynote cannot find “{display_name(path)}”',
                           f'{display_path(path)}\n\nIt may have been moved, renamed, or deleted, '
                           'or be on a drive that is not connected.', None)

    def _file_problem(self, parent, text, detail, path):
        """Say what went wrong with a linked file, offering to show it in
        its folder when it is there."""
        dialog = Gtk.MessageDialog(message_type=Gtk.MessageType.WARNING, text=text)
        dialog.format_secondary_text(detail)
        if path is not None:
            dialog.add_button('Show in Folder', 1)
        dialog.add_button('OK', Gtk.ResponseType.OK)
        dialog.set_default_response(Gtk.ResponseType.OK)

        def answered(d, response):
            d.destroy()
            if response == 1:
                self.show_in_folder(file_uri(path), parent)
        dialog.connect('response', answered)
        dialogs.show(dialog, parent)

    def export_markdown(self, path, parent=None):
        """Every note, hidden ones too, as a Markdown file in a new folder at
        path, or path with a number when that is taken; the folder then opens
        in the file manager."""
        folder = unique_path(path)
        notes = [{'title': w.title, 'doc': w._doc} for w in self.notes.values()]
        try:
            export_notes(notes, IMAGES_DIR, folder)
        except OSError as e:
            dialog = Gtk.MessageDialog(
                message_type=Gtk.MessageType.ERROR, buttons=Gtk.ButtonsType.OK,
                text='Ynote could not export the notes')
            dialog.format_secondary_text(str(e))
            dialogs.run(dialog, parent)
            dialog.destroy()
            return
        self.open_uri(GLib.filename_to_uri(folder, None))

    def _referenced_image_files(self, data=None, include_history=True):
        if data is None:
            data = [w.to_dict() for w in self.notes.values()]

        # Runtime undo/redo history. This prevents redo from losing an image
        # after the image was removed from the visible note and autosave ran.
        history_files = set()
        if include_history:
            for w in self.notes.values():
                history_files.update(w.history_image_files())
            rich_clipboard = getattr(self, '_rich_clipboard', None)
            if rich_clipboard:
                history_files.update(state_image_files(rich_clipboard))

        return referenced_image_files(data, history_files)

    def _cleanup_orphaned_images(self, data=None, include_history=True):
        # Delete copied image files that are no longer referenced by any live
        # note or, during runtime, undo/redo history.
        if self._keep_all_images:
            return
        referenced = self._referenced_image_files(data, include_history=include_history)
        if not os.path.isdir(IMAGES_DIR) or set(os.listdir(IMAGES_DIR)) <= referenced:
            return
        # The copies of the notes kept to go back to keep their images too,
        # so that going back to one brings them back: notes.json.bak, the
        # copies in backups/, a damaged file set aside, and the notes of
        # Ynote 1 kept beside. If one cannot be read, nothing is deleted.
        for path in kept_copies(NOTES_FILE, BACKUPS_DIR) + [OLD_NOTES_FILE]:
            try:
                referenced |= referenced_image_files(load_notes(path) or [])
            except UnreadableNotesError:
                return
        cleanup_orphaned_images(IMAGES_DIR, referenced)

    def save_all(self, include_history=True):
        # Where each visible note is in the stack, 0 at the bottom, so that
        # the next start stacks them the same. A hidden note has -1.
        stack = {w: i for i, w in enumerate(self._stacking_order())}
        data = ([dict(w.to_dict(), stack=stack.get(w, -1))
                 for w in self.notes.values()]
                + self._unopened_notes)
        self._back_up_daily_on_a_new_day()
        try:
            save_notes(data, NOTES_FILE)
            self._cleanup_orphaned_images(data, include_history=include_history)
        except OSError as e:
            print(f'ynote: save failed: {e}', file=sys.stderr)

    def _back_up_daily_on_a_new_day(self):
        # Ynote runs for days: the first save of a new day keeps a copy of
        # the notes as they were before it, as a start that day would.
        today = datetime.date.today()
        if today == self._backed_up_on or not os.path.exists(NOTES_FILE):
            return
        self._backed_up_on = today
        try:
            back_up_daily(NOTES_FILE, BACKUPS_DIR, BACKUPS_KEPT, today)
        except OSError as e:
            print(f'ynote: could not keep a daily copy of the notes: {e}', file=sys.stderr)

    def quit_app(self):
        # Undo/redo history is not durable, so on quit only saved notes should
        # keep image files alive.
        self.save_all(include_history=False)
        # A dialog such as Help, About, or a confirmation runs a main loop of
        # its own, which quit() does not end. Closing it ends that loop, and
        # the dialog's caller sees it as dismissed.
        for window in Gtk.Window.list_toplevels():
            if isinstance(window, Gtk.Dialog):
                window.destroy()
        if self.runs:
            self.runs.clear()
        self.release()
        Gtk.Application.quit(self)
