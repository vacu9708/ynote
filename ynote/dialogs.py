"""Ynote's dialogs: file dialogs and warnings, over a note and on its monitor.

GNOME centers a dialog on the window it belongs to, so a note at a monitor's
edge had its dialog reach onto the next monitor; and a modal dialog, which
GNOME attaches to that window (attach-modal-dialogs, on in Ubuntu), it does
not let the app move. So a dialog here is not modal: it is moved, once
shown, into the work area of the note's monitor, and made to fit in it.
Gtk.Dialog.run() makes a dialog modal, so run() waits for the answer
itself. Only one runs at a time: asked for another, as from a second note,
the one open comes forward instead.
"""
from gi.repository import Gdk, GLib, Gtk

from . import wslg

_running = None


def on_monitor(dialog, note):
    """Keep a dialog over note on note's monitor, as it is shown."""
    dialog.set_modal(False)
    if note is not None:
        dialog.set_transient_for(note)
        dialog.connect('map-event', _keep_on_monitor, note)
    return dialog


def show(dialog, note):
    """Show a dialog that answers by its response signal."""
    on_monitor(dialog, note).show()


def run(dialog, note):
    """Show a dialog and wait for its answer, as Gtk.Dialog.run() does, but
    with the dialog not modal. Returns the response, or None when another
    dialog is open, which comes forward; the dialog given is then destroyed
    and the caller does nothing."""
    global _running
    if _running is not None:
        dialog.destroy()
        _running.present()
        return None
    on_monitor(dialog, note)
    answer = [Gtk.ResponseType.NONE]
    loop = GLib.MainLoop()

    def responded(_dialog, response):
        answer[0] = response
        loop.quit()
    # Destroyed, as Ynote quitting destroys every dialog, it ends too.
    handlers = [dialog.connect('response', responded), dialog.connect('destroy', lambda _d: loop.quit())]
    _running = dialog
    try:
        dialog.show()
        loop.run()
    finally:
        _running = None
        for handler in handlers:
            if dialog.handler_is_connected(handler):
                dialog.disconnect(handler)
    return answer[0]


def file_dialog(note, title, action, accept):
    """A file dialog over the note, run with run()."""
    dialog = Gtk.FileChooserDialog(title=title, action=action)
    dialog.add_buttons('_Cancel', Gtk.ResponseType.CANCEL, accept, Gtk.ResponseType.ACCEPT)
    dialog.set_default_response(Gtk.ResponseType.ACCEPT)
    return dialog


def _keep_on_monitor(dialog, _event, note):
    """Move a dialog just shown into the work area of the note's monitor,
    as little as it takes, and make it no larger than that area, as a file
    dialog keeps the size it had on a larger monitor. The window manager
    places it anew before it is shown, so it is moved once it is."""
    window = note.get_window()
    if window is None:
        return False
    area = Gdk.Rectangle()
    area.x, area.y, area.width, area.height = wslg.work_area(
        window.get_display().get_monitor_at_window(window))
    x, y = dialog.get_position()
    w, h = dialog.get_size()
    if w > area.width or h > area.height:
        w, h = min(w, area.width), min(h, area.height)
        dialog.resize(w, h)
    to_x = max(area.x, min(x, area.x + area.width - w))
    to_y = max(area.y, min(y, area.y + area.height - h))
    if (to_x, to_y) != (x, y):
        dialog.move(to_x, to_y)
    return False
