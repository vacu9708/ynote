"""W. Running a code block of shell commands. See BEHAVIORS.md.

The containers have no terminal: a fake one, first on PATH, records how it
was started and runs the program it is given, typing into it what the test
put in ~/typed, as a person would once the commands have run."""
import os

from tests.e2e.driver import Atspi, active_title, center, find_all, name, role, set_clipboard, settle, wait_until
from tests.e2e.web import WebNote, choose, menu_items, quiet

FAKE_TERMINAL = """#!/bin/sh
echo "$@" > "$HOME/terminal-args"
shift
cat "$HOME/typed" 2>/dev/null | "$@" > "$HOME/terminal-out" 2>&1
"""


# A terminal with keys: the program runs in a pseudo-terminal, as in a real
# one, and each line of ~/typed is typed into it a moment apart, ^Z as
# Ctrl+Z; what it shows is written to ~/terminal-out.
PTY_TERMINAL = """#!/usr/bin/env python3
import os, pty, select, sys, time
home = os.environ['HOME']
pid, fd = pty.fork()
if pid == 0:
    os.execvp(sys.argv[2], sys.argv[2:])
out = b''
def read(seconds):
    global out
    end = time.time() + seconds
    while time.time() < end:
        if select.select([fd], [], [], 0.1)[0]:
            try:
                out += os.read(fd, 4096)
            except OSError:
                return
read(2)
for line in open(os.path.join(home, 'typed')).read().splitlines():
    os.write(fd, b'\\x1a' if line == '^Z' else (line + '\\n').encode())
    read(1.5)
open(os.path.join(home, 'terminal-out'), 'wb').write(out)
"""


def code(text, language='bash'):
    block = {'type': 'code_block', 'content': [{'type': 'text', 'text': text}]}
    if language:
        block['attrs'] = {'language': language}
    return block


def note_of(app, *blocks, terminal=True, **env):
    """A note of these blocks, a line after them, with the fake terminal on
    PATH unless terminal is False, or the one with keys if it is 'pty'."""
    bin_dir = os.path.join(app.home, 'bin')
    os.makedirs(bin_dir, exist_ok=True)
    if terminal:
        path = os.path.join(bin_dir, 'x-terminal-emulator')
        with open(path, 'w') as f:
            f.write(PTY_TERMINAL if terminal == 'pty' else FAKE_TERMINAL)
        os.chmod(path, 0o755)
    app.env.update({'PATH': bin_dir + ':' + os.environ['PATH'], **env})
    doc = {'type': 'doc', 'content': [*blocks, {'type': 'paragraph'}]}
    app.write_notes([{'id': 'test', 'title': 'test', 'x': 100, 'y': 80, 'w': 420, 'h': 360, 'doc': doc}])
    app.start()
    return WebNote(app, app.note('test').frame)


def home_file(app, name_, timeout=10):
    path = os.path.join(app.home, name_)
    return wait_until(lambda: os.path.exists(path) and open(path).read().strip(),
                      timeout=timeout, what=name_)


def typed(app, text):
    with open(os.path.join(app.home, 'typed'), 'w') as f:
        f.write(text)


def run_buttons(note):
    return [b for b in find_all(note.frame, lambda a: role(a) in ('button', 'push button'))
            if name(b) == 'Run']


def press_run(app, note):
    app.inp.click(*center(wait_until(lambda: (run_buttons(note) or [None])[0], what='Run')))


def test_W1_run_shows_on_a_block_of_shell_commands_only(app, inp):
    note = note_of(app, code('ls'), code('[error] timed out', language=None), code('{}', language='json'))
    note.click_text(2, 10)
    quiet()
    assert len(run_buttons(note)) == 1


def test_W2_run_runs_the_block_in_a_terminal_from_home_and_leaves_its_shell(app, inp):
    typed(app, 'pwd > "$HOME/after.txt"\n')
    note = note_of(app, code('pwd > "$HOME/start.txt"\ncd /tmp\necho ran > "$HOME/ran.txt"'))
    press_run(app, note)
    assert home_file(app, 'ran.txt') == 'ran'
    assert home_file(app, 'start.txt') == app.home
    # The shell stays, where the commands left it, and takes what is typed.
    assert home_file(app, 'after.txt') == '/tmp'
    # The commands are shown before they run.
    assert 'cd /tmp' in home_file(app, 'terminal-out')


def test_W3_run_with_a_line_selected_runs_that_line_alone(app, inp):
    note = note_of(app, code('echo one > "$HOME/one.txt"\necho two > "$HOME/two.txt"'))
    x, y = note.text_point(40, 32)          # the second line
    inp.click(x, y, count=2)
    # Run takes the selected line: not before the double click has selected it.
    wait_until(lambda: find_all(note.frame, lambda a: a.get_text_iface() is not None
                                and Atspi.Text.get_n_selections(a) > 0), what='the line selected')
    press_run(app, note)
    assert home_file(app, 'two.txt') == 'two'
    settle(1)
    assert not os.path.exists(os.path.join(app.home, 'one.txt'))


def test_W4_run_reads_the_users_bashrc_so_aliases_work(app, inp):
    with open(os.path.join(app.home, '.bashrc'), 'w') as f:
        f.write("alias hello='echo from-an-alias'\n")
    note = note_of(app, code('hello > "$HOME/alias.txt"'))
    press_run(app, note)
    assert home_file(app, 'alias.txt') == 'from-an-alias'


def test_W5_run_uses_zsh_for_a_user_of_zsh_with_their_zshrc(app, inp):
    with open(os.path.join(app.home, '.zshrc'), 'w') as f:
        f.write("alias hello='echo from-zshrc'\n")
    typed(app, 'echo "$ZSH_VERSION" > "$HOME/after.txt"\n')
    note = note_of(app, code('hello > "$HOME/alias.txt"'), SHELL='/usr/bin/zsh')
    press_run(app, note)
    assert home_file(app, 'alias.txt') == 'from-zshrc'
    assert home_file(app, 'after.txt')           # the shell left is zsh


def test_W6_run_without_a_terminal_runs_the_block_with_no_terminal(app, inp):
    note = note_of(app, code('pwd > "$HOME/detached.txt"'))
    note.click_text(30, 10, button=3)
    choose(app, 'Run without a terminal')
    press_run(app, note)
    assert home_file(app, 'detached.txt') == app.home
    assert not os.path.exists(os.path.join(app.home, 'terminal-args'))


def test_W12_run_without_a_terminal_stays_with_the_block(app, inp):
    note = note_of(app, code('echo x > "$HOME/detached.txt"'))
    note.click_text(30, 10, button=3)
    choose(app, 'Run without a terminal')
    wait_until(lambda: saved_block(app).get('attrs', {}).get('terminal') is False, what='the setting saved')
    app.quit()
    app.start()
    press_run(app, WebNote(app, app.note('test').frame))
    assert home_file(app, 'detached.txt') == 'x'
    assert not os.path.exists(os.path.join(app.home, 'terminal-args'))


def test_W13_run_stays_pressed_until_the_pointer_leaves_it(app, inp):
    note = note_of(app, code('echo x >> "$HOME/count.txt"'))
    note.click_text(30, 10, button=3)
    choose(app, 'Run without a terminal')
    at = center(wait_until(lambda: (run_buttons(note) or [None])[0], what='Run'))
    inp.click(*at, count=2)                 # a double click: once
    assert home_file(app, 'count.txt') == 'x'
    settle(1.2)                             # past the window's guard (run.AGAIN_AFTER)
    inp.click(*at)                          # still on it: nothing
    settle(1.5)
    assert open(os.path.join(app.home, 'count.txt')).read() == 'x\n'
    inp.move(at[0], at[1] + 120)            # away, and back: runs again
    settle(0.3)
    inp.move(*at)
    settle(0.3)
    inp.click(*at)
    wait_until(lambda: open(os.path.join(app.home, 'count.txt')).read() == 'x\nx\n', what='a second run')


def test_W7_shell_commands_in_the_right_click_menu_marks_a_block_and_back(app, inp):
    note = note_of(app, code('ls', language=None))
    note.click_text(30, 10, button=3)
    choose(app, 'Shell commands')
    wait_until(lambda: len(run_buttons(note)) == 1, what='Run')
    wait_until(lambda: language(app) == 'bash', what='the block saved as bash')
    note.click_text(30, 10, button=3)
    choose(app, 'Shell commands')
    wait_until(lambda: not run_buttons(note), what='Run gone')
    wait_until(lambda: language(app) is None, what='the block saved as plain code')


def saved_block(app):
    import json
    with open(app.notes_file) as f:
        return json.load(f)[0]['doc']['content'][0]


def language(app):
    return (saved_block(app).get('attrs') or {}).get('language')


def test_W8_with_no_terminal_run_says_so(app, inp):
    note = note_of(app, code('ls'), terminal=False)
    press_run(app, note)
    wait_until(lambda: any(find_all(w, lambda a: 'No terminal' in (name(a) or ''))
                           for w in app.windows()), what='the message')


def test_W9_a_shell_block_copies_as_bash_markdown_and_a_pasted_one_has_run(app, inp):
    from tests.e2e.driver import clipboard_text
    note = note_of(app, {'type': 'paragraph', 'content': [{'type': 'text', 'text': 'x'}]}, code('ls'))
    note.click_text(2, 10)
    inp.key('ctrl+a')
    set_clipboard('-')
    inp.key('ctrl+c')
    assert wait_until(lambda: clipboard_text() not in (None, '-') and clipboard_text(),
                      what='a copy') == 'x\n```bash\nls\n```'
    inp.key('ctrl+a')
    inp.key('delete')
    set_clipboard('```sh\npwd\n```')
    inp.key('ctrl+v')
    wait_until(lambda: len(run_buttons(note)) == 1, what='Run on the pasted block')


def test_W10_run_on_a_block_of_blank_lines_does_nothing(app, inp):
    note = note_of(app, code('\n  \n'))
    press_run(app, note)
    settle(1.5)
    assert not os.path.exists(os.path.join(app.home, 'terminal-args'))


def test_W11_an_app_started_from_a_block_is_not_held_to_x11_on_wayland(app, inp):
    note = note_of(app, code('echo "${GDK_BACKEND-unset}" > "$HOME/env.txt"'), WAYLAND_DISPLAY='wayland-test')
    press_run(app, note)
    assert home_file(app, 'env.txt') == 'unset'


def test_W14_run_from_the_right_click_menu_runs_each_time(app, inp):
    note = note_of(app, code('echo x >> "$HOME/count.txt"'))
    note.click_text(30, 10, button=3)
    choose(app, 'Run without a terminal')
    for _ in range(2):
        note.click_text(30, 10, button=3)
        choose(app, 'Run')
    wait_until(lambda: os.path.exists(os.path.join(app.home, 'count.txt'))
               and open(os.path.join(app.home, 'count.txt')).read() == 'x\nx\n', what='two runs')


def ctrl_z_then_bg_and_disown(app, **env):
    typed(app, '^Z\nbg && disown\necho "$(jobs | wc -l) jobs" > "$HOME/jobs.txt"\n'
               'ps -o stat= -p "$(cat "$HOME/pid")" > "$HOME/state.txt"\n')
    note = note_of(app, code('sh -c \'echo $$ > "$HOME/pid"; exec sleep 60\''), terminal='pty', **env)
    press_run(app, note)
    # Stopped by Ctrl+Z, then running again in the background, its own.
    assert home_file(app, 'jobs.txt', timeout=20) == '0 jobs'
    assert home_file(app, 'state.txt', timeout=20).startswith('S')
    # Disowned, it goes on once the terminal is closed.
    home_file(app, 'terminal-out', timeout=20)
    settle(1)
    assert os.path.exists(f"/proc/{home_file(app, 'pid')}")


def test_W15_ctrl_z_stops_what_runs_and_bg_and_disown_take_it_on(app, inp):
    ctrl_z_then_bg_and_disown(app)


def test_W15_the_same_in_zsh(app, inp):
    ctrl_z_then_bg_and_disown(app, SHELL='/usr/bin/zsh')



# ---------------------------------------------------------------- runs without a terminal

def button(note, label):
    return wait_until(lambda: next((b for b in find_all(note.frame, lambda a: role(a) in ('button', 'push button'))
                                    if name(b) == label), None), what=label)


def detached(app, inp, text, terminal=True):
    """A block of text run without a terminal; its pid in ~/pid."""
    note = note_of(app, code('echo $$ > "$HOME/pid"; ' + text), terminal=terminal)
    note.click_text(30, 10, button=3)
    choose(app, 'Run without a terminal')
    press_run(app, note)
    return note, home_file(app, 'pid')


def gone(pid):
    return not os.path.exists(f'/proc/{pid}')


def leave(inp, note):
    """The pointer off the buttons, which stay pressed while on them."""
    x, y, _w, _h = note.box
    inp.move(x + 40, y + 200)
    settle(0.3)


def test_W16_a_run_without_a_terminal_shows_stop_and_stop_ends_it(app, inp):
    note, pid = detached(app, inp, 'sleep 60')
    leave(inp, note)
    inp.click(*center(button(note, 'Stop')))
    wait_until(lambda: gone(pid), what='the run to end')
    leave(inp, note)
    button(note, 'Run')                     # back, once it ended


def test_W16_a_run_that_ends_by_itself_gives_run_back(app, inp):
    note, _pid = detached(app, inp, 'sleep 1')
    leave(inp, note)
    button(note, 'Stop')
    button(note, 'Run')


def test_W17_stop_never_ends_a_run_unasked_and_force_stop_ends_one_that_goes_on(app, inp):
    note, pid = detached(app, inp, "trap '' TERM; sleep 60 & wait; sleep 60")
    leave(inp, note)
    inp.click(*center(button(note, 'Stop')))
    leave(inp, note)
    settle(3)
    assert not gone(pid)                    # asked, and left to go on
    inp.click(*center(button(note, 'Force stop')))
    wait_until(lambda: gone(pid), what='the run to end')


def test_W17_stop_ends_an_app_the_block_started_and_left(app, inp):
    note = note_of(app, code('sleep 60 & echo $! > "$HOME/pid"; disown'))
    note.click_text(30, 10, button=3)
    choose(app, 'Run without a terminal')
    press_run(app, note)
    pid = home_file(app, 'pid')
    leave(inp, note)
    inp.click(*center(button(note, 'Stop')))
    wait_until(lambda: gone(pid), what='the app to end')


def test_W18_show_output_follows_the_output_in_a_terminal(app, inp):
    note, _pid = detached(app, inp, 'echo from-the-run')
    leave(inp, note)
    button(note, 'Run')
    note.click_text(30, 10, button=3)
    choose(app, 'Show output')
    out = wait_until(lambda: 'from-the-run' in (open(os.path.join(app.home, 'terminal-out')).read()
                                               if os.path.exists(os.path.join(app.home, 'terminal-out')) else '')
                     and open(os.path.join(app.home, 'terminal-out')).read(), what='the output shown')
    assert 'ended, status 0' in out


def test_W19_a_run_whose_block_is_gone_is_stopped_from_the_tray(app, inp):
    from tests.e2e.web import tray_click, tray_menu
    note, pid = detached(app, inp, 'sleep 60')
    leave(inp, note)
    note.click_text(30, 10, button=3)
    choose(app, 'Delete code block')

    def running():
        return next((item for item in tray_menu(app) if item[1].startswith('Running')), None)
    item = wait_until(running, what='Running in the tray')
    assert item[1] == 'Running (1)'
    run_item = item[2][0]
    assert run_item[1].startswith('echo $$') and run_item[1].endswith('test')
    stop = next(i for i in run_item[2] if i[1] == 'Stop')
    tray_click(app, stop[0])
    wait_until(lambda: gone(pid), what='the run to end')
    wait_until(lambda: running() is None, what='Running gone')


def test_W19_a_run_in_a_terminal_shows_no_stop(app, inp):
    note = note_of(app, code('sleep 5'))
    press_run(app, note)
    leave(inp, note)
    settle(1)
    assert not [b for b in find_all(note.frame, lambda a: role(a) in ('button', 'push button')) if name(b) == 'Stop']



def test_W18_show_output_shows_the_last_run_alone(app, inp):
    note = note_of(app, code('n=$(( $(cat "$HOME/n" 2>/dev/null || echo 0) + 1 )); echo $n > "$HOME/n"; echo run-$n'))
    note.click_text(30, 10, button=3)
    choose(app, 'Run without a terminal')
    for count in ('1', '2'):
        press_run(app, note)
        wait_until(lambda: os.path.exists(os.path.join(app.home, 'n')) and open(os.path.join(app.home, 'n')).read().strip() == count,
                   what=f'run {count}')
        leave(inp, note)
        button(note, 'Run')
    note.click_text(30, 10, button=3)
    choose(app, 'Show output')
    out_file = os.path.join(app.home, 'terminal-out')
    out = wait_until(lambda: os.path.exists(out_file) and 'ended' in open(out_file).read() and open(out_file).read(),
                     what='the output shown')
    assert 'run-2' in out and 'run-1' not in out




def runs_files(app):
    folder = os.path.join(app.home, '.cache', 'ynote', 'runs')
    return sorted(os.listdir(folder)) if os.path.isdir(folder) else []


def test_W18_a_block_run_again_leaves_its_last_runs_output_alone(app, inp):
    note = note_of(app, code('echo x'))
    note.click_text(30, 10, button=3)
    choose(app, 'Run without a terminal')
    for _ in range(3):
        press_run(app, note)
        leave(inp, note)
        button(note, 'Run')
        settle(0.5)
    assert len(runs_files(app)) == 1, runs_files(app)


def run_button_tip(note):
    b = button(note, 'Run')
    return b.get_description() or ''


def test_W20_a_run_that_ends_in_an_error_shows_so_on_run_until_run_again(app, inp):
    note = note_of(app, code('exit 3'))
    note.click_text(30, 10, button=3)
    choose(app, 'Run without a terminal')
    press_run(app, note)
    leave(inp, note)
    wait_until(lambda: 'status 3' in run_button_tip(note), what='the error shown')
    # Fixed, and run again: the mark goes.
    x, y = note.text_point(30, 10)
    inp.click(x, y, count=3)                # the block's text, all of it
    inp.type('true')
    press_run(app, note)
    leave(inp, note)
    wait_until(lambda: 'status' not in run_button_tip(note), what='the mark gone')


def test_W20_a_run_ended_by_stop_shows_no_error(app, inp):
    note, pid = detached(app, inp, 'sleep 60')
    leave(inp, note)
    inp.click(*center(button(note, 'Stop')))
    wait_until(lambda: gone(pid), what='the run to end')
    leave(inp, note)
    settle(1)
    assert 'status' not in run_button_tip(note)



def test_W20_a_block_run_in_a_terminal_after_an_error_shows_none(app, inp):
    note = note_of(app, code('exit 3'))
    note.click_text(30, 10, button=3)
    choose(app, 'Run without a terminal')
    press_run(app, note)
    leave(inp, note)
    wait_until(lambda: run_button_tip(note) == 'Ended with status 3', what='the error shown')
    note.click_text(30, 10, button=3)
    choose(app, 'Run without a terminal')      # off: in a terminal
    press_run(app, note)
    home_file(app, 'terminal-args')
    leave(inp, note)
    wait_until(lambda: 'status' not in run_button_tip(note), what='the mark gone')
    assert runs_files(app) == []


def test_W18_a_run_going_on_as_its_block_runs_in_a_terminal_leaves_no_output_once_done(app, inp):
    note = note_of(app, code('echo $$ > "$HOME/pid"; ' + WAIT_FOR_GO))
    note.click_text(30, 10, button=3)
    choose(app, 'Run without a terminal')
    press_run(app, note)
    pid = home_file(app, 'pid')
    note.click_text(30, 10, button=3)
    choose(app, 'Run without a terminal')      # off: in a terminal
    note.click_text(30, 10, button=3)
    choose(app, 'Run')
    home_file(app, 'terminal-args')
    go(app)
    wait_until(lambda: gone(pid), what='the run to end')
    wait_until(lambda: runs_files(app) == [], what='its output gone')
    leave(inp, note)
    note.click_text(30, 10, button=3)
    assert 'Show output' not in [name(i) for i in menu_items(app)]


# A run that goes on until the test lets it end, by making ~/go.
WAIT_FOR_GO = 'while [ ! -e "$HOME/go" ]; do sleep 0.1; done'


def go(app):
    open(os.path.join(app.home, 'go'), 'w').close()


def no_terminal(text):
    """A block of shell commands run without a terminal."""
    block = code(text)
    block['attrs']['terminal'] = False
    return block


def end(pid):
    """End a run the test left going, and what it started."""
    try:
        os.killpg(int(pid), 9)
    except ProcessLookupError:
        pass


def buttons_shown(note):
    return [name(b) for b in find_all(note.frame, lambda a: role(a) in ('button', 'push button'))
            if name(b) in ('Run', 'Stop', 'Force stop')]


def test_W23_a_block_deleted_leaves_its_run_to_no_block_after_it(app, inp):
    note = note_of(app, no_terminal('echo $$ > "$HOME/pid"; sleep 60'), no_terminal('echo second'))
    press_run(app, note)
    pid = home_file(app, 'pid')
    leave(inp, note)
    button(note, 'Stop')
    note.click_text(30, 10, button=3)
    choose(app, 'Delete code block')
    leave(inp, note)
    settle(0.5)
    assert buttons_shown(note) == ['Run']       # the block after keeps its own
    assert not gone(pid)                        # going on, in the tray (W19)
    end(pid)


def test_W23_ctrl_z_bringing_back_a_block_deleted_while_its_run_goes_on_brings_the_run_back(app, inp):
    note = note_of(app, no_terminal('echo $$ > "$HOME/pid"; ' + WAIT_FOR_GO))
    press_run(app, note)
    pid = home_file(app, 'pid')
    leave(inp, note)
    button(note, 'Stop')
    note.click_text(30, 10, button=3)
    choose(app, 'Delete code block')
    leave(inp, note)
    wait_until(lambda: buttons_shown(note) == [], what='the block gone')
    inp.key('ctrl+z')
    leave(inp, note)
    button(note, 'Stop')                        # back with its block
    go(app)
    wait_until(lambda: gone(pid), what='the run to end')
    leave(inp, note)
    button(note, 'Run')
    settle(0.5)
    assert len(runs_files(app)) == 1            # its output, the block holds it again
    note.click_text(30, 10, button=3)
    assert 'Show output' in [name(i) for i in menu_items(app)]


def test_W24_the_output_of_a_block_deleted_goes(app, inp):
    note = note_of(app, no_terminal('echo x'))
    press_run(app, note)
    leave(inp, note)
    button(note, 'Run')
    wait_until(lambda: len(runs_files(app)) == 1, what='its output')
    note.click_text(30, 10, button=3)
    choose(app, 'Delete code block')
    wait_until(lambda: runs_files(app) == [], what='its output gone')


def test_W24_the_output_of_a_block_deleted_while_it_runs_goes_once_it_ends(app, inp):
    note = note_of(app, no_terminal('echo $$ > "$HOME/pid"; ' + WAIT_FOR_GO))
    press_run(app, note)
    pid = home_file(app, 'pid')
    note.click_text(30, 10, button=3)
    choose(app, 'Delete code block')
    settle(0.5)
    assert len(runs_files(app)) == 1            # followed from the tray meanwhile
    go(app)
    wait_until(lambda: gone(pid), what='the run to end')
    wait_until(lambda: runs_files(app) == [], what='its output gone')


def test_W24_the_output_of_a_note_deleted_goes(app, inp):
    note = note_of(app, no_terminal('echo x'))
    press_run(app, note)
    leave(inp, note)
    button(note, 'Run')
    wait_until(lambda: len(runs_files(app)) == 1, what='its output')
    note.press('Note menu')
    choose(app, 'Delete note')
    note.press('Delete')
    wait_until(lambda: runs_files(app) == [], what='its output gone')


def test_W25_quitting_deletes_every_runs_output_and_what_runs_goes_on(app, inp):
    note = note_of(app, no_terminal('echo $$ > "$HOME/pid"; sleep 60'))
    press_run(app, note)
    pid = home_file(app, 'pid')
    wait_until(lambda: len(runs_files(app)) == 1, what='its output')
    app.quit()
    assert runs_files(app) == []
    assert not gone(pid)
    end(pid)


def stop_web_process(app):
    """Stop the web process the pages of the notes run in, as when it
    crashes: Ynote loads them again."""
    pids = []
    for p in filter(str.isdigit, os.listdir('/proc')):
        try:
            with open(f'/proc/{p}/comm') as f:
                if f.read().startswith('WebKitWebProc'):
                    pids.append(int(p))
        except OSError:
            pass
    assert pids, 'no web process'
    for p in pids:
        os.kill(p, 9)


def test_W26_a_page_loaded_again_takes_no_run_of_before_for_its_own(app, inp):
    note = note_of(app, no_terminal('echo $$ > "$HOME/a"; sleep 60'), no_terminal('echo $$ > "$HOME/b"; sleep 60'))
    press_run(app, note)
    a = home_file(app, 'a')
    leave(inp, note)
    button(note, 'Stop')
    stop_web_process(app)
    wait_until(lambda: 'reloading' in app.output(), what='the page loaded again')
    note = WebNote(app, wait_until(lambda: app.note('test'), what='the note').frame)
    # Loaded again, the page knows no run: both blocks show Run.
    wait_until(lambda: buttons_shown(note) == ['Run', 'Run'], what='Run on both blocks')
    app.inp.click(*center(run_buttons(note)[1]))
    b = home_file(app, 'b')
    leave(inp, note)
    inp.click(*center(button(note, 'Stop')))
    wait_until(lambda: gone(b), what='the second run to end')
    settle(0.5)
    assert not gone(a)                          # the run of before goes on
    end(a)


# A terminal with a window, which the window manager stacks and focuses.
WINDOW_TERMINAL = """#!/usr/bin/env python3
import gi
gi.require_version('Gtk', '3.0')
from gi.repository import GLib, Gtk
w = Gtk.Window(title='a terminal')
w.set_default_size(400, 300)
w.move(80, 60)
w.show_all()
w.present()
GLib.timeout_add_seconds(60, Gtk.main_quit)
Gtk.main()
"""


def above(inp, title):
    """Whether the window titled title is kept above, as X tells it."""
    d = inp.d
    root = d.screen().root
    for xid in root.get_full_property(d.intern_atom('_NET_CLIENT_LIST'), 0).value:
        w = d.create_resource_object('window', xid)
        name = w.get_full_property(d.intern_atom('_NET_WM_NAME'), 0)
        if name and name.value.decode() == title:
            state = w.get_full_property(d.intern_atom('_NET_WM_STATE'), 0)
            return bool(state) and d.intern_atom('_NET_WM_STATE_ABOVE') in state.value
    return None


def test_W21_a_terminal_comes_up_over_a_note_on_top_which_is_on_top_again_once_back(app, inp):
    from tests.e2e.test_window import stacking
    bin_dir = os.path.join(app.home, 'bin')
    os.makedirs(bin_dir, exist_ok=True)
    path = os.path.join(bin_dir, 'x-terminal-emulator')
    with open(path, 'w') as f:
        f.write(WINDOW_TERMINAL)
    os.chmod(path, 0o755)
    app.env.update({'PATH': bin_dir + ':' + os.environ['PATH']})
    doc = {'type': 'doc', 'content': [code('true'), {'type': 'paragraph'}]}
    app.write_notes([{'id': 'test', 'title': 'test', 'x': 100, 'y': 80, 'w': 420, 'h': 360,
                      'doc': doc, 'on_top': True}])
    app.start()
    note = WebNote(app, app.note('test').frame)
    wait_until(lambda: above(inp, 'test'), what='the note on top')
    press_run(app, note)
    wait_until(lambda: 'a terminal' in stacking(inp)
               and stacking(inp).index('a terminal') > stacking(inp).index('test'), what='the terminal over the note')
    assert not above(inp, 'test')
    wait_until(lambda: active_title(inp) == 'a terminal', what='the terminal in use')
    note.click_text(380, 300)                 # back to the note, where the terminal is not
    wait_until(lambda: above(inp, 'test'), what='the note on top again')
    assert saved_block(app) is not None and app.saved_note('test')['on_top'] is True


# ---------------------------------------------------------------- shell commands in colors

SHELL_TEXT = ('# mount the share\nsudo mount -t cifs //h/w ~/w -o uid=$(id -u) # as me\n'
              'for f in *.log; do echo "$HOME x" | grep -v y > out 2>&1; done\nNAME=1 make -j"$(nproc)"\n'
              'build() { cd /tmp; }\nexport CC=gcc; echo CC=1')

# As Ubuntu's text editor draws them, in its Yaru scheme (note.css).
COLORS = {'keyword': '14,132,32', 'variable': '0,122,166', 'string': '159,96,4', 'comment': '146,77,139',
          'subshell': '0,0,0', 'function': '119,33,111', 'plain': None}


def color(note, block, needle, at=0):
    """The color of needle's character at at, as shown, in the code block
    whose text is block. WebKit answers some offsets with the run before
    them, so the run asked for is the one that holds the character."""
    from tests.e2e.driver import Atspi

    def found():
        for a in find_all(note.frame, lambda a: a.get_text_iface() is not None):
            try:
                if Atspi.Text.get_text(a, 0, Atspi.Text.get_character_count(a)) == block:
                    return a
            except Exception:
                pass
        return None
    acc = wait_until(found, what="the block's text")
    k = block.index(needle) + at
    for offset in (k, k + 1, k - 1):
        attrs, start, end = Atspi.Text.get_attribute_run(acc, offset, False)
        if start <= k < end:
            return attrs.get('fg-color')
    return None


def test_W22_shell_commands_are_drawn_in_colors(app, inp):
    note = note_of(app, code(SHELL_TEXT))
    # Colored once the page has drawn the block.
    wait_until(lambda: color(note, SHELL_TEXT, 'sudo') == COLORS['keyword'], what='the colors')
    want = {('# mount', 0): 'comment', ('# as me', 3): 'comment', ('sudo', 0): 'keyword', ('mount -t', 0): 'plain',
            ('-t cifs', 0): 'plain', ('//h/w', 0): 'keyword', ('//h/w', 3): 'keyword', ('h/w', 0): 'plain',
            ('$(id', 0): 'subshell', ('id -u)', 0): 'subshell', ('for f', 0): 'keyword', ('in *', 0): 'keyword',
            ('do echo', 0): 'keyword', ('echo "', 0): 'keyword', ('"$HOME', 0): 'string', ('"$HOME', 1): 'variable',
            ('$HOME x', 6): 'string', ('| grep', 0): 'keyword', ('grep', 0): 'keyword', ('2>&1', 0): 'keyword',
            ('NAME=', 0): 'variable', ('make', 0): 'keyword', ('"$(nproc)"', 0): 'string',
            ('"$(nproc)"', 3): 'subshell', ('build()', 0): 'function', ('cd /tmp', 0): 'keyword',
            ('export', 0): 'keyword', ('CC=gcc', 0): 'variable', ('CC=1', 0): 'plain'}
    got = {k: color(note, SHELL_TEXT, *k) for k in want}
    expected = {k: COLORS[v] for k, v in want.items()}
    plain = {k for k, v in want.items() if v == 'plain'}
    assert {k: v for k, v in got.items() if k not in plain} == {k: v for k, v in expected.items() if k not in plain}, got
    # Commands and options are left as they are, the code's own color.
    assert all(got[k] not in COLORS.values() or got[k] is None for k in plain), {k: got[k] for k in plain}


def test_W22_other_code_is_one_color_and_a_block_made_shell_is_colored(app, inp):
    note = note_of(app, code('echo ls', language=None))
    settle(0.5)
    assert color(note, 'echo ls', 'echo') != COLORS['keyword']
    note.click_text(30, 10, button=3)
    choose(app, 'Shell commands')
    wait_until(lambda: color(note, 'echo ls', 'echo') == COLORS['keyword'], what='the colors')
    note.click_text(30, 10, button=3)
    choose(app, 'Shell commands')
    wait_until(lambda: color(note, 'echo ls', 'echo') != COLORS['keyword'], what='the colors gone')


def test_W22_what_is_typed_is_colored_as_it_is_typed(app, inp):
    note = note_of(app, code('ls'))
    note.click_text(30, 10)
    inp.key('end')
    inp.type(' | echo "$HOME"')
    wait_until(lambda: color(note, 'ls | echo "$HOME"', '|') == COLORS['keyword']
               and color(note, 'ls | echo "$HOME"', '$HOME') == COLORS['variable'],
               what='the typing colored')


def test_W22_a_long_block_of_shell_commands_types_fast_in_one_color(app, inp):
    import time
    from tests.e2e.web import saved_note
    lines = '\n'.join(f'sudo echo "line {i}" --flag $HOME | grep -v x > out 2>&1' for i in range(3000))
    note = note_of(app, code(lines))
    note.click_text(30, 10)
    inp.key('end')
    began = time.monotonic()
    inp.type('typed fast')

    def saved():
        try:
            return 'typed fast' in saved_note(app)['doc']['content'][0]['content'][0]['text'][:200]
        except (OSError, ValueError, KeyError, IndexError):
            return False
    wait_until(saved, timeout=10, what='the typing saved')
    assert time.monotonic() - began < 5


def test_W22_a_block_of_some_hundred_shell_lines_is_colored_and_types_fast(app, inp):
    import time
    from tests.e2e.web import saved_note
    lines = '\n'.join(f'cd "src {i}" && echo $HOME/dst' for i in range(100))
    note = note_of(app, code(lines))
    wait_until(lambda: color(note, lines, 'cd') == COLORS['keyword'], what='the colors')
    note.click_text(30, 10)
    inp.key('end')
    began = time.monotonic()
    inp.type(' --verbose')

    def saved():
        try:
            return '--verbose' in saved_note(app)['doc']['content'][0]['content'][0]['text'][:100]
        except (OSError, ValueError, KeyError, IndexError):
            return False
    wait_until(saved, timeout=10, what='the typing saved')
    assert time.monotonic() - began < 3
