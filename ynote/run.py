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
for a command that starts something and leaves it, as an app, or one that
needs no watching (Runs). They run until all they started has ended, an app
started and left included; their output goes to a file, which Show output
follows in a terminal, and Stop asks them to end. Nothing is ended unasked:
a build may take long, and only the user knows it is stuck.

The commands go to the shell in a file, never through the terminal's own
arguments, which every terminal parses its own way. The file is in a folder
only the user can read, and the shell deletes it as it starts.
"""
import os
import shlex
import shutil
import signal
import subprocess
import tempfile
import time
import uuid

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


# The output of runs without a terminal, a file each, kept while a block
# holds the run, and no longer than Ynote runs: on disk, not in the runtime
# folder, as a build's output can be long.
RUNS_DIR = os.path.join(GLib.get_user_cache_dir(), 'ynote', 'runs')
# How long after Stop a run still going shows Force stop.
STOPPING_SECONDS = 2


def show_output(log):
    """Follow a run's output in a terminal, from its start; with no
    terminal, open the file in the app that opens text. Raises NoTerminal
    when neither can."""
    start = terminal()
    if start is None:
        from gi.repository import Gio
        if not Gio.AppInfo.launch_default_for_uri(GLib.filename_to_uri(log, None), None):
            raise NoTerminal()
        return
    folder = _folder()
    launcher = os.path.join(folder, 'output')
    with open(launcher, 'w', encoding='utf-8') as f:
        f.write(f'#!/bin/sh\nrm -rf -- {shlex.quote(folder)}\nexec tail -n +1 -f -- {shlex.quote(log)}\n')
    os.chmod(launcher, 0o700)
    _start([*start, launcher])


class Run:
    """One run of commands without a terminal. state is running, stopping
    (asked to end, a moment ago), unresponsive (asked, and still going), or
    done."""

    def __init__(self, note_id, page_id, title, commands, log, proc):
        self.key = uuid.uuid4().hex
        self.note_id, self.page_id, self.title = note_id, page_id, title
        self.commands, self.log, self.proc = commands, log, proc
        self.state = 'running'
        self.asked = None
        self.status = None
        # Its page holds it no longer, its block gone or run again: its
        # file goes once it is done.
        self.released = False

    @property
    def failed(self):
        """Whether it ended in an error: its commands' status, not 0, unless
        Stop ended it."""
        return self.state == 'done' and self.status not in (0, None) and self.asked is None

    def alive(self):
        """Whether anything the run started still runs: its process group,
        the commands' shell and what it started, as an app left running."""
        try:
            os.killpg(self.proc.pid, 0)
        except ProcessLookupError:
            return False
        except PermissionError:
            return True
        return True

    def signal(self, sig):
        try:
            os.killpg(self.proc.pid, sig)
        except (ProcessLookupError, PermissionError):
            pass


class Runs:
    """The runs without a terminal of this session. changed(run) is called
    as a run's state changes."""

    def __init__(self, changed):
        self.changed = changed
        self.runs = []
        self._timer = None
        shutil.rmtree(RUNS_DIR, ignore_errors=True)

    def release(self, note_id, page_ids=None):
        """The runs of a note whose page holds them no longer, those
        page_ids names, or all of them, its page gone: their output is no
        longer shown from a block, and goes once they are done. Those going
        on stay in the tray, to follow or stop."""
        for r in list(self.runs):
            if r.note_id == note_id and (page_ids is None or r.page_id in page_ids):
                r.released = True
                if r.state == 'done':
                    self._forget(r)

    def clear(self):
        """Ynote quits: the output of every run goes, as nothing shows it
        any more. What still runs goes on."""
        shutil.rmtree(RUNS_DIR, ignore_errors=True)

    def start(self, commands, note_id='', page_id='', title=''):
        """Start a run."""
        os.makedirs(RUNS_DIR, mode=0o700, exist_ok=True)
        log = os.path.join(RUNS_DIR, f'{uuid.uuid4().hex}.log')
        with open(log, 'wb') as out:
            out.write(f'$ {commands}\n'.encode())
            out.flush()
            proc = subprocess.Popen(
                ['bash', '-c', commands], cwd=os.path.expanduser('~'), env=child_env(),
                stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT,
                start_new_session=True)
        run = Run(note_id, page_id, title, commands, log, proc)
        self.runs.append(run)
        GLib.child_watch_add(GLib.PRIORITY_DEFAULT, proc.pid, lambda _pid, status: self._ended(run, status))
        if self._timer is None:
            self._timer = GLib.timeout_add(500, self._tick)
        self.changed(run)
        return run

    def _ended(self, run, status):
        # GLib has reaped the shell: its status is the one given here, as
        # Popen.wait() would then find none and say 0.
        run.status = os.waitstatus_to_exitcode(status)
        run.proc.returncode = run.status
        with open(run.log, 'a', encoding='utf-8') as out:
            out.write(f'\n[the commands ended, status {run.status}]\n')
        self._tick()

    def _tick(self):
        now = time.monotonic()
        for run in self.active():
            state = run.state
            if not run.alive():
                state = 'done'
            elif state == 'stopping' and now - run.asked >= STOPPING_SECONDS:
                state = 'unresponsive'
            if state != run.state:
                run.state = state
                self.changed(run)
                if state == 'done' and run.released:
                    self._forget(run)
        if self.active():
            return True
        self._timer = None
        return False

    def _forget(self, run):
        try:
            os.remove(run.log)
        except OSError:
            pass
        if run in self.runs:
            self.runs.remove(run)

    def active(self):
        return [r for r in self.runs if r.state != 'done']

    def find(self, note_id, page_ids):
        return [r for r in self.runs if r.note_id == note_id and r.page_id in page_ids]

    def stop(self, run):
        """Stop: ask the run to end; still going after that, end it. Nothing
        happens while it is being asked, so a second click is not a kill."""
        if run.state == 'running':
            run.signal(signal.SIGTERM)
            run.asked = time.monotonic()
            run.state = 'stopping'
            self.changed(run)
        elif run.state == 'unresponsive':
            run.signal(signal.SIGKILL)



def commands_of(text):
    """The commands a block's text holds, or None for none: blank lines
    around them are left out."""
    lines = text.replace('\r\n', '\n').split('\n')
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    return '\n'.join(lines) or None
