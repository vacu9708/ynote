"""AG. The `ynote` commands, as an AI agent such as Claude Code or Codex runs them:
see BEHAVIORS.md. Each runs the installed command, as the agent does, with
the test's HOME, against the Ynote running there."""
import os
import subprocess

from gi.repository import GdkPixbuf

from tests.e2e.driver import Atspi, center, extents, find_all, name, quiet, set_clipboard, settle, showing, wait_until
from tests.e2e.web import WebNote, assert_saved, saved_note, start, text_holding, text_shown

# A note with what a note holds, as `ynote read` writes it.
BRING_UP = '''# Camera bring-up

Serializer **chip A** over `I2C`, see [the log](file:///var/log/serdes.log).

- [ ] Check the link lock
- [x] Flash the board
  1. Recovery mode
  2. Flash
     ```bash
     sudo ./flash.sh
     ```

> Power the deserializer first.

```bash title="Build" collapsed
bitbake core-image-minimal
```

```bash
ls /dev/video*
```

---

<details>
<summary>Registers</summary>

```bash title="Dump"
i2cdump -y 7 0x40
```

| Register | Value |
| --- | --- |
| 0x10 | 0x31<br>- set by the BSP |

</details>

<details open>
<summary>Open one</summary>

Text inside.

</details>
'''


def ynote(app, *args, stdin=None, ok=True):
    """Run `ynote args`, stdin as its input, as the agent does: its result,
    which succeeded when ok."""
    done = subprocess.run(app.command + list(args), input=stdin, capture_output=True, text=True,
                          timeout=60, cwd=app.home, env=dict(os.environ, HOME=app.home, **app.env))
    assert (done.returncode == 0) == ok, (done.returncode, done.stdout, done.stderr)
    return done


def ynote_later(app, *args):
    """Start `ynote args`, which waits for an answer, as a process to finish."""
    return subprocess.Popen(app.command + list(args), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            text=True, cwd=app.home, env=dict(os.environ, HOME=app.home, **app.env))


def finished(process):
    """What a process started by ynote_later() printed, once it is done; the
    tests' events pumped meanwhile, as the clipboard they hold is served."""
    wait_until(lambda: process.poll() is not None, timeout=30, what='the command to finish')
    return process.stdout.read(), process.stderr.read()


def reply_box(note, shown=True):
    """The reply box of `ynote wait`, once it shows, or None once it does not."""
    def box():
        found = [a for a in find_all(note.frame, lambda a: name(a) == 'Reply') if showing(a)]
        if shown:
            return found[0] if found else None
        return not found
    return wait_until(box, what='the reply box' if shown else 'the reply box gone')


def web_note(app, title):
    """The note titled title, ready to be clicked into."""
    note = WebNote(app, app.note(title).frame)
    note.wait_for_editor()
    return note


def image_file(app, name='board.png'):
    path = os.path.join(app.home, name)
    pb = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, False, 8, 60, 30)
    pb.fill(0x22aa44ff)
    pb.savev(path, 'png', [], [])
    return path


def saved_titled(app, title):
    return wait_until(lambda: next((n for n in app.saved() if n.get('title') == title), None),
                      what=f'a saved note {title!r}')


def code_blocks(node):
    found = []
    for child in node.get('content') or []:
        if child['type'] == 'code_block':
            found.append(child)
        found.extend(code_blocks(child))
    return found


def test_AG1_a_note_made_from_markdown_reads_back_as_the_same_markdown(app):
    start(app)
    note_id = ynote(app, 'new', 'Camera bring-up', stdin=BRING_UP).stdout.strip()
    app.note('Camera bring-up')
    assert ynote(app, 'read', 'Camera bring-up').stdout == BRING_UP
    assert ynote(app, 'read', note_id).stdout == BRING_UP


def test_AG2_what_read_gives_written_back_leaves_the_note_as_it_was(app):
    start(app)
    ynote(app, 'new', 'Camera bring-up', stdin=BRING_UP)
    before = saved_titled(app, 'Camera bring-up')['doc']
    ynote(app, 'write', 'Camera bring-up', stdin=ynote(app, 'read', 'Camera bring-up').stdout)
    app.quit()
    assert saved_titled(app, 'Camera bring-up')['doc'] == before


def test_AG3_an_image_file_written_shows_from_a_copy_and_reads_as_that_copy(app):
    start(app)
    path = image_file(app)
    ynote(app, 'append', 'test', stdin=f'The board:\n\n![board]({path})\n')
    images = os.path.join(app.conf, 'images')
    copy = wait_until(lambda: next(iter(os.listdir(images)), None) if os.path.isdir(images) else None,
                      what='the image copied')
    assert ynote(app, 'read', 'test').stdout.endswith(f'![board]({images}/{copy})\n')
    assert_saved(app, "paragraph('The board:') paragraph() paragraph(image()) paragraph()")


def test_AG4_a_path_written_as_a_link_is_a_link_to_that_file_or_folder(app):
    start(app)
    folder = os.path.join(app.home, 'logs')
    os.makedirs(folder)
    image_file(app)
    ynote(app, 'append', 'test', stdin='[logs](logs) and [the image](./board.png)\n')

    def links():
        return [m['attrs']['href'] for block in saved_note(app)['doc']['content']
                for node in block.get('content') or [] for m in node.get('marks') or []
                if m['type'] == 'link']
    wait_until(lambda: links() == [f'file://{folder}/', f'file://{app.home}/board.png'],
               what='the links saved')


def test_AG5_replace_changes_the_text_there_once_in_the_open_note_and_one_undo_takes_it_back(app):
    note = start(app)
    app.inp.type('Run make -j8 now')
    assert_saved(app, "paragraph('Run make -j8 now')")
    ynote(app, 'replace', 'test', 'make -j8', 'make -j16')
    assert_saved(app, "paragraph('Run make -j16 now')")
    text_holding(note, 'make -j16')
    note.click_text(0, 10)
    app.inp.key('ctrl+z')
    assert_saved(app, "paragraph('Run make -j8 now')")


def test_AG6_replace_of_text_there_twice_or_not_at_all_changes_nothing_and_says_so(app):
    start(app)
    app.inp.type('make and make')
    assert_saved(app, "paragraph('make and make')")
    assert 'holds that text 2 times' in ynote(app, 'replace', 'test', 'make', 'ninja', ok=False).stderr
    assert 'does not hold' in ynote(app, 'replace', 'test', 'cmake', 'ninja', ok=False).stderr
    assert_saved(app, "paragraph('make and make')")


def test_AG7_code_changes_a_titled_code_block_in_a_hidden_note_where_it_is(app):
    start(app)
    ynote(app, 'new', 'Camera bring-up', stdin=BRING_UP)
    ynote(app, 'hide', 'Camera bring-up')
    ynote(app, 'code', 'Camera bring-up', 'Dump', stdin='i2cdump -y 7 0x40\ni2cdump -y 7 0x48\n')

    def dump():
        note = saved_titled(app, 'Camera bring-up')
        block = next(b for b in code_blocks(note['doc']) if b['attrs'].get('title') == 'Dump')
        return note, block
    wait_until(lambda: dump()[1]['content'][0]['text'] == 'i2cdump -y 7 0x40\ni2cdump -y 7 0x48',
               what='the code changed')
    note, block = dump()
    assert note['hidden']
    build = next(b for b in code_blocks(note['doc']) if b['attrs'].get('title') == 'Build')
    assert build['attrs']['collapsed'] and build['content'][0]['text'] == 'bitbake core-image-minimal'


def test_AG8_notes_lists_every_note_and_find_the_lines_that_hold_the_text(app):
    start(app)
    ynote(app, 'new', 'Camera bring-up', stdin=BRING_UP)
    ynote(app, 'new', 'Yocto', stdin='bitbake **world**\n')
    ynote(app, 'hide', 'Yocto')
    lines = ynote(app, 'notes').stdout.splitlines()
    assert sorted(line.split('\t')[1:3] for line in lines) == [
        ['hidden', 'Yocto'], ['shown', 'Camera bring-up'], ['shown', 'test']]
    found = [line.split('\t')[1:] for line in ynote(app, 'find', 'BITBAKE').stdout.splitlines()]
    assert found == [['Camera bring-up', 'bitbake core-image-minimal'], ['Yocto', 'bitbake **world**']] \
        or found == [['Yocto', 'bitbake **world**'], ['Camera bring-up', 'bitbake core-image-minimal']]


def test_AG9_rename_hide_and_show(app):
    start(app)
    ynote(app, 'rename', 'test', 'Yocto')
    app.note('Yocto')
    ynote(app, 'hide', 'Yocto')
    wait_until(lambda: not any(name(w) == 'Yocto' for w in app.windows()), what='the note hidden')
    assert saved_titled(app, 'Yocto')['hidden']
    ynote(app, 'show', 'Yocto')
    app.note('Yocto')


def test_AG10_a_title_two_notes_have_is_refused_and_an_id_names_one(app):
    start(app)
    first = ynote(app, 'new', 'Log', stdin='one\n').stdout.strip()
    ynote(app, 'new', 'Log', stdin='two\n')
    assert '2 notes are titled' in ynote(app, 'read', 'Log', ok=False).stderr
    assert ynote(app, 'read', first).stdout == 'one\n'


def test_AG11_with_ynote_not_running_a_command_says_so(app):
    assert 'Ynote is not running' in ynote(app, 'notes', ok=False).stderr


def test_AG12_install_claude_skill_puts_the_skill_into_claude_codes_skills(app):
    out = ynote(app, 'install-claude-skill').stdout
    skill = os.path.join(app.home, '.claude', 'skills', 'ynote', 'SKILL.md')
    assert skill in out
    with open(skill) as f:
        assert f.read().startswith('---\nname: ynote\n')


def test_AG12b_install_codex_skill_puts_the_skill_into_codexs_skills(app):
    out = ynote(app, 'install-codex-skill').stdout
    skill = os.path.join(app.home, '.agents', 'skills', 'ynote', 'SKILL.md')
    assert skill in out
    with open(skill) as f:
        assert f.read().startswith('---\nname: ynote\n')


def test_AG13_a_note_made_or_shown_leaves_the_keys_to_the_window_in_use(app):
    start(app)
    ynote(app, 'new', 'Yocto', stdin='bitbake\n')
    app.note('Yocto')
    app.inp.type('abc')
    assert_saved(app, "paragraph('abc')")
    ynote(app, 'hide', 'Yocto')
    ynote(app, 'show', 'Yocto')
    app.note('Yocto')
    app.inp.type('def')
    assert_saved(app, "paragraph('abcdef')")


def test_AG14_a_typed_list_in_a_table_cell_and_bold_ending_in_a_space_change_through_markdown(app):
    import json
    from tests.e2e.test_tables import cells, one
    note = one(app)
    app.inp.key('ctrl+b')
    app.inp.type('big ')
    app.inp.key('ctrl+b')
    app.inp.type('end')
    app.inp.click(*cells(note)[4])
    app.inp.key('end')
    app.inp.key('Return')
    app.inp.type('- y')
    wait_until(lambda: 'bullet_list' in str(saved_note(app)['doc']), what='a list in the cell')
    before = json.dumps(saved_note(app)['doc'])
    assert 'end' in before and 'fin' not in before
    ynote(app, 'replace', 'test', 'end', 'fin')
    wait_until(lambda: json.dumps(saved_note(app)['doc']) == before.replace('end', 'fin'),
               what='the note with fin, as it was else')


def test_AG15_replace_all_changes_the_text_at_every_place_in_one_undo_step(app):
    start(app)
    ynote(app, 'new', 'Log', stdin='- ssh alpha\n- scp alpha:/tmp\n\n`alpha`\n')
    note = web_note(app, 'Log')
    assert 'holds that text 3 times' in ynote(app, 'replace', 'Log', 'alpha', 'beta', ok=False).stderr
    ynote(app, 'replace', '--all', 'Log', 'alpha', 'beta')
    wait_until(lambda: ynote(app, 'read', 'Log').stdout == '- ssh beta\n- scp beta:/tmp\n\n`beta`\n',
               what='all three changed')
    note.click_text(200, 10)
    app.inp.key('ctrl+z')
    wait_until(lambda: ynote(app, 'read', 'Log').stdout == '- ssh alpha\n- scp alpha:/tmp\n\n`alpha`\n',
               what='one undo takes all back')


def test_AG16_insert_puts_markdown_after_or_before_the_block_that_starts_with_a_line(app):
    start(app)
    ynote(app, 'new', 'Notes', stdin='# Build\n\nmake\n\n# Flash\n\nflash\n')
    ynote(app, 'insert', 'Notes', '--after', '# Build', stdin='**Check the clock first**\n')
    ynote(app, 'insert', 'Notes', '--before', '# Flash', stdin='- [ ] unplug\n')
    wait_until(lambda: '- [ ] unplug' in ynote(app, 'read', 'Notes').stdout, what='both put in')
    assert ynote(app, 'read', 'Notes').stdout == '# Build\n**Check the clock first**\n\nmake\n\n- [ ] unplug\n# Flash\n\nflash\n'
    assert 'No block of the note starts' in ynote(app, 'insert', 'Notes', '--after', 'nope', stdin='x\n', ok=False).stderr
    ynote(app, 'append', 'Notes', stdin='# Build\n')
    assert '2 blocks of the note start' in ynote(app, 'insert', 'Notes', '--after', '# Build', stdin='x\n',
                                                 ok=False).stderr


def test_AG17_archive_puts_a_note_in_the_archive_and_show_takes_it_out(app):
    start(app)
    ynote(app, 'new', 'Old log', stdin='x\n')
    app.note('Old log')
    ynote(app, 'archive', 'Old log')
    wait_until(lambda: not any(name(w) == 'Old log' for w in app.windows()), what='the note gone')
    assert saved_titled(app, 'Old log')['archived']
    assert ynote(app, 'info', 'Old log').stdout.splitlines()[2] == 'state\tarchived'
    ynote(app, 'show', 'Old log')
    app.note('Old log')
    note = saved_titled(app, 'Old log')
    assert not note['archived'] and not note['hidden']


def test_AG18_current_is_the_note_last_in_use_with_its_selection_or_the_line_at_the_caret(app):
    start(app)
    ynote(app, 'new', 'Yocto', stdin='bitbake core-image\n\nsecond line')
    note = web_note(app, 'Yocto')
    # A note made by a command has no focus: its title bar is clicked first.
    x, y, _w, _h = note.box
    app.inp.click(x + 100, y + 15)
    quiet()
    note.click_text(0, 10)
    app.inp.key('ctrl+End')
    done = ynote(app, 'current').stdout.splitlines()
    assert done == [saved_titled(app, 'Yocto')['id'] + '\tYocto', 'line at the caret:', 'second line']
    app.inp.key('ctrl+a')
    done = ynote(app, 'current').stdout.splitlines()
    assert done[1:] == ['selected:', 'bitbake core-image', '', 'second line']


def test_AG18b_current_finds_the_selection_in_another_note_than_the_one_last_in_use(app):
    start(app)
    ynote(app, 'new', 'Yocto', stdin='bitbake core-image\n')
    ynote(app, 'new', 'Kernel', stdin='make menuconfig\n')
    yocto, kernel = web_note(app, 'Yocto'), web_note(app, 'Kernel')
    # Notes made by a command have no focus: a title bar is clicked first.
    for note in (yocto, kernel):
        x, y, _w, _h = note.box
        app.inp.click(x + 100, y + 15)
        quiet()
    yocto.click_text(0, 10)
    app.inp.key('ctrl+a')
    # Kernel is clicked last: it is the note last in use, with only a caret.
    x, y, _w, _h = kernel.box
    app.inp.click(x + 100, y + 15)
    quiet()
    kernel.click_text(0, 10)
    done = ynote(app, 'current').stdout.splitlines()
    assert done == [saved_titled(app, 'Yocto')['id'] + '\tYocto', 'selected:', 'bitbake core-image']
    # With no selection anywhere, the line at the caret of the note last in use.
    # (End after each click, so quick clicks in one place are not a double click.)
    for note in (kernel, yocto, kernel):
        note.click_text(0, 10)
        app.inp.key('End')
        quiet()
    done = ynote(app, 'current').stdout.splitlines()
    assert done == [saved_titled(app, 'Kernel')['id'] + '\tKernel', 'line at the caret:', 'make menuconfig']


def test_AG19_set_pins_collapses_colors_and_sizes_a_note_and_info_says_how_it_is(app):
    start(app)
    ynote(app, 'new', 'Yocto', stdin='bitbake\n')
    app.note('Yocto')
    ynote(app, 'set', 'Yocto', '--pin', '--collapse', '--color', 'green', '--font-size', '20')
    wait_until(lambda: saved_titled(app, 'Yocto')['on_top'] and saved_titled(app, 'Yocto')['collapsed'],
               what='pinned and collapsed')
    note = saved_titled(app, 'Yocto')
    assert (note['color'], note['font_size']) == ('green', 20)
    info = dict(line.split('\t') for line in ynote(app, 'info', 'Yocto').stdout.splitlines())
    assert (info['pinned'], info['collapsed'], info['color'], info['font_size']) == ('true', 'true', 'green', '20')
    ynote(app, 'set', 'Yocto', '--unpin', '--expand')
    wait_until(lambda: not saved_titled(app, 'Yocto')['on_top'] and not saved_titled(app, 'Yocto')['collapsed'],
               what='unpinned and expanded')
    assert 'No color' in ynote(app, 'set', 'Yocto', '--color', 'red', ok=False).stderr
    assert 'text size is' in ynote(app, 'set', 'Yocto', '--font-size', '99', ok=False).stderr


def test_AG20_delete_deletes_a_note_for_good_at_once_whether_it_is_shown_hidden_or_archived(app):
    start(app)
    ynote(app, 'new', 'Old log', stdin='x\n')
    ynote(app, 'new', 'Older log', stdin='y\n')
    ynote(app, 'archive', 'Older log')
    assert ynote(app, 'delete', 'Old log').stdout == 'Deleted\n'
    assert ynote(app, 'delete', 'Older log').stdout == 'Deleted\n'
    wait_until(lambda: not any(n.get('title') in ('Old log', 'Older log') for n in app.saved()), what='the notes gone')
    assert not any(name(w) == 'Old log' for w in app.windows())
    assert 'No note titled' in ynote(app, 'read', 'Old log', ok=False).stderr


def test_AG22_the_package_puts_the_skill_where_claude_code_and_codex_read_the_machines_skills(app):
    ynote(app, 'install-claude-skill')
    with open(os.path.join(app.home, '.claude', 'skills', 'ynote', 'SKILL.md')) as f:
        own = f.read()
    for folder in ('/etc/claude-code/.claude/skills', '/etc/codex/skills'):
        with open(os.path.join(folder, 'ynote', 'SKILL.md')) as f:
            assert f.read() == own, folder


def info_of(app, note):
    """What `ynote info` says of a note, by name."""
    return dict(line.split('\t') for line in ynote(app, 'info', note).stdout.splitlines())


def geometry(note):
    return note['x'], note['y'], note['w'], note['h']


def test_AG23_set_puts_a_note_at_a_place_and_sizes_it_and_info_says_where_it_is(app):
    start(app)
    ynote(app, 'new', 'Yocto', stdin='bitbake\n')
    app.note('Yocto')
    ynote(app, 'set', 'Yocto', '--size', '500', '400', '--at', '120', '90')
    wait_until(lambda: geometry(saved_titled(app, 'Yocto')) == (120, 90, 500, 400), what='the place and size')
    info = info_of(app, 'Yocto')
    assert [info[k] for k in ('x', 'y', 'width', 'height')] == ['120', '90', '500', '400']
    assert len(info['work_area'].split()) == 4
    assert 'at least 180' in ynote(app, 'set', 'Yocto', '--size', '100', '100', ok=False).stderr


def test_AG24_snap_puts_a_note_in_a_column_or_a_corner_as_alt_and_the_arrows_do(app):
    start(app)
    ynote(app, 'new', 'Yocto', stdin='bitbake\n')
    app.note('Yocto')
    ax, ay, aw, ah = (int(v) for v in info_of(app, 'Yocto')['work_area'].split())
    ynote(app, 'set', 'Yocto', '--snap', 'top-right')
    wait_until(lambda: saved_titled(app, 'Yocto')['x'] == ax + aw // 2, what='the right column')
    note = saved_titled(app, 'Yocto')
    assert (note['y'], note['w']) == (ay, aw // 2)


def test_AG25_notes_made_by_commands_line_up_beside_the_one_in_use_not_pile_up(app):
    start(app)
    ynote(app, 'new', 'First', stdin='one\n')
    ynote(app, 'new', 'Second', stdin='two\n')
    test = saved_titled(app, 'test')
    first, second = saved_titled(app, 'First'), saved_titled(app, 'Second')
    assert (first['w'], first['h']) == (420, 340) == (second['w'], second['h'])
    # Each right of the one before, none over another.
    assert first['x'] >= test['x'] + test['w'] and second['x'] >= first['x'] + first['w']


def test_AG26_a_new_note_takes_a_size_a_snap_or_a_place_beside_another_note(app):
    start(app)
    ynote(app, 'new', 'Big', '--size', '600', '300', stdin='x\n')
    wait_until(lambda: (saved_titled(app, 'Big')['w'], saved_titled(app, 'Big')['h']) == (600, 300),
               what='its size')
    ynote(app, 'new', 'Right', '--snap', 'right', stdin='x\n')
    ax, _ay, aw, _ah = (int(v) for v in info_of(app, 'Right')['work_area'].split())
    wait_until(lambda: saved_titled(app, 'Right')['x'] == ax + aw // 2, what='the right column')
    ynote(app, 'new', 'Next', '--beside', 'Big', stdin='x\n')
    big, nxt = saved_titled(app, 'Big'), saved_titled(app, 'Next')
    assert nxt['x'] >= big['x'] + big['w'] or nxt['x'] + nxt['w'] <= big['x']


def test_AG28_select_points_at_text_scrolls_to_it_and_current_reads_it_back(app):
    from tests.e2e.driver import Atspi
    start(app)
    lines = [f'line {i}' for i in range(120)] + ['bitbake core-image', 'tail']
    ynote(app, 'new', 'Long', '--size', '420', '300', stdin='\n'.join(lines) + '\n')
    app.note('Long')
    ynote(app, 'select', 'Long', 'bitbake core-image')

    def where():
        acc, at = text_holding(WebNote(app, app.note('Long').frame), 'bitbake core-image')
        return Atspi.Text.get_character_extents(acc, at, Atspi.CoordType.SCREEN).y
    box = app.note('Long').box()
    wait_until(lambda: box[1] <= where() <= box[1] + box[3], what='the text scrolled into view')
    # `current` reads the note in use: its title bar is clicked first, which leaves what is pointed at.
    x, y = box[:2]
    app.inp.click(x + 100, y + 15)
    quiet()
    assert ynote(app, 'current').stdout.splitlines()[1:] == ['selected:', 'bitbake core-image']
    # More than one place needs --nth; a range runs to the end of --to.
    assert 'places' in ynote(app, 'select', 'Long', 'line 1', ok=False).stderr
    ynote(app, 'select', 'Long', 'line 5', '--to', 'line 7', '--nth', '1')
    wait_until(lambda: 'line 7' in ynote(app, 'current').stdout, what='the range selected')
    assert 'not in the note' in ynote(app, 'select', 'Long', 'nothing here', ok=False).stderr
    ynote(app, 'select', 'Long', '--clear')



LESSON = '- [ ] Got it\n\nparse makes tokens\n\nrun reads them\n'


def test_AG29_wait_shows_a_reply_box_under_the_question_and_enter_sends_what_is_written(app):
    start(app)
    ynote(app, 'new', 'Lesson', stdin=LESSON)
    note = web_note(app, 'Lesson')
    waiting = ynote_later(app, 'wait', 'Lesson', '--ask', 'Does parse make sense?')
    box = reply_box(note)
    text_holding(note, 'Does parse make sense?')
    # Shown without the focus: the window in use keeps it.
    assert not note.frame.get_state_set().contains(Atspi.StateType.ACTIVE)
    app.inp.click(*center(box))
    quiet()
    app.inp.type('What is a ')
    set_clipboard('token')
    app.inp.key('ctrl+v')
    quiet()
    app.inp.type('?')
    app.inp.key('shift+enter')
    app.inp.type('Show one')
    app.inp.key('enter')
    out, err = finished(waiting)
    assert waiting.returncode == 0 and out == 'reply:\nWhat is a token?\nShow one\n', (out, err)
    reply_box(note, shown=False)


def test_AG30_a_reply_carries_what_was_selected_in_the_note_unless_it_is_left_out(app):
    start(app)
    ynote(app, 'new', 'Lesson', stdin=LESSON)
    note = web_note(app, 'Lesson')
    waiting = ynote_later(app, 'wait', 'Lesson')
    box = reply_box(note)
    # The line 'parse makes tokens' selected, then the box clicked: the
    # selection stays lit, and goes with the reply.
    acc, at = text_holding(note, 'parse makes tokens')
    ext = Atspi.Text.get_character_extents(acc, at, Atspi.CoordType.SCREEN)
    app.inp.click(ext.x + 2, ext.y + ext.height // 2)
    quiet()
    app.inp.key('shift+end')
    app.inp.click(*center(box))
    quiet()
    note.button('Leave the selection out')
    app.inp.key('enter')
    out, err = finished(waiting)
    assert out == 'reply:\n(nothing written: Enter alone)\nselected:\nparse makes tokens\n', (out, err)
    # Left out, it does not go.
    waiting = ynote_later(app, 'wait', 'Lesson')
    box = reply_box(note)
    app.inp.click(ext.x + 2, ext.y + ext.height // 2)
    quiet()
    app.inp.key('shift+end')
    app.inp.click(*center(box))
    quiet()
    note.press('Leave the selection out')
    app.inp.click(*center(box))
    app.inp.type('ok')
    app.inp.key('enter')
    out, err = finished(waiting)
    assert out == 'reply:\nok\n', (out, err)


def test_AG31_a_choice_pressed_sends_at_once_with_what_was_written_and_the_boxes_of_the_note_are_its_own(app):
    start(app)
    ynote(app, 'new', 'Lesson', stdin=LESSON)
    note = web_note(app, 'Lesson')
    waiting = ynote_later(app, 'wait', 'Lesson', '--choices', 'Got it', 'Again, slowly')
    box = reply_box(note)
    # An edit of the agent's while it waits is not the user's.
    ynote(app, 'append', 'Lesson', stdin='a note of the agent\n')
    # A note made by a command has no focus: its title bar is clicked first.
    x, y, _w, _h = note.box
    app.inp.click(x + 100, y + 15)
    quiet()
    # A box of the note ticked is the note's own, not a reply.
    note.click_text(0, 10)
    quiet()
    assert waiting.poll() is None
    acc, at = text_holding(note, 'parse makes tokens')
    ext = Atspi.Text.get_character_extents(acc, at, Atspi.CoordType.SCREEN)
    app.inp.click(ext.x + 300, ext.y + ext.height // 2)
    quiet()
    app.inp.key('end')
    app.inp.key('enter')
    app.inp.type('Why tokens?')
    text_shown(note, 'Why tokens?')
    app.inp.click(*center(box))
    app.inp.type('Slower, please')
    note.press('Again, slowly')
    out, err = finished(waiting)
    assert out == ('chose: Again, slowly\nreply:\nSlower, please\n'
                   'ticked: Got it\nadded after the line parse makes tokens:\nWhy tokens?\n'), (out, err)
    reply_box(note, shown=False)
    # A choice alone is the whole reply, and the choices go with the box.
    waiting = ynote_later(app, 'wait', 'Lesson', '--choices', 'Got it')
    reply_box(note)
    note.press('Got it')
    out, err = finished(waiting)
    # What the user changed before this wait is not told again.
    assert out == 'chose: Got it\n', (out, err)
    reply_box(note, shown=False)
    assert 'Got it' not in note.buttons()
    assert 'different words' in ynote(app, 'wait', 'Lesson', '--choices', 'a', 'a', ok=False).stderr


def test_AG32_a_wait_ends_unanswered_when_its_time_is_up_or_the_note_is_hidden(app):
    start(app)
    ynote(app, 'new', 'Lesson', stdin=LESSON)
    note = web_note(app, 'Lesson')
    out = ynote(app, 'wait', 'Lesson', '--timeout', '2', ok=False)
    assert 'did not reply within 2 seconds' in out.stderr
    reply_box(note, shown=False)
    waiting = ynote_later(app, 'wait', 'Lesson')
    reply_box(note)
    assert 'already' in ynote(app, 'wait', 'Lesson', ok=False).stderr
    ynote(app, 'hide', 'Lesson')
    out, err = finished(waiting)
    assert waiting.returncode == 1 and 'hid the note' in err, (out, err)
    ynote(app, 'show', 'Lesson')
    reply_box(web_note(app, 'Lesson'), shown=False)


def test_AG37_a_wait_has_no_time_limit_but_ends_with_its_command_and_the_box_goes(app):
    start(app)
    ynote(app, 'new', 'Lesson', stdin=LESSON)
    note = web_note(app, 'Lesson')
    # The command is stopped, as the agent stops one it no longer waits on:
    # the box goes with it, and the note can be waited on again.
    waiting = ynote_later(app, 'wait', 'Lesson')
    reply_box(note)
    waiting.kill()
    finished(waiting)
    reply_box(note, shown=False)
    waiting = ynote_later(app, 'wait', 'Lesson')
    reply_box(note)
    ynote(app, 'hide', 'Lesson')
    finished(waiting)


def test_AG33_a_small_note_waited_on_grows_to_show_its_reply_box_whole(app):
    start(app)
    ynote(app, 'new', 'Tiny', '--size', '180', '120', stdin='parse makes tokens\n')
    note = web_note(app, 'Tiny')
    ynote(app, 'set', 'Tiny', '--collapse')
    waiting = ynote_later(app, 'wait', 'Tiny', '--choices', 'Got it', 'Again, slowly', 'A choice with a long name',
                          '--ask', 'A question long enough to need more than one line '
                          'in a narrow note, and more than three lines too, so it is cut short')
    box = reply_box(note)
    wait_until(lambda: saved_titled(app, 'Tiny')['h'] >= 294 and not saved_titled(app, 'Tiny').get('collapsed'),
               what='the note grown and expanded')
    wx, wy, ww, wh = note.box
    for part in (box, note.button('Send (Enter)'), note.button('Got it'), note.button('A choice with a long name')):
        x, y, w, h = extents(part)
        assert wx <= x and x + w <= wx + ww and wy <= y and y + h <= wy + wh, (extents(part), note.box)
    app.inp.click(*center(box))
    app.inp.type('ok')
    app.inp.key('enter')
    finished(waiting)


def lit_rows(note):
    """The screen rows, from the note's top, that hold the blue an agent
    points with, in the text above the reply box: what is seen, as the
    accessibility tree reports text hidden under the box where it is."""
    from tests.e2e.driver import screenshot
    x, y, w, h = note.box
    pb = screenshot('/tmp/e2e-lit.png', (x, y, w, h))
    n, stride, data = pb.get_n_channels(), pb.get_rowstride(), pb.get_pixels()
    rows = set()
    for row in range(pb.get_height()):
        for col in range(0, pb.get_width(), 2):
            i = row * stride + col * n
            r, g, b = data[i], data[i + 1], data[i + 2]
            if abs(r - 0x8C) < 14 and abs(g - 0xC8) < 14 and b > 0xF0:
                rows.add(row)
                break
    return rows


def test_AG35_the_reply_box_shows_below_the_end_of_a_note_scrolled_to_its_end_without_hiding_it(app):
    start(app)
    lines = [f'line {i}' for i in range(60)] + ['the last line']
    ynote(app, 'new', 'Long', '--size', '420', '300', stdin='\n'.join(lines) + '\n')
    note = web_note(app, 'Long')
    ynote(app, 'select', 'Long', 'the last line')
    wait_until(lambda: lit_rows(note), what='the last line lit')
    waiting = ynote_later(app, 'wait', 'Long', '--ask', 'Clear?', '--choices', 'Yes')
    box = reply_box(note)
    # Still in view above the box, with its question and choices.
    wait_until(lambda: lit_rows(note), what='the last line still in view above the reply box')
    app.inp.click(*center(box))
    # What is typed in the box, making it taller, does not hide it either.
    for part in ('a', 'b', 'c'):
        app.inp.type(part)
        app.inp.key('shift+enter')
    app.inp.type('d')
    settle(0.5)
    wait_until(lambda: lit_rows(note), what='the last line in view above the taller box')
    note.press('Yes')
    finished(waiting)


def test_AG36_an_image_selected_goes_with_the_reply_and_the_box_names_it(app):
    start(app)
    path = image_file(app)
    ynote(app, 'new', 'Figure', stdin=f'The board:\n\n![board]({path})\n\nafter\n')
    note = web_note(app, 'Figure')
    shown = wait_until(lambda: next(iter(find_all(note.frame, lambda a: a.get_role_name() == 'image' and showing(a))), None),
                       what='the image shown')
    images = os.path.join(app.conf, 'images')
    copy = next(iter(os.listdir(images)))
    waiting = ynote_later(app, 'wait', 'Figure')
    box = reply_box(note)
    app.inp.click(*center(shown))
    quiet()
    app.inp.click(*center(box))
    quiet()
    # The line above the box says what is selected: the image has no text.
    def said(a):
        if not showing(a):
            return False
        try:
            text = Atspi.Text.get_text(a, 0, -1)
        except Exception:
            text = ''
        return '[image board]' in ' '.join((name(a) or '', a.get_description() or '', text or ''))
    wait_until(lambda: find_all(note.frame, said), what='the selection line naming the image')
    app.inp.key('enter')
    out, err = finished(waiting)
    assert out == f'reply:\n(nothing written: Enter alone)\nselected:\n![board]({images}/{copy})\n', (out, err)


def in_view(app, title, text):
    """Whether text in the note titled title is where the note shows it."""
    acc, at = text_holding(WebNote(app, app.note(title).frame), text)
    y = Atspi.Text.get_character_extents(acc, at, Atspi.CoordType.SCREEN).y
    _x, top, _w, height = app.note(title).box()
    return top + 34 <= y <= top + height - 34 - 12      # between its bars


def long_note(app):
    start(app)
    ynote(app, 'new', 'Long', '--size', '420', '300', stdin='\n'.join(f'line {i} of it' for i in range(60)) + '\n')
    note = web_note(app, 'Long')
    wait_until(lambda: in_view(app, 'Long', 'line 0 of it'), what='the note at its top')
    return note


def test_AG38_a_note_scrolls_to_what_a_command_last_wrote_below_or_above(app):
    long_note(app)
    ynote(app, 'append', 'Long', stdin='written below\n')
    wait_until(lambda: in_view(app, 'Long', 'written below'), what='the text appended in view')
    ynote(app, 'replace', 'Long', 'line 3 of it', 'changed above')
    wait_until(lambda: in_view(app, 'Long', 'changed above'), what='the text changed above in view')
    # Taller than the note: from its start.
    ynote(app, 'append', 'Long', stdin='\n'.join(f'step {i} of all' for i in range(40)) + '\n')
    wait_until(lambda: in_view(app, 'Long', 'step 0 of all'), what='the start of a long text in view')
    # In a closed section, which stays closed.
    ynote(app, 'append', 'Long', stdin='<details>\n<summary>Folded</summary>\n\nhidden one\n\n</details>\n')
    wait_until(lambda: in_view(app, 'Long', 'Folded'), what='the section in view')
    ynote(app, 'replace', 'Long', 'line 5 of it', 'above again')
    wait_until(lambda: in_view(app, 'Long', 'above again'), what='the text above in view')
    ynote(app, 'replace', 'Long', 'hidden one', 'hidden two')
    wait_until(lambda: in_view(app, 'Long', 'Folded'), what='the section holding the change in view')


def test_AG38b_a_note_stays_where_the_user_is_writing_as_a_command_writes_elsewhere(app):
    note = long_note(app)
    note.click_text(200, 10)
    note.wait_for_keys()
    app.inp.type(' mine')
    wait_until(lambda: 'line 0 of it mine' in ynote(app, 'read', 'Long').stdout, what='what the user wrote')
    ynote(app, 'append', 'Long', stdin='written below\n')
    text_shown(note, 'written below')
    quiet()
    assert in_view(app, 'Long', 'line 0 of it') and not in_view(app, 'Long', 'written below')
