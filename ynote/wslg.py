"""Ynote under WSLg: what Windows knows and the X server does not.

Under WSLg every note is a window of Windows, shown by its own window
manager (Weston), which tells a program neither the taskbar nor the scale
of the screen: the work area then reaches under the taskbar, and a screen
scaled to 150% is shown by 100% to GTK. Windows is asked, once, through
powershell.exe."""
import json
import os
import shutil
import subprocess

WSLG = bool(os.environ.get('WSL_DISTRO_NAME')) and os.path.isdir('/mnt/wslg')

POWERSHELL = '/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe'

_ASK_SCREENS = r'''
Add-Type -AssemblyName System.Windows.Forms
Add-Type 'using System;using System.Runtime.InteropServices;public class D{[DllImport("user32")]public static extern bool SetProcessDPIAware();[DllImport("user32")]public static extern uint GetDpiForSystem();}'
[D]::SetProcessDPIAware() | Out-Null
$screens = @()
foreach ($s in [System.Windows.Forms.Screen]::AllScreens) {
  $screens += @{ x=$s.Bounds.X; y=$s.Bounds.Y; w=$s.Bounds.Width; h=$s.Bounds.Height;
                 wx=$s.WorkingArea.X; wy=$s.WorkingArea.Y; ww=$s.WorkingArea.Width; wh=$s.WorkingArea.Height }
}
@{ scale = [D]::GetDpiForSystem() / 96; screens = $screens } | ConvertTo-Json -Depth 4 -Compress
'''


def launcher():
    """The command that starts powershell.exe: through /init, which starts a
    Windows program even where the interop handler is not registered, as it
    is not under systemd."""
    exe = shutil.which('powershell.exe') or POWERSHELL
    return ['/init', exe] if os.path.exists('/init') else [exe]


_asked = None


def _ask():
    """What Windows says of its screens, {'scale', 'screens'}; asked once, and
    empty where it cannot be asked."""
    global _asked
    if _asked is None:
        _asked = {}
        if WSLG:
            try:
                out = subprocess.run(launcher() + ['-NoProfile', '-NonInteractive', '-Command', _ASK_SCREENS],
                                     stdin=subprocess.DEVNULL, capture_output=True, timeout=10)
                found = json.loads(out.stdout.decode('utf-8', 'replace'))
                if isinstance(found.get('screens'), dict):
                    found['screens'] = [found['screens']]
                if float(found.get('scale', 0)) > 0:
                    _asked = found
            except (OSError, ValueError, subprocess.SubprocessError):
                pass
    return _asked


def scale():
    """How much larger than 100% Windows shows its screen, 1.0 when it is not
    or cannot be told. Rounded to the steps Windows offers, 25% apart."""
    return max(1.0, round(float(_ask().get('scale', 1.0)) * 4) / 4)


def px(n):
    """n pixels of a note at 100%, as many as they take at this scale."""
    return round(n * scale())


def work_area(monitor):
    """A GDK monitor's work area as (x, y, w, h): where the X server says,
    but for the taskbar, which it does not know."""
    a, g = monitor.get_workarea(), monitor.get_geometry()
    area = (a.x, a.y, a.width, a.height)
    screens = _ask().get('screens') or []
    best, best_overlap = None, 0
    for s in screens:
        w = max(0, min(g.x + g.width, s['x'] + s['w']) - max(g.x, s['x']))
        h = max(0, min(g.y + g.height, s['y'] + s['h']) - max(g.y, s['y']))
        if w * h > best_overlap:
            best, best_overlap = s, w * h
    if best is None:
        return area
    left, top = max(area[0], best['wx']), max(area[1], best['wy'])
    right = min(area[0] + area[2], best['wx'] + best['ww'])
    bottom = min(area[1] + area[3], best['wy'] + best['wh'])
    if right <= left or bottom <= top:
        return area
    return left, top, right - left, bottom - top
