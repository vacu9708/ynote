"""Running a code block of shell commands, from its Run button or its
right-click menu.

In a terminal: the user's terminal opens a shell, bash or zsh as the user
logs in with, that reads the user's own startup file, so aliases, functions,
and PATH are as in any terminal; goes home; shows the commands; runs them;
and stays open as that shell, in the directory they left it in. Ctrl+C
stops the commands and leaves the shell; Ctrl+Z stops the one running, which
bg and disown then take on, as in any terminal. The commands are put in the
shell's history, so Up brings them back.

Without a terminal: the commands run in bash, from home, apart from Ynote,
their output nowhere; for a command that starts something and leaves it, as
an app.

The commands go to the shell in a file, never through the terminal's own
arguments, which every terminal parses its own way. The file is in a folder
only the user can read, and the shell deletes it as it starts.
"""
import os
import shlex
import shutil
import subprocess
import tempfile

from gi.repository import GLib

# How each terminal is told to run a program, by the arguments before it.
# The first found is used: the desktop's choice first (xdg-terminal-exec,
# then Debian's x-terminal-emulator), then terminals by name.
TERMINALS = [
    ('xdg-terminal-exec', []),
    ('x-terminal-emulator', ['-e']),
    ('gnome-terminal', ['--']),
    ('ptyxis', ['--']),
    ('kgx', ['-e']),
    ('konsole', ['-e']),
    ('xfce4-terminal', ['-x']),
    ('mate-terminal', ['-x']),
    ('tilix', ['-e']),
    ('alacritty', ['-e']),
    ('kitty', []),
    ('foot', []),
    ('xterm', ['-e']),
]



class NoTerminal(Exception):
    """No terminal Ynote knows how to start is installed."""


HOST_PREFIX = 'YNOTE_HOST_'


def host_env():
    """What a program Ynote starts gets in place of Ynote's own environment,
    as {name: value, or None to leave it unset}.

    GDK_BACKEND=x11 is for Ynote alone: in a Wayland session it would keep
    the program off Wayland. Over SSH it stays, keeping the program on the
    forwarded display. In the snap, the launcher pointed GTK and Python at
    the snap's libraries and kept the host's values in YNOTE_HOST_<name>
    (snap/local/launcher); a host program loading the snap's modules could
    fail, so it gets the host's values back."""
    changes = {}
    if os.environ.get('WAYLAND_DISPLAY'):
        changes['GDK_BACKEND'] = None
    for key, value in os.environ.items():
        if key.startswith(HOST_PREFIX):
            changes[key[len(HOST_PREFIX):]] = value or None
            changes[key] = None
    return changes


def child_env():
    """The environment of a program Ynote starts (host_env())."""
    env = dict(os.environ)
    for key, value in host_env().items():
        if value is None:
            env.pop(key, None)
        else:
            env[key] = value
    return env


def terminal():
    """The command line that starts the terminal, up to the program it
    runs, or None."""
    for name, args in TERMINALS:
        path = shutil.which(name)
        if path:
            return [path, *args]
    return None


def _shown(commands):
    """Shell code that prints the commands, bold, as they will run."""
    return f"printf '\\033[1m%s\\033[0m\\n' {shlex.quote(commands)}\n"


def _bash_files(folder, commands):
    rc = os.path.join(folder, 'bashrc')
    with open(rc, 'w', encoding='utf-8') as f:
        f.write(
            '# Ynote: run the commands of a code block, then go on as the shell.\n'
            f'rm -rf -- {shlex.quote(folder)}\n'
            # What an interactive bash reads, which --rcfile stands in for.
            '[ -f /etc/bash.bashrc ] && . /etc/bash.bashrc\n'
            '[ -f ~/.bashrc ] && . ~/.bashrc\n'
            'cd ~\n'
            f'history -s -- {shlex.quote(commands)}\n'
            # Job control, which bash turns on only once its startup file is
            # read: without it, Ctrl+Z hung the shell instead of stopping
            # the command for bg and disown.
            'set -m\n'
            + _shown(commands) + commands + '\n')
    return f'exec bash --rcfile {shlex.quote(rc)} -i\n'


def _zsh_files(folder, commands):
    # zsh reads its startup files from ZDOTDIR, here the folder, whose
    # files read the user's from where they are, a ZDOTDIR the user's
    # .zshenv sets included, then run the commands.
    home = os.environ.get('ZDOTDIR') or os.path.expanduser('~')
    with open(os.path.join(folder, '.zshenv'), 'w', encoding='utf-8') as f:
        f.write(
            f'ZDOTDIR={shlex.quote(home)}\n'
            '[ -f "$ZDOTDIR/.zshenv" ] && . "$ZDOTDIR/.zshenv"\n'
            'YNOTE_ZDOTDIR=$ZDOTDIR\n'
            f'ZDOTDIR={shlex.quote(folder)}\n')
    with open(os.path.join(folder, '.zshrc'), 'w', encoding='utf-8') as f:
        f.write(
            '# Ynote: run the commands of a code block, then go on as the shell.\n'
            f'rm -rf -- {shlex.quote(folder)}\n'
            'ZDOTDIR=$YNOTE_ZDOTDIR; unset YNOTE_ZDOTDIR\n'
            '[ -f "$ZDOTDIR/.zshrc" ] && . "$ZDOTDIR/.zshrc"\n'
            'cd ~\n'
            f'print -s -- {shlex.quote(commands)}\n'
            + _shown(commands) + commands + '\n')
    return f'ZDOTDIR={shlex.quote(folder)} exec zsh -i\n'


def _folder():
    base = os.environ.get('XDG_RUNTIME_DIR')
    if not base or not os.path.isdir(base):
        base = None
    return tempfile.mkdtemp(prefix='ynote-run-', dir=base)


def _start(argv):
    """Start argv apart from Ynote, from home, and collect it once it ends."""
    proc = subprocess.Popen(
        argv, cwd=os.path.expanduser('~'), env=child_env(),
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        start_new_session=True)
    GLib.child_watch_add(GLib.PRIORITY_DEFAULT, proc.pid, lambda *_: proc.wait())
    return proc


def run_in_terminal(commands):
    """Run the commands in a terminal, as the module says. Raises
    NoTerminal when there is none."""
    start = terminal()
    if start is None:
        raise NoTerminal()
    folder = _folder()
    shell = os.path.basename(os.environ.get('SHELL') or '')
    files = _zsh_files if shell == 'zsh' and shutil.which('zsh') else _bash_files
    launcher = os.path.join(folder, 'run')
    with open(launcher, 'w', encoding='utf-8') as f:
        f.write('#!/bin/sh\n' + files(folder, commands))
    os.chmod(launcher, 0o700)
    _start([*start, launcher])


def run_detached(commands):
    """Run the commands without a terminal, as the module says."""
    _start(['bash', '-c', commands])


def commands_of(text):
    """The commands a block's text holds, or None for none: blank lines
    around them are left out."""
    lines = text.replace('\r\n', '\n').split('\n')
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    return '\n'.join(lines) or None
