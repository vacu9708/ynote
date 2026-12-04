"""AG. The `ynote` commands, as an AI agent such as Claude Code runs them:
see BEHAVIORS.md. Each runs the installed command, as the agent does, with
the test's HOME, against the Ynote running there."""
import os
import subprocess

from gi.repository import GdkPixbuf

from tests.e2e.driver import name, quiet, wait_until
from tests.e2e.web import WebNote, assert_saved, saved_note, start, text_holding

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


def test_AG20_delete_asks_on_the_note_and_only_the_press_of_delete_deletes_it(app):
    start(app)
    ynote(app, 'new', 'Old log', stdin='x\n')
    note = web_note(app, 'Old log')
    asking = ynote_later(app, 'delete', 'Old log')
    note.button('Delete')
    # Keys typed in the window in use, as the next words to the agent, press nothing.
    app.inp.key('Return')
    assert asking.poll() is None and note.button('Delete')
    note.press('Cancel')
    out, err = asking.communicate(timeout=30)
    assert asking.returncode == 1 and 'cancelled' in err and not out, (out, err)
    assert saved_titled(app, 'Old log')
    asking = ynote_later(app, 'delete', 'Old log')
    note.button('Delete')
    note.press('Hide')
    out, err = asking.communicate(timeout=30)
    assert asking.returncode == 1 and 'hidden' in err, (out, err)
    wait_until(lambda: saved_titled(app, 'Old log')['hidden'], what='the note hidden by its Hide')


def test_AG21_delete_of_a_hidden_note_shows_it_for_the_question_and_hides_it_again(app):
    start(app)
    ynote(app, 'new', 'Old log', stdin='x\n')
    ynote(app, 'archive', 'Old log')
    wait_until(lambda: saved_titled(app, 'Old log')['archived'], what='archived')
    asking = ynote_later(app, 'delete', 'Old log')
    note = web_note(app, 'Old log')
    note.press('Cancel')
    asking.communicate(timeout=30)
    wait_until(lambda: not any(name(w) == 'Old log' for w in app.windows()), what='the note out of sight again')
    assert saved_titled(app, 'Old log')['archived']
    asking = ynote_later(app, 'delete', 'Old log')
    note = web_note(app, 'Old log')
    note.press('Delete')
    out, err = asking.communicate(timeout=30)
    assert asking.returncode == 0 and out == 'Deleted\n', (out, err)
    wait_until(lambda: not any(n.get('title') == 'Old log' for n in app.saved()), what='the note gone')
    assert 'No note titled' in ynote(app, 'read', 'Old log', ok=False).stderr


def test_AG22_the_package_puts_the_skill_where_claude_code_reads_the_machines_skills(app):
    ynote(app, 'install-claude-skill')
    with open(os.path.join(app.home, '.claude', 'skills', 'ynote', 'SKILL.md')) as f:
        own = f.read()
    with open('/etc/claude-code/.claude/skills/ynote/SKILL.md') as f:
        assert f.read() == own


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
