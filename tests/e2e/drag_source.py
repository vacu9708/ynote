"""A file manager, for the tests: run with paths, it offers them as a file
manager does, by a drag or on the clipboard.

    python3 drag_source.py drag X Y PATH...   a box at X, Y to drag them from
    python3 drag_source.py copy PATH...       them on the clipboard, as copied

Either way they go as a list of URIs, and as their paths in text; copied,
also as GNOME's file managers put them. It prints ready once it offers them;
for a drag, over once the pointer is over it, accepted once the window under
the pointer has said it takes them, and done once the drag has ended, after
failed if it ended with the files refused.
"""
import sys

import gi

gi.require_version('Gdk', '3.0')
gi.require_version('Gtk', '3.0')
from gi.repository import GLib, Gdk, Gtk  # noqa: E402

URI_LIST, TEXT, GNOME = 0, 1, 2


def offer(paths):
    uris = [GLib.filename_to_uri(p, None) for p in paths]

    def fill(data, info):
        if info == URI_LIST:
            data.set_uris(uris)
        elif info == GNOME:
            data.set(data.get_target(), 8, ('copy\n' + '\n'.join(uris)).encode())
        else:
            data.set_text('\n'.join(paths), -1)
    return fill


def watch(context):
    """Print accepted when the window under the pointer says it takes the
    files: only then does letting go give them, as a drop let go before the
    answer, which a busy window gives late, is refused."""
    def look():
        if context.get_selected_action():
            print('accepted', flush=True)
            return False
        return True
    GLib.timeout_add(10, look)


def drag(x, y, paths):
    fill = offer(paths)
    window = Gtk.Window(title='drag source')
    window.set_decorated(False)
    window.set_default_size(120, 80)
    window.move(x, y)
    box = Gtk.EventBox()
    box.add(Gtk.Label(label='files'))
    window.add(box)
    targets = [Gtk.TargetEntry.new('text/uri-list', 0, URI_LIST),
               Gtk.TargetEntry.new('text/plain', 0, TEXT)]
    box.drag_source_set(Gdk.ModifierType.BUTTON1_MASK, targets, Gdk.DragAction.COPY | Gdk.DragAction.LINK)
    box.connect('drag-data-get', lambda _w, _c, data, info, _t: fill(data, info))
    # Ready once it shows; over once the pointer is over it, where a press
    # starts a drag; done once a drag has ended, its files taken or not.
    window.connect('map-event', lambda *_: print('ready', flush=True))
    box.add_events(Gdk.EventMask.ENTER_NOTIFY_MASK)
    box.connect('enter-notify-event', lambda *_: print('over', flush=True))
    box.connect('drag-end', lambda *_: print('done', flush=True))
    box.connect('drag-failed', lambda *_: print('failed', flush=True) or False)
    box.connect('drag-begin', lambda _w, context: watch(context))
    window.show_all()
    return window


def copy(paths):
    fill = offer(paths)
    holder = Gtk.Invisible()
    clipboard = Gdk.SELECTION_CLIPBOARD
    for name, info in (('text/uri-list', URI_LIST), ('x-special/gnome-copied-files', GNOME),
                       ('UTF8_STRING', TEXT), ('text/plain', TEXT)):
        Gtk.selection_add_target(holder, clipboard, Gdk.Atom.intern(name, False), info)
    holder.connect('selection-get', lambda _w, data, info, _t: fill(data, info))
    Gtk.selection_owner_set(holder, clipboard, Gdk.CURRENT_TIME)
    return holder


def main():
    mode = sys.argv[1]
    if mode == 'drag':
        keep = drag(int(sys.argv[2]), int(sys.argv[3]), sys.argv[4:])
    else:
        keep = copy(sys.argv[2:])
        GLib.idle_add(lambda: print('ready', flush=True))
    Gtk.main()
    return keep


if __name__ == '__main__':
    main()
