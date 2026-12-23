"""V. Copy and paste: see BEHAVIORS.md."""
import pytest

from tests.e2e.driver import (
    Atspi, clipboard_text, find_all, name, role, set_clipboard, settle, showing, wait_until)
from tests.e2e.web import WebNote, assert_saved, brief, choose, saved_note, start
from ynote.convert import note_doc
from ynote.config import (BULLET_MARKER, CHECKBOX_MARKER, EXPAND_CLOSED, EXPAND_END, EXPAND_OPEN,
                          IMAGE_ANCHOR, QUOTE_MARKER)
from ynote.markdown import to_markdown



# A note with every kind of content, in the old format.
TEXT = '\n'.join(['Title', 'a b c', BULLET_MARKER + 'item', '\t' + BULLET_MARKER + 'sub',
                  CHECKBOX_MARKER + 'todo', QUOTE_MARKER + 'q', '---', 'ls',
                  EXPAND_OPEN + 'More', 'inside', EXPAND_END, IMAGE_ANCHOR])
FIELDS = dict(heading_ranges=[[0, 5]], bold_ranges=[[8, 9]], backtick_ranges=[[10, 11]],
              code_ranges=[[TEXT.index('ls'), TEXT.index('ls') + 2]],
              tables=[{'offset': len(TEXT) - 1, 'rows': [[{'text': 'k'}, {'text': 'v'}],
                                                        [{'text': 'a|b'}, {'text': 'c'}]]}])


def blocks_of_note():
    """The blocks the test note opens with, a line after them."""
    doc = note_doc(dict(text=TEXT, **FIELDS))
    return ' '.join(brief(b) for b in doc['content']) + ' paragraph()'


def copied(app, inp, keys='ctrl+c'):
    set_clipboard('-')
    inp.key(keys)
    return wait_until(lambda: (clipboard_text() or '-') != '-' and clipboard_text(), what='a copy')


def test_V1_copied_text_goes_to_other_apps_as_the_markdown_of_1x(app, inp):
    start(app, TEXT, **FIELDS)
    inp.key('ctrl+a')
    # Its blocks, as the note opens them, but the line after them.
    expected = to_markdown(note_doc(dict(text=TEXT, **FIELDS))['content'])
    assert copied(app, inp) == expected


def test_V2_code_alone_is_copied_as_it_is(app, inp):
    note = start(app, 'ls -l\npwd', code_ranges=[[0, 9]])
    x, y = note.text_point(26, 30)
    inp.click(x, y, count=3)
    assert copied(app, inp) == 'ls -l\npwd'


def two_notes(app, text='', **fields):
    app.write_notes([
        dict({'id': 'test', 'title': 'test', 'text': text, 'x': 100, 'y': 80, 'w': 420, 'h': 420}, **fields),
        {'id': 'other', 'title': 'other', 'text': '', 'x': 560, 'y': 80, 'w': 420, 'h': 420}])
    app.start()
    return WebNote(app, app.note('test').frame), WebNote(app, app.note('other').frame)


def test_V3_a_paste_into_another_note_keeps_everything(app, inp):
    first, other = two_notes(app, TEXT, **FIELDS)
    first.click_text(10, 8)
    inp.key('ctrl+a')
    copied(app, inp)
    other.click_text(10, 8)
    inp.key('ctrl+v')
    assert_saved(app, blocks_of_note(), note_id='other')


def test_V4_once_another_app_copies_its_text_is_pasted(app, inp):
    start(app, 'mine')
    inp.key('ctrl+a')
    copied(app, inp)
    set_clipboard('theirs')
    inp.key('end')
    inp.key('ctrl+v')
    assert_saved(app, "paragraph('minetheirs')")


def test_V5_markdown_from_another_app_pastes_in_with_its_formats(app, inp):
    start(app, '')
    set_clipboard('# Head\n\n**b** and `c`\n\n- [x] done\n\n| k |\n| --- |\n| v |')
    inp.key('ctrl+v')
    # The blank lines between blocks stay, but the one before a table, which
    # Markdown needs, as before a divider.
    assert_saved(app, "heading('Head') paragraph() paragraph('b'[strong] ' and ' 'c'[code]) paragraph() "
                      "bullet_list(done(paragraph('done'))) "
                      "table(table_row(table_header(paragraph('k'))) table_row(table_cell(paragraph('v')))) "
                      "paragraph()")


def test_V12_a_numbered_list_copies_out_numbered_and_pastes_back_as_one(app, inp):
    n = '\u2062 '
    start(app, f'{n}one\n\t{n}sub\n\t{n}sub2\n{n}two')
    inp.key('ctrl+a')
    markdown = copied(app, inp)
    # A nested item is indented to its parent's text, as Markdown reads it.
    assert markdown == '1. one\n   1. sub\n   2. sub2\n2. two'
    inp.key('ctrl+a')
    inp.key('delete')
    set_clipboard(markdown)
    inp.key('ctrl+v')
    assert_saved(app, "ordered_list(list_item(paragraph('one') ordered_list(list_item(paragraph('sub')) "
                      "list_item(paragraph('sub2')))) list_item(paragraph('two')))", last_line=False)


def test_V6_a_list_pasted_after_text_starts_a_line_of_its_own(app, inp):
    start(app, 'text ')
    set_clipboard('- one\n- two')
    inp.key('ctrl+v')
    assert_saved(app, "paragraph('text ') bullet_list(list_item(paragraph('one')) "
                      "list_item(paragraph('two'))) paragraph()")


def test_V7_ctrl_shift_v_pastes_the_text_alone(app, inp):
    start(app, '')
    set_clipboard('**not bold**\n- not a list')
    inp.key('ctrl+shift+v')
    assert_saved(app, "paragraph('**not bold**') paragraph('- not a list')")


def test_V7b_ctrl_shift_v_pastes_what_a_note_copied_as_its_text_alone(app, inp):
    start(app, f'a bold ls\n{BULLET_MARKER}one', bold_ranges=[[2, 6]], backtick_ranges=[[7, 9]])
    inp.key('ctrl+a')
    assert copied(app, inp) == 'a **bold** `ls`\n- one'
    inp.key('ctrl+shift+v')
    assert_saved(app, "paragraph('a bold ls') paragraph('one')", last_line=False)


def test_V8_cut_and_paste_brings_everything_back(app, inp):
    start(app, TEXT, **FIELDS)
    inp.key('ctrl+a')
    copied(app, inp, 'ctrl+x')
    assert_saved(app, 'paragraph()')
    inp.key('ctrl+v')
    assert_saved(app, blocks_of_note())


def test_V9_markdown_pasted_into_code_stays_as_it_is(app, inp):
    note = start(app, 'x', code_ranges=[[0, 1]])
    note.click_text(30, 8)
    inp.key('end')
    set_clipboard('**a** `b`')
    inp.key('ctrl+v')
    settle(0.3)
    assert_saved(app, "code_block('x**a** `b`') paragraph()")


def test_V11_a_table_copied_in_a_note_pastes_into_code_as_markdown(app, inp):
    rows = [[{'text': 'k'}, {'text': 'v'}], [{'text': 'a'}, {'text': 'b'}]]
    app.write_notes([
        {'id': 'test', 'title': 'test', 'text': '\ufffc', 'tables': [{'offset': 0, 'rows': rows}],
         'x': 100, 'y': 80, 'w': 420, 'h': 420},
        {'id': 'other', 'title': 'other', 'text': 'x', 'code_ranges': [[0, 1]],
         'x': 560, 'y': 80, 'w': 420, 'h': 420}])
    app.start()
    first, other = WebNote(app, app.note('test').frame), WebNote(app, app.note('other').frame)
    first.click_text(10, 8)
    inp.key('ctrl+a')
    table = copied(app, inp)
    assert table == '| k | v |\n| --- | --- |\n| a | b |'
    other.click_text(30, 8)
    inp.key('end')
    inp.key('ctrl+v')
    assert_saved(app, f"code_block({'x' + table!r}) paragraph()", note_id='other')


def test_V10_copy_as_markdown_copies_the_whole_note(app, inp):
    start(app, 'Title\nbody', heading_ranges=[[0, 5]])
    assert copied(app, inp, 'ctrl+shift+m') == '# Title\nbody'


def test_V13_lines_copied_from_inside_an_expand_go_out_as_those_lines(app, inp):
    start(app, '\n'.join([EXPAND_OPEN + 'Title', 'one', 'two', EXPAND_END, 'after']), at=(200, 10))
    inp.key('down')
    inp.key('home')
    inp.key('shift+down')
    inp.key('shift+end')
    assert copied(app, inp) == 'one\ntwo'
    inp.key('ctrl+end')
    inp.key('ctrl+v')
    assert_saved(app, "expand(expand_title('Title') paragraph('one') paragraph('two')) "
                      "paragraph('afterone') paragraph('two')", last_line=False)


@pytest.mark.parametrize('depth', [1, 2])
def test_V14_a_word_copied_in_code_in_an_expand_pastes_back_as_that_word(app, inp, depth):
    code = 'git toolchain'
    text = ''.join(EXPAND_OPEN + t + '\n' for t in 'AB'[:depth])
    at = len(text)
    text += code + ''.join('\n' + EXPAND_END for _ in range(depth))
    start(app, text, at=(200, 10), code_ranges=[[at, at + len(code)]])
    for _ in range(depth):
        inp.key('down')
    inp.key('end')
    inp.key('ctrl+shift+left')
    assert copied(app, inp) == 'toolchain'
    inp.key('end')
    inp.key('ctrl+v')
    inner = "code_block('git toolchaintoolchain')"
    for t in 'AB'[:depth][::-1]:
        inner = f"expand(expand_title('{t}') {inner})"
    assert_saved(app, inner, last_line=False)



# An open expand, and a folded one right after it.
TWO_EXPANDS = '\n'.join([EXPAND_OPEN + 'Window', 'ls', EXPAND_END, EXPAND_CLOSED + 'Linux', 'x', EXPAND_END])
BOTH = "expand(expand_title('Window') paragraph('ls')) expand[closed](expand_title('Linux') paragraph('x'))"


def select_to_the_next_expand(app, inp):
    """From the first expand's title start down to the start of the next's."""
    start(app, TWO_EXPANDS, at=(200, 10))
    inp.key('ctrl+home')
    inp.key('shift+down')
    inp.key('shift+down')


def test_V15_a_copy_ending_at_an_expands_title_leaves_that_expand_out(app, inp):
    select_to_the_next_expand(app, inp)
    assert copied(app, inp) == '<details open>\n<summary>Window</summary>\n\nls\n\n</details>'
    inp.key('ctrl+end')
    inp.key('ctrl+v')
    assert_saved(app, BOTH + " expand(expand_title('Window') paragraph('ls'))", last_line=False)


def test_V15_a_cut_so_takes_the_expand_and_pastes_it_back_whole(app, inp):
    select_to_the_next_expand(app, inp)
    copied(app, inp, 'ctrl+x')
    assert_saved(app, "expand[closed](expand_title('Linux') paragraph('x'))", last_line=False)
    inp.key('ctrl+end')
    inp.key('ctrl+v')
    assert_saved(app, "expand[closed](expand_title('Linux') paragraph('x')) "
                      "expand(expand_title('Window') paragraph('ls'))", last_line=False)



# A table of one column, k over v, and an expand titled Linux.
KV_TABLE = "table(table_row(table_header(paragraph('k'))) table_row(table_cell(paragraph('v'))))"
LINUX = '\n'.join([EXPAND_OPEN + 'Linux', 'x', EXPAND_END])


def in_title(inp):
    """The cursor in the middle of the title Linux, the note's last block."""
    inp.key('ctrl+end')
    for key in ('up', 'up', 'end', 'left', 'left'):
        inp.key(key)


def test_V16_table_cells_pasted_in_an_expands_title_go_in_as_their_text(app, inp):
    start(app, '\n'.join(['a', IMAGE_ANCHOR, LINUX]), at=(200, 10),
          tables=[{'offset': 2, 'rows': [[{'text': 'k'}], [{'text': 'v'}]]}])
    inp.key('down')
    inp.key('shift+down')
    copied(app, inp)
    in_title(inp)
    inp.key('ctrl+v')
    assert_saved(app, "paragraph('a') " + KV_TABLE + " expand(expand_title('Link vux') paragraph('x'))",
                 last_line=False)


def test_V16_a_table_from_another_app_pasted_in_an_expands_title_goes_in_as_its_text(app, inp):
    start(app, LINUX, at=(200, 10))
    set_clipboard('| k |\n| --- |\n| v |')
    in_title(inp)
    inp.key('ctrl+v')
    assert_saved(app, "expand(expand_title('Link vux') paragraph('x'))", last_line=False)


def test_V16_an_expand_pasted_in_an_expands_title_goes_in_as_its_text(app, inp):
    select_to_the_next_expand(app, inp)
    copied(app, inp)
    inp.key('ctrl+end')
    inp.key('up')
    inp.key('end')
    inp.key('ctrl+v')
    assert_saved(app, "expand(expand_title('Window') paragraph('ls')) "
                      "expand[closed](expand_title('LinuxWindow ls') paragraph('x'))", last_line=False)


def test_V16_a_line_pasted_in_an_expands_title_keeps_its_bold(app, inp):
    start(app, 'a b\n' + LINUX, at=(200, 10), bold_ranges=[[2, 3]])
    inp.key('home')
    inp.key('shift+end')
    copied(app, inp)
    in_title(inp)
    inp.key('ctrl+v')
    assert_saved(app, "paragraph('a ' 'b'[strong]) expand(expand_title('Lina ' 'b'[strong] 'ux') paragraph('x'))",
                 last_line=False)


def test_V17_an_image_copied_alone_goes_to_other_apps_as_the_image(app, inp):
    import os
    from gi.repository import GdkPixbuf
    from tests.e2e.driver import Gdk, Gtk, pump
    images = os.path.join(app.conf, 'images')
    os.makedirs(images)
    picture = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, False, 8, 40, 30)
    picture.fill(0x3366ccff)
    picture.savev(os.path.join(images, 'pic.png'), 'png', [], [])
    start(app, 'see ' + IMAGE_ANCHOR, at=(200, 10),
          images=[{'file': 'pic.png', 'original_name': 'pic.png', 'offset': 4}])
    set_clipboard('-')
    inp.key('shift+left')
    inp.key('ctrl+c')
    clipboard = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)

    def image():
        pump()
        return clipboard.wait_is_image_available() and clipboard.wait_for_image()
    got = wait_until(image, what='the image on the clipboard')
    assert (got.get_width(), got.get_height()) == (40, 30)
    # Pasted back in a note, it is the same image, not a copy of its file.
    inp.key('end')
    inp.key('ctrl+v')
    assert_saved(app, "paragraph('see ' image() image())", last_line=False)
    files = [n['attrs']['file'] for n in saved_note(app)['doc']['content'][0]['content'] if n['type'] == 'image']
    assert files == ['pic.png', 'pic.png'], files


def test_V16_plain_lines_pasted_in_an_expands_title_go_in_on_its_line(app, inp):
    start(app, LINUX, at=(200, 10))
    set_clipboard('a\nb')
    in_title(inp)
    inp.key('ctrl+shift+v')
    assert_saved(app, "expand(expand_title('Lina bux') paragraph('x'))", last_line=False)


def test_V18_lines_copied_from_a_titles_end_go_out_without_the_title(app, inp):
    start(app, '\n'.join([EXPAND_OPEN + 'Title', 'one', 'two', EXPAND_END]), at=(200, 10))
    inp.key('shift+down')
    inp.key('shift+down')
    inp.key('shift+end')
    assert copied(app, inp) == 'one\ntwo'


def test_V19_an_item_with_a_line_break_is_copied_as_a_line_under_its_text_and_pastes_back(app, inp):
    start(app, BULLET_MARKER + 'a')
    inp.key('shift+enter')
    inp.type('b')
    inp.key('ctrl+a')
    assert copied(app, inp) == '- a  \n  b'
    inp.key('end')
    inp.key('enter')
    inp.key('enter')
    inp.key('ctrl+v')
    assert_saved(app, "bullet_list(list_item(paragraph('a' hard_break() 'b'))) paragraph() paragraph() "
                      "bullet_list(list_item(paragraph('a' hard_break() 'b')))", last_line=False)


def find_box_text(note):
    box = wait_until(lambda: next(iter(find_all(note.frame, lambda a: role(a) in ('entry', 'embedded')
                                                and name(a) == 'Find' and showing(a))), None), what='the find box')
    return Atspi.Text.get_text(box, 0, Atspi.Text.get_character_count(box))


def test_V20_the_find_bar_takes_what_a_note_copied_as_plain_text(app, inp):
    note = start(app, 'plain bold', bold_ranges=[[6, 10]])
    inp.key('ctrl+a')
    assert copied(app, inp) == 'plain **bold**'
    inp.key('ctrl+f')
    inp.key('ctrl+v')
    wait_until(lambda: find_box_text(note) == 'plain bold', what=lambda: f'plain text: {find_box_text(note)!r}')
    # What another app copied goes in as it is.
    inp.key('ctrl+a')
    set_clipboard('**other**')
    inp.key('ctrl+v')
    wait_until(lambda: find_box_text(note) == '**other**', what=lambda: f'as it is: {find_box_text(note)!r}')


def test_V21_text_copied_within_a_line_goes_out_as_that_text_alone(app, inp):
    from tests.e2e.test_more import box
    note = start(app, 'one two\n\ufffc', at=(200, 10),
                 tables=[{'offset': 8, 'rows': [[{'text': 'k'}, {'text': 'Out of the table'}],
                                                [{'text': 'a'}, {'text': 'b'}]]}])
    # A word of a cell is not a table.
    x, y, w, h = box(note, 'table')
    inp.click(x + w // 2, y + h // 2, count=2)
    assert copied(app, inp) == 'table'
    # A word of a line, not the whole line.
    note.click_text(200, 10)
    inp.key('home')
    inp.key('ctrl+shift+Right')
    assert copied(app, inp) == 'one'


def test_V22_copy_as_plain_text_leaves_out_the_markdown(app, inp):
    note = start(app, f'a bold ls\n{BULLET_MARKER}one\n{BULLET_MARKER}two', bold_ranges=[[2, 6]],
                 backtick_ranges=[[7, 9]])
    inp.key('ctrl+a')
    assert copied(app, inp) == 'a **bold** `ls`\n- one\n- two'
    note.click_text(10, 10, button=3)
    choose(app, 'Copy as plain text')
    wait_until(lambda: clipboard_text() == 'a bold ls\none\ntwo', what=lambda: f'a plain copy: {clipboard_text()!r}')
    note.wait_for_keys()
    inp.key('ctrl+a')
    assert copied(app, inp, 'ctrl+shift+c') == 'a bold ls\none\ntwo'
    # A paste into a note takes it, not what was copied before.
    note.wait_for_keys()
    inp.key('ctrl+a')
    inp.key('ctrl+v')
    assert_saved(app, "paragraph('a bold ls') paragraph('one') paragraph('two')",
                 last_line=False)
