"""AG. The `ynote` commands, as an AI agent such as Claude Code runs them:
see BEHAVIORS.md. Each runs the installed command, as the agent does, with
the test's HOME, against the Ynote running there."""
import os
import subprocess

from gi.repository import GdkPixbuf

from tests.e2e.driver import name, wait_until
from tests.e2e.web import WebNote, assert_saved, saved_note, start, text_holding

# A note with what a note holds, as `ynote read` writes it.
BRING_UP = '''# Camera bring-up

Serializer **chip A** over `I2C`, see [the log](file:///var/log/serdes.log).

- [ ] Check the link lock
- [x] Flash the board
  1. Recovery mode
  2. Flash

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
| 0x10 | 0x31 |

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
    assert_saved(app, f"paragraph('The board:') paragraph() paragraph(image()) paragraph()")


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


def test_AG14_a_note_its_markdown_does_not_keep_is_not_changed_through_it_but_append_still_adds(app):
    from tests.e2e.test_tables import cells, one
    note = one(app)
    app.inp.click(*cells(note)[4])
    app.inp.key('end')
    app.inp.key('Return')
    app.inp.type('- y')
    wait_until(lambda: 'bullet_list' in str(saved_note(app)['doc']), what='a list in the cell')
    before = saved_note(app)['doc']
    error = ynote(app, 'replace', 'test', 'x', 'z', ok=False).stderr
    assert 'does not keep' in error and 'nothing was changed' in error
    markdown = ynote(app, 'read', 'test').stdout
    assert 'does not keep' in ynote(app, 'write', 'test', stdin=markdown, ok=False).stderr
    ynote(app, 'append', 'test', stdin='z\n')
    wait_until(lambda: saved_note(app)['doc']['content'][:-2] == before['content'][:-1],
               what='the note kept with z after it')
