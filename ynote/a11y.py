"""The accessibility bus, over which a screen reader reads Ynote.

GTK takes its address from the X display first. Over `ssh -X` or `ssh -Y`
that is the address on the computer the display is on, a socket this one
does not have. GTK then goes on without accessibility, and WebKit, which
does not check, crashes as soon as a page is shown."""
import os

from gi.repository import Gio, GLib


def _local_bus():
    """The address of this session's accessibility bus, or None when it has
    none that answers."""
    try:
        session = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        address = session.call_sync(
            'org.a11y.Bus', '/org/a11y/bus', 'org.a11y.Bus', 'GetAddress', None,
            GLib.VariantType('(s)'), Gio.DBusCallFlags.NONE, -1, None).unpack()[0]
        Gio.DBusConnection.new_for_address_sync(
            address,
            Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT
            | Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION,
            None, None).close_sync(None)
    except GLib.Error:
        return None
    return address


def use_local_bus():
    """Have GTK and WebKit use this session's accessibility bus, whatever the
    display says, or none when there is none. Both read this from the
    environment as GTK loads, so it is called before that. What the user set
    is kept."""
    if os.environ.get('AT_SPI_BUS_ADDRESS') or os.environ.get('NO_AT_BRIDGE'):
        return
    address = _local_bus()
    if address:
        os.environ['AT_SPI_BUS_ADDRESS'] = address
    else:
        os.environ['NO_AT_BRIDGE'] = '1'
