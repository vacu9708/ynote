"""Where each mouse wheel has turned to, as the X server keeps it, for the
way a scroll went when GTK gives it no amount (PostItApp.scroll_amount()).

X counts a wheel's turns on its vertical scroll valuator, and GTK gives a
scroll the difference from the last it saw. As the pointer comes into a
window, GTK forgets that last value, so the first scroll there has no
amount. The server still has the value: read as the pointer comes in and
again at that scroll, the two tell which way it went.
"""
import ctypes
import ctypes.util

try:
    import gi
    gi.require_version('GdkX11', '3.0')
    from gi.repository import Gdk, GdkX11
except (ImportError, ValueError):
    GdkX11 = None

XI_ALL_DEVICES = 0
XI_VALUATOR_CLASS = 2
XI_SCROLL_CLASS = 3
XI_SCROLL_TYPE_VERTICAL = 1


class _AnyClass(ctypes.Structure):
    _fields_ = [('type', ctypes.c_int), ('sourceid', ctypes.c_int)]


class _ValuatorClass(ctypes.Structure):
    _fields_ = [('type', ctypes.c_int), ('sourceid', ctypes.c_int),
                ('number', ctypes.c_int), ('label', ctypes.c_ulong),
                ('min', ctypes.c_double), ('max', ctypes.c_double),
                ('value', ctypes.c_double), ('resolution', ctypes.c_int),
                ('mode', ctypes.c_int)]


class _ScrollClass(ctypes.Structure):
    _fields_ = [('type', ctypes.c_int), ('sourceid', ctypes.c_int),
                ('number', ctypes.c_int), ('scroll_type', ctypes.c_int),
                ('increment', ctypes.c_double), ('flags', ctypes.c_int)]


class _DeviceInfo(ctypes.Structure):
    _fields_ = [('deviceid', ctypes.c_int), ('name', ctypes.c_char_p),
                ('use', ctypes.c_int), ('attachment', ctypes.c_int),
                ('enabled', ctypes.c_int), ('num_classes', ctypes.c_int),
                ('classes', ctypes.POINTER(ctypes.POINTER(_AnyClass)))]


_xi = None
_display = None


def _connect():
    """libXi and a connection of its own to GDK's display, or None where
    there is no X."""
    global _xi, _display
    if _display is not None:
        return _display or None
    _display = 0
    if GdkX11 is None or not isinstance(Gdk.Display.get_default(), GdkX11.X11Display):
        return None
    try:
        x11 = ctypes.CDLL(ctypes.util.find_library('X11') or 'libX11.so.6')
        xi = ctypes.CDLL(ctypes.util.find_library('Xi') or 'libXi.so.6')
    except OSError:
        return None
    x11.XOpenDisplay.restype = ctypes.c_void_p
    x11.XOpenDisplay.argtypes = [ctypes.c_char_p]
    xi.XIQueryVersion.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_int),
                                  ctypes.POINTER(ctypes.c_int)]
    xi.XIQueryDevice.restype = ctypes.POINTER(_DeviceInfo)
    xi.XIQueryDevice.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.POINTER(ctypes.c_int)]
    xi.XIFreeDeviceInfo.argtypes = [ctypes.POINTER(_DeviceInfo)]
    display = x11.XOpenDisplay(Gdk.Display.get_default().get_name().encode())
    if not display:
        return None
    # The server lists scroll valuators only to a client of XI 2.1 or later.
    major, minor = ctypes.c_int(2), ctypes.c_int(2)
    if xi.XIQueryVersion(display, ctypes.byref(major), ctypes.byref(minor)) != 0:
        return None
    _xi, _display = xi, display
    return display


def positions():
    """{(device id, valuator): turns} for every vertical scroll valuator,
    in notches, down positive; {} without X."""
    display = _connect()
    if display is None:
        return {}
    count = ctypes.c_int()
    devices = _xi.XIQueryDevice(display, XI_ALL_DEVICES, ctypes.byref(count))
    if not devices:
        return {}
    found = {}
    try:
        for d in range(count.value):
            device = devices[d]
            values, increments = {}, {}
            for c in range(device.num_classes):
                cls = device.classes[c]
                kind = cls.contents.type
                if kind == XI_VALUATOR_CLASS:
                    v = ctypes.cast(cls, ctypes.POINTER(_ValuatorClass)).contents
                    values[v.number] = v.value
                elif kind == XI_SCROLL_CLASS:
                    s = ctypes.cast(cls, ctypes.POINTER(_ScrollClass)).contents
                    if s.scroll_type == XI_SCROLL_TYPE_VERTICAL and s.increment:
                        increments[s.number] = s.increment
            for number, increment in increments.items():
                if number in values:
                    found[(device.deviceid, number)] = values[number] / increment
    finally:
        _xi.XIFreeDeviceInfo(devices)
    return found


def device_id(event):
    """The X id of the device a GDK event came from, or None."""
    device = event.get_source_device()
    if GdkX11 is None or not isinstance(device, GdkX11.X11DeviceXI2):
        return None
    return device.props.device_id


def turned(before, after, device=None):
    """Which way a wheel turned between two positions(): 1 down, -1 up, 0
    unknown. The device the scroll came from counts first; without it, any
    wheel that turned."""
    moved = [after[k] - before[k] for k in after
             if k in before and after[k] != before[k]
             and (device is None or k[0] == device)]
    if not moved and device is not None:
        return turned(before, after)
    total = sum(moved)
    return 1 if total > 0 else -1 if total < 0 else 0
