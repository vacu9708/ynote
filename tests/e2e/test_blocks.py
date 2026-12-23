"""I. Code blocks, J. dividers and links, L. tables, M. expands, in Ynote
2.0. Cases start from a note in the old format,
saved it, with the cursor at the end of its first line, give keys (^tab) and
text, and check what the note saves, leaving out the empty line a note
always ends with. See BEHAVIORS.md."""
import os

import pytest

from tests.e2e.driver import quiet, settle, wait_until
from tests.e2e.web import WebNote, assert_saved, choose, fake_browser, start



B = '• '
ANCHOR = '￼'
OPEN, END = '▾ ', '⁤'
FOLDED = '▸ '
QUOTE = '\u258d '
EX = OPEN + 'T\nbody\n' + END     # an expand, T over body
# Two expands, one right below the other.
TWO = OPEN + 'A\na\n' + END + '\n' + OPEN + 'B\nb\n' + END

# A line, then a table of a header row k | v and a row a | b.
TABLE = {'tables': [{'offset': 2, 'rows': [[{'text': 'k'}, {'text': 'v'}],
                                          [{'text': 'a'}, {'text': 'b'}]]}]}


def cell(kind, *lines):
    return f"{kind}({' '.join(lines) or 'paragraph()'})"


def table(*rows):
    """A table from rows of cells, each a list of its lines as saved; the
    first row is the header."""
    out = []
    for i, row in enumerate(rows):
        kind = 'table_header' if i == 0 else 'table_cell'
        out.append('table_row(' + ' '.join(cell(kind, *c) for c in row) + ')')
    return 'table(' + ' '.join(out) + ')'


def p(text=None):
    return f"paragraph('{text}')" if text is not None else 'paragraph()'


KV = [[p('k')], [p('v')]]
AB = [[p('a')], [p('b')]]

CASES = {
    # I. code blocks
    'I7 lines with formats made a code block show their Markdown': (
        ('Title\n' + B + 'item\nx bold',), {'heading_ranges': [[0, 5]], 'bold_ranges': [[15, 19]]},
        ['^ctrl+a', '^ctrl+shift+e'], "code_block('# Title\\n- item\\nx **bold**')"),
    'I7 numbered lines made a code block keep their numbers': (
        ('\u2062 a\n\u2062 b\nx',), {}, ['^ctrl+a', '^ctrl+shift+e'], "code_block('1. a\\n2. b\\nx')"),
    'I7 Ctrl+Z brings the lines back in one step': (
        ('Title\nx',), {'heading_ranges': [[0, 5]]},
        ['^ctrl+a', '^ctrl+shift+e', '^ctrl+z'], "heading('Title') paragraph('x')"),
    'I7c the line after the lines selected stays out of the code block': (
        ('aaa\naaa\nb',), {}, ['^ctrl+Home', '^shift+down', '^shift+down', '^ctrl+shift+e'],
        "code_block('aaa\\naaa') paragraph('b')"),
    'I7c an empty line after the lines selected stays out of the code block': (
        ('aaa\naaa\n\nb',), {}, ['^ctrl+Home', '^shift+down', '^shift+down', '^ctrl+shift+e'],
        "code_block('aaa\\naaa') paragraph() paragraph('b')"),
    'I7c the line before the lines selected, touched at its end, stays out of the code block': (
        ('b\naaa\naaa',), {}, ['^ctrl+Home', '^end', '^shift+down', '^shift+down', '^shift+end', '^ctrl+shift+e'],
        "paragraph('b') code_block('aaa\\naaa')"),
    'I7c one line selected to the start of the next is made code alone': (
        ('aaa\nb',), {}, ['^ctrl+Home', '^shift+down', '^ctrl+shift+e', 'x'], "code_block('aaax') paragraph('b')"),
    'I7c empty lines at either end stay out of the code block with all selected': (
        ('\naaa\naaa\n',), {}, ['^ctrl+a', '^ctrl+shift+e'], "paragraph() code_block('aaa\\naaa') paragraph()"),
    'I9 a code block made plain keeps its lines': (
        ('ls\npwd',), {'code_ranges': [[0, 6]]}, ['^ctrl+shift+e'], "paragraph('ls') paragraph('pwd')"),

    'U26 Right at the end of a code block, then typing, makes a line before a divider': (
        ('ls\n---',), {'code_ranges': [[0, 2]]}, ['^right', 'x'],
        "code_block('ls') paragraph('x') horizontal_rule()"),
    'U26 Right at the end of a code block, then typing, makes a line before a table': (
        ('ls\n' + ANCHOR,), {'code_ranges': [[0, 2]], 'tables': [{'offset': 3, 'rows': [[{'text': 'k'}]]}]},
        ['^right', 'x'], "code_block('ls') paragraph('x') table(table_row(table_header(paragraph('k'))))"),
    'U26 Right at the end of a code block goes onto the line after it, when there is one': (
        ('ls\npwd',), {'code_ranges': [[0, 2]]}, ['^right', 'x'], "code_block('ls') paragraph('xpwd')"),
    'J1 Down from a code block selects a divider after it, as from a table': (
        ('ls\n---\nb',), {'code_ranges': [[0, 2]]}, ['^down', 'X'], "code_block('ls') paragraph('X') paragraph('b')"),
    'J1 Down from a table selects a divider after it': (
        ('x\n' + ANCHOR + '\n---\nb',), TABLE, ['^down', '^down', '^down', 'X'],
        "paragraph('x') " + table(KV, AB) + " paragraph('X') paragraph('b')"),
    'U26 a line made so and left as it is goes again': (
        ('ls\n---',), {'code_ranges': [[0, 2]]}, ['^right', '^up', 'Y'], "code_block('Yls') horizontal_rule()"),
    'U26 Right at the end of an expand, then typing, makes a line before a divider': (
        (OPEN + 'T\nbody\n' + END + '\n---',), {}, ['^down', '^end', '^right', 'X'],
        "expand(expand_title('T') paragraph('body')) paragraph('X') horizontal_rule()"),
    'U27 Right at the end of a table, then typing, makes a line before a divider': (
        ('x\n' + ANCHOR + '\n---',), TABLE, ['^down', '^down', '^tab', '^end', '^right', 'y'],
        "paragraph('x') " + table(KV, AB) + " paragraph('y') horizontal_rule()"),
    'U28 Left at the start of an expand right below another makes a line between them': (
        (TWO,), {}, ['^down', '^down', '^home', '^left', 'X'],
        "expand(expand_title('A') paragraph('a')) paragraph('X') expand(expand_title('B') paragraph('b'))"),
    'U28 a line made so and left as it is goes again': (
        (TWO,), {}, ['^down', '^down', '^home', '^left', '^right', 'Y'],
        "expand(expand_title('A') paragraph('a')) expand(expand_title('YB') paragraph('b'))"),
    'U28 Left at the start of a code block at the note start makes a line above it': (
        ('ls',), {'code_ranges': [[0, 2]]}, ['^home', '^left', 'X'], "paragraph('X') code_block('ls')"),
    'U28 Left at the start of an expand at the note start makes a line above it': (
        (OPEN + 'T\nbody\n' + END,), {}, ['^home', '^left', 'X'],
        "paragraph('X') expand(expand_title('T') paragraph('body'))"),
    'U28 Left at the start of a table after a code block makes a line between them': (
        ('ls\n' + ANCHOR,), {'code_ranges': [[0, 2]], 'tables': [{'offset': 3, 'rows': [[{'text': 'k'}]]}]},
        ['^down', '^home', '^left', 'X'], "code_block('ls') paragraph('X') table(table_row(table_header(paragraph('k'))))"),
    'U28 Left at the start of an expand after a divider makes a line between them': (
        ('a\n---\n' + OPEN + 'B\nb\n' + END,), {}, ['^down', '^down', '^home', '^left', 'X'],
        "paragraph('a') horizontal_rule() paragraph('X') expand(expand_title('B') paragraph('b'))"),
    'U28 Left at the start of a code block first in an expand makes a line below its title': (
        (OPEN + 'T\nls\n' + END,), {'code_ranges': [[4, 6]]}, ['^down', '^home', '^left', 'X'],
        "expand(expand_title('T') paragraph('X') code_block('ls'))"),
    'U29 Right at the end of a folded expand makes a line before the next expand': (
        (TWO,), {}, ['^enter', '^right', 'X'],
        "expand[closed](expand_title('A') paragraph('a')) paragraph('X') expand(expand_title('B') paragraph('b'))"),
    'U29 Right at the end of a title before a code block makes the expand a first line': (
        (OPEN + 'T\nls\n' + END,), {'code_ranges': [[4, 6]]}, ['^right', 'X'],
        "expand(expand_title('T') paragraph('X') code_block('ls'))"),

    # J. dividers
    'J1 Down selects a divider, and typing replaces it': (
        ('a\n---\nb',), {}, ['^down', 'X'], "paragraph('a') paragraph('X') paragraph('b')"),

    # L. tables
    'L8 Down from the line above goes into the first cell': (
        ('x\n' + ANCHOR,), TABLE, ['^down', '^end', 'K'], "paragraph('x') " + table([[p('kK')], [p('v')]], AB)),
    'L8 Up from the line below goes into the last cell': (
        ('x\n' + ANCHOR + '\ny',), TABLE, ['^ctrl+end', '^up', '^end', 'U'],
        "paragraph('x') " + table(KV, [[p('a')], [p('bU')]]) + " paragraph('y')"),
    'L4 Tab goes to the next cell': (
        ('x\n' + ANCHOR,), TABLE, ['^down', '^tab', '^end', 'X'], "paragraph('x') " + table([[p('k')], [p('vX')]], AB)),
    'L4 Shift+Tab goes to the cell before': (
        ('x\n' + ANCHOR,), TABLE, ['^down', '^tab', '^tab', '^shift+tab', '^end', 'X'],
        "paragraph('x') " + table([[p('k')], [p('vX')]], AB)),
    'L4 Tab past the last cell adds a row and goes to its first cell': (
        ('x\n' + ANCHOR,), TABLE, ['^down', '^tab', '^tab', '^tab', '^tab', 'N'],
        "paragraph('x') " + table(KV, AB, [[p('N')], []])),
    'L5 Tab on a list item in a cell indents it': (
        ('x\n' + ANCHOR,), {'tables': [{'offset': 2, 'rows': [[{'text': 'k'}], [{'text': B + 'a\n' + B + 'b'}]]}]},
        ['^down', '^down', '^down', '^tab', '^end', 'X'],
        "paragraph('x') " + table([[p('k')]], [["bullet_list(list_item(paragraph('a') "
                                                "bullet_list(list_item(paragraph('bX')))))"]])),
    'L6 Enter makes a new line in a cell': (
        ('x\n' + ANCHOR,), TABLE, ['^down', '^down', '^end', '^enter', 'y'],
        "paragraph('x') " + table(KV, [[p('a'), p('y')], [p('b')]])),
    'L7 Down at a cell end goes to the cell below': (
        ('x\n' + ANCHOR,), TABLE, ['^down', '^down', '^end', 'Z'], "paragraph('x') " + table(KV, [[p('aZ')], [p('b')]])),
    'L7 Down from the last row goes out of the table': (
        ('x\n' + ANCHOR,), TABLE, ['^down', '^down', '^down', 'W'], "paragraph('x') " + table(KV, AB) + " paragraph('W')"),
    'L7 Esc leaves the table': (
        ('x\n' + ANCHOR,), TABLE, ['^down', '^esc', 'W'], "paragraph('x') " + table(KV, AB) + " paragraph('W')"),
    'L12 Ctrl+Z in a cell undoes the cell edit': (
        ('x\n' + ANCHOR,), TABLE, ['^down', '^end', 'QQ', '^ctrl+z'], "paragraph('x') " + table(KV, AB)),
    'L14 Ctrl+B acts on the cell': (
        ('x\n' + ANCHOR,), TABLE, ['^down', '^down', '^end', '^shift+home', '^ctrl+b'],
        "paragraph('x') " + table(KV, [["paragraph('a'[strong])"], [p('b')]])),
    'L14 Ctrl+8 makes a list in the cell': (
        ('x\n' + ANCHOR,), TABLE, ['^down', '^down', '^ctrl+8'],
        "paragraph('x') " + table(KV, [["bullet_list(list_item(paragraph('a')))"], [p('b')]])),
    'L19 typing over a selection across a table replaces it': (
        ('x\n' + ANCHOR + '\ny',), TABLE, ['^ctrl+a', 'Q'], "paragraph('Q')"),
    'L19 Ctrl+Z brings it back': (
        ('x\n' + ANCHOR + '\ny',), TABLE, ['^ctrl+a', '^backspace', '^ctrl+z'],
        "paragraph('x') " + table(KV, AB) + " paragraph('y')"),
    'L20 Backspace at the start of the line below goes into the last cell': (
        ('x\n' + ANCHOR + '\ny',), TABLE, ['^ctrl+end', '^home', '^backspace', 'Z'],
        "paragraph('x') " + table(KV, [[p('a')], [p('bZ')]]) + " paragraph('y')"),
    'L20 Backspace on the empty line below takes it away': (
        ('x\n' + ANCHOR + '\n\nz',), TABLE, ['^ctrl+end', '^up', '^backspace', 'Z'],
        "paragraph('x') " + table(KV, [[p('a')], [p('bZ')]]) + " paragraph('z')"),
    'L20 Delete at the end of the line above selects the table': (
        ('x\n' + ANCHOR,), TABLE, ['^delete', 'Y'], "paragraph('x') paragraph('Y')"),

    # M. expands
    'M2 Ctrl+Enter on the title folds it': (
        (OPEN + 'T\nbody\n' + END,), {}, ['^ctrl+enter'], "expand[closed](expand_title('T') paragraph('body'))"),
    'M2 Enter on the title folds it': (
        (OPEN + 'T\nbody\n' + END,), {}, ['^enter'], "expand[closed](expand_title('T') paragraph('body'))"),
    'M2 Enter on the title again opens it, the cursor still in the title': (
        (OPEN + 'T\nbody\n' + END,), {}, ['^enter', '^enter', 'X'],
        "expand(expand_title('TX') paragraph('body'))"),
    'M2 Enter in the middle of the title folds it and keeps the title whole': (
        (OPEN + 'Title\nbody\n' + END,), {}, ['^left', '^left', '^enter', 'X'],
        "expand[closed](expand_title('TitXle') paragraph('body'))"),
    'M2 folding moves a cursor inside to the title': (
        (OPEN + 'T\nbody\n' + END,), {}, ['^down', '^up', '^ctrl+enter', 'X'],
        "expand[closed](expand_title('TX') paragraph('body'))"),
    'M5 Backspace on an empty line after an expand takes the line away': (
        (EX + '\n\nz',), {}, ['^ctrl+end', '^up', '^backspace', 'Z'],
        "expand(expand_title('T') paragraph('bodyZ')) paragraph('z')"),
    'M5 Backspace at the start of a line after an expand goes to its last line, the line staying': (
        (EX + '\nz',), {}, ['^ctrl+end', '^home', '^backspace', 'X'],
        "expand(expand_title('T') paragraph('bodyX')) paragraph('z')"),
    'M5 the same for a heading': (
        (EX + '\nHead',), {'heading_ranges': [[11, 15]]}, ['^ctrl+end', '^up', '^home', '^backspace', 'X'],
        "expand(expand_title('T') paragraph('bodyX')) heading('Head')"),
    'M5 the same for a quote': (
        (EX + '\n' + QUOTE + 'q',), {}, ['^ctrl+end', '^up', '^home', '^backspace', 'X'],
        "expand(expand_title('T') paragraph('bodyX')) blockquote(paragraph('q'))"),
    'M5 the same for code': (
        (EX + '\nls',), {'code_ranges': [[11, 13]]}, ['^ctrl+end', '^up', '^home', '^backspace', 'X'],
        "expand(expand_title('T') paragraph('bodyX')) code_block('ls')"),
    'M5 the same after a folded expand goes to its title': (
        (FOLDED + 'T\nbody\n' + END + '\nHead',), {'heading_ranges': [[11, 15]]},
        ['^ctrl+end', '^up', '^home', '^backspace', 'X'], "expand[closed](expand_title('TX') paragraph('body')) heading('Head')"),
    'M5 Delete at the end of an expand\'s last line goes to the line after, the line staying': (
        (EX + '\nz',), {}, ['^down', '^end', '^delete', 'Y'], "expand(expand_title('T') paragraph('body')) paragraph('Yz')"),
    'M5 the same before a heading': (
        (EX + '\nHead',), {'heading_ranges': [[11, 15]]}, ['^down', '^end', '^delete', 'Y'],
        "expand(expand_title('T') paragraph('body')) heading('YHead')"),
    'M5 Delete at the end of an expand\'s last line takes an empty line after it away': (
        (EX + '\n\nz',), {}, ['^down', '^end', '^delete', 'Y'], "expand(expand_title('T') paragraph('bodyY')) paragraph('z')"),
    'M12 Delete at the end of a title leaves a first line with text': (
        (OPEN + 'T\nbody\n' + END,), {}, ['^delete', 'X'], "expand(expand_title('TX') paragraph('body'))"),
    'M12 Delete at the end of a title takes an empty first line away': (
        (OPEN + 'T\n\nbody\n' + END,), {}, ['^delete', 'X'], "expand(expand_title('TX') paragraph('body'))"),
    'M12 Delete at the end of a folded title leaves its lines': (
        (FOLDED + 'T\nbody\n' + END,), {}, ['^delete', 'X'], "expand[closed](expand_title('TX') paragraph('body'))"),
    'M13 Delete at the end of the line above an expand goes to its title': (
        ('a\n' + OPEN + 'T\nbody\n' + END,), {}, ['^delete', 'X'],
        "paragraph('a') expand(expand_title('XT') paragraph('body'))"),
    'M13 the same above a folded expand': (
        ('a\n' + FOLDED + 'T\nbody\n' + END,), {}, ['^delete', 'X'],
        "paragraph('a') expand[closed](expand_title('XT') paragraph('body'))"),
    'M13 Delete on an empty line above an expand takes the line away': (
        ('a\n\n' + OPEN + 'T\nbody\n' + END,), {}, ['^down', '^delete', 'X'],
        "paragraph('a') expand(expand_title('XT') paragraph('body'))"),
    'M14 Backspace at the start of the line after a folded expand goes to its title': (
        (FOLDED + 'T\nbody\n' + END + '\nz',), {}, ['^ctrl+end', '^home', '^backspace', 'X'],
        "expand[closed](expand_title('TX') paragraph('body')) paragraph('z')"),
    'M14 Backspace on an empty line after a folded expand takes the line away': (
        (FOLDED + 'T\nbody\n' + END + '\n\nz',), {}, ['^ctrl+end', '^up', '^backspace', 'X'],
        "expand[closed](expand_title('TX') paragraph('body')) paragraph('z')"),
    'M15 typing over a selection from the line above to a title start leaves the title': (
        ('a\n' + OPEN + 'T\nbody\n' + END,), {}, ['^shift+down', 'Q'],
        "paragraph('aQ') expand(expand_title('T') paragraph('body'))"),
    'M15 Backspace over it leaves the title too': (
        ('a\n' + OPEN + 'T\nbody\n' + END,), {}, ['^shift+down', '^backspace', 'X'],
        "paragraph('aX') expand(expand_title('T') paragraph('body'))"),
    'M16 Code block over a title and its lines makes the lines code and keeps the title': (
        (OPEN + 'T\nbody\n' + END,), {}, ['^shift+down', '^ctrl+shift+e'],
        "expand(expand_title('T') code_block('body'))"),
    'M17 a block typed as / in a title is not offered: /table and Enter fold it': (
        (OPEN + 'T\nbody\n' + END,), {}, [' /table', '^enter'], "expand[closed](expand_title('T /table') paragraph('body'))"),
    'M6 Backspace at the title start keeps what it holds': (
        (OPEN + 'T\nbody\n' + END,), {}, ['^home', '^backspace'], "paragraph('T') paragraph('body')"),
}


@pytest.mark.parametrize('case', list(CASES))
def test_blocks(app, inp, case):
    (text,), fields, steps, expected = CASES[case]
    start(app, text, at=(200, 10), **fields)
    for step in steps:
        if step.startswith('^'):
            inp.key(step[1:])
        else:
            inp.type(step)
    assert_saved(app, expected.removesuffix(' paragraph()'), last_line=False)


def test_I15_a_code_blocks_scrollbar_lies_below_its_last_line(app, inp):
    from tests.e2e.driver import Atspi, screenshot
    from tests.e2e.web import text_holding
    long = 'echo ' + 'x' * 120
    note = start(app, long + '\nlast\nbelow', at=(200, 10), code_ranges=[[0, len(long) + 5]])
    inp.key('ctrl+home')
    acc, i = text_holding(note, 'last')
    box = Atspi.Text.get_range_extents(acc, i, i + 4, Atspi.CoordType.SCREEN)
    text_bottom = box.y + box.height
    # The pointer on the scrollbar, where WebKit's own grew over the text.
    inp.move(box.x + 30, text_bottom + 3)
    settle(0.6)
    top = box.y
    # Under the line's text, which starts past the thumb's rounded end.
    pb = screenshot('/tmp/e2e-scrollbar.png', (box.x + 6, top, 24, box.height + 16))
    n, stride, data = pb.get_n_channels(), pb.get_rowstride(), pb.get_pixels()

    def lum(x, y):
        k = y * stride + x * n
        return (data[k] + data[k + 1] + data[k + 2]) / 3
    paper = lum(0, 0)       # the block, above the letters
    # Rows the thumb spans: every pixel of the row darker than the block,
    # yet not as dark as text.
    rows = [y for y in range(pb.get_height())
            if all(110 < lum(x, y) < paper - 25 for x in range(pb.get_width()))]
    assert rows, 'no scrollbar below the last line'
    assert rows == list(range(rows[0], rows[-1] + 1)), rows
    thumb_top = top + rows[0]
    assert text_bottom <= thumb_top <= text_bottom + 5, (text_bottom, thumb_top)
    assert len(rows) <= 7, rows


# ---------------------------------------------------------------- menus


def in_table(app):
    note = start(app, 'x\n' + ANCHOR, at=(200, 10), **TABLE)
    note.click_text(14, 70, button=3)       # the cell a, in the second row
    return note


def test_L10_add_column_right_adds_a_column_that_takes_typing(app, inp):
    in_table(app)
    choose(app, 'Add column right')
    settle(0.3)
    inp.key('tab')
    inp.type('C')
    assert_saved(app, "paragraph('x') " + table([[p('k')], [], [p('v')]], [[p('a')], [p('C')], [p('b')]]),
                 last_line=False)


def test_L10_deleting_the_last_row_deletes_the_table(app, inp):
    start(app, 'x\n' + ANCHOR, at=(200, 10), tables=[{'offset': 2, 'rows': [[{'text': 'k'}]]}])
    WebNote(app, app.note('test').frame).click_text(14, 40, button=3)
    choose(app, 'Delete row')
    assert_saved(app, "paragraph('x')", last_line=False)


def test_L11_a_deleted_table_comes_back_with_ctrl_z_and_takes_clicks(app, inp):
    note = in_table(app)
    choose(app, 'Delete table')
    assert_saved(app, "paragraph('x')", last_line=False)
    inp.key('ctrl+z')
    assert_saved(app, "paragraph('x') " + table(KV, AB), last_line=False)
    note.click_text(14, 70)
    inp.key('end')
    inp.type('Z')
    assert_saved(app, "paragraph('x') " + table(KV, [[p('aZ')], [p('b')]]), last_line=False)


def test_L21_a_click_right_of_a_table_and_typing_goes_on_the_line_after(app, inp):
    note = start(app, 'x\n' + ANCHOR, at=(200, 10), **TABLE)
    note.click_text(300, 40)
    inp.type('W')
    assert_saved(app, "paragraph('x') " + table(KV, AB) + " paragraph('W')", last_line=False)


# ---------------------------------------------------------------- links


def test_K2_an_image_no_note_uses_is_cleaned_up(app):
    images = os.path.join(app.conf, 'images')
    os.makedirs(images)
    for name in ('used.png', 'unused.png'):
        with open(os.path.join(images, name), 'wb') as f:
            f.write(b'\x89PNG\r\n\x1a\n')
    images_field = [{'file': 'used.png', 'original_name': 'used.png', 'offset': 2}]
    start(app, 'x ' + ANCHOR, at=(200, 10), images=images_field)
    wait_until(lambda: not os.path.exists(os.path.join(images, 'unused.png')), what='the unused image to go')
    assert os.path.exists(os.path.join(images, 'used.png'))


# ---------------------------------------------------------------- emoji


def test_J4_slash_emoji_finds_an_emoji_by_name_and_puts_it_at_the_cursor(app, inp):
    import json
    note = start(app, 'go ', at=(200, 10))
    inp.type('/emoji')
    inp.key('enter')
    # A picker of its size, a grid that scrolls, not every emoji at once.
    from tests.e2e.driver import extents, focused_text, role
    picker = wait_until(lambda: next((w for w in app.windows() if role(w) != 'frame'
                                      and extents(w)[3] > 100), None), what='the picker')
    assert extents(picker)[3] < 500, extents(picker)
    focused_text(picker)
    inp.type('rocket')
    inp.key('enter')
    assert_saved(app, "paragraph('go 🚀')", last_line=False)
    with open(os.path.join(app.conf, 'settings.json'), encoding='utf-8') as f:
        assert json.load(f)['emoji_recent'][0] == '🚀'


def test_J4_the_texts_right_click_menu_has_no_emoji_nor_what_a_selection_can_be(app):
    from tests.e2e.web import menu_items
    note = start(app, 'go', at=(200, 10))
    note.click_text(100, 10, button=3)      # right of the text
    names = [n.get_name() for n in menu_items(app)]
    assert names[0].startswith('Undo') and names[2].startswith('Cut'), names
    assert not [n for n in names if n.startswith(('Emoji', 'Link', 'Expand'))], names


# ---------------------------------------------------------------- links


def link_form(app):
    """The popup while it shows the link form, once its field has the keys."""
    from tests.e2e.driver import Atspi, find_all, name, role
    from tests.e2e.driver import wait_until as wait

    def focused(a):
        states = a.get_state_set()
        return states.contains(Atspi.StateType.FOCUSED) and states.contains(Atspi.StateType.EDITABLE)
    return wait(lambda: next((w for w in app.windows() if role(w) != 'frame' and find_all(
        w, lambda a: name(a) in ('Insert', 'Save') and role(a) in ('button', 'push button'))
        and find_all(w, focused, limit=40)), None), what='the link form, its field with the keys')


def doc_note(app, content):
    """A note saved by 2.0, with this paragraph content, clicked into at its
    start."""
    import json
    os.makedirs(app.conf, exist_ok=True)
    doc = {'type': 'doc', 'content': [{'type': 'paragraph', 'content': content}, {'type': 'paragraph'}]}
    with open(app.notes_file, 'w') as f:
        json.dump([{'id': 'test', 'title': 'test', 'x': 100, 'y': 80, 'w': 420, 'h': 360, 'doc': doc}], f)
    app.start()
    note = WebNote(app, app.note('test').frame)
    note.click_text(2, 10)
    return note


def saved_link(app):
    from tests.e2e.web import saved_note
    for node in saved_note(app)['doc']['content'][0].get('content', []):
        for mark in node.get('marks', []):
            if mark['type'] == 'link':
                return node['text'], mark['attrs']['href']
    return None


def test_J6_ctrl_k_links_the_selected_text(app, inp):
    start(app, 'see docs here', at=(200, 10))
    inp.key('home')
    for _ in range(4):
        inp.key('right')
    for _ in range(4):
        inp.key('shift+right')
    inp.key('ctrl+k')
    link_form(app)
    inp.type('https://e.com/a')
    inp.key('enter')
    wait_until(lambda: saved_link(app) == ('docs', 'https://e.com/a'), what='docs linked')
    assert_saved(app, "paragraph('see ' 'docs'[link] ' here')", last_line=False)


def test_J6_link_in_the_selections_right_click_menu_links_it(app, inp):
    from tests.e2e.web import menu_items
    note = start(app, 'docs', at=(200, 10))
    for _ in range(4):
        inp.key('shift+left')
    quiet()                                 # the keys reach it before the click
    note.click_text(10, 10, button=3)       # on the selection
    names = [n.get_name() for n in menu_items(app)]
    assert names[0].startswith('Link') and names[1].startswith('Expand'), names
    choose(app, 'Link')
    link_form(app)
    inp.type('https://e.com/a')
    inp.key('enter')
    wait_until(lambda: saved_link(app) == ('docs', 'https://e.com/a'), what='docs linked')


def test_J6_link_inserts_text_and_address_at_the_cursor(app, inp):
    note = start(app, 'see ', at=(200, 10))
    note.press('More to insert')
    choose(app, 'Link')
    link_form(app)
    inp.type('the docs')
    inp.key('tab')
    inp.type('https://e.com/a')
    inp.key('enter')
    wait_until(lambda: saved_link(app) == ('the docs', 'https://e.com/a'), what='the link inserted')


def test_J6_editing_a_link_changes_its_text_and_keeps_its_address(app, inp):
    doc_note(app, [{'type': 'text', 'text': 'docs', 'marks': [{'type': 'link', 'attrs': {'href': 'https://e.com/a'}}]}])
    inp.key('right')
    inp.key('ctrl+k')
    link_form(app)
    inp.key('ctrl+a')
    inp.type('manual')
    inp.key('enter')
    wait_until(lambda: saved_link(app) == ('manual', 'https://e.com/a'), what='the text changed')


def test_J6_remove_link_keeps_its_text(app, inp):
    from tests.e2e.driver import center, find_all, name
    doc_note(app, [{'type': 'text', 'text': 'docs', 'marks': [{'type': 'link', 'attrs': {'href': 'https://e.com/a'}}]}])
    inp.key('right')
    inp.key('ctrl+k')
    form = link_form(app)
    remove = wait_until(lambda: next(iter(find_all(form, lambda a: name(a) == 'Remove link')), None),
                        what='Remove link')
    app.inp.click(*center(remove))
    assert_saved(app, "paragraph('docs')", last_line=False)


def test_J6_a_link_copies_as_a_markdown_link(app, inp):
    from tests.e2e.driver import clipboard_text, set_clipboard
    doc_note(app, [{'type': 'text', 'text': 'see '},
                   {'type': 'text', 'text': 'docs', 'marks': [{'type': 'link', 'attrs': {'href': 'https://e.com/a'}}]}])
    inp.key('ctrl+a')
    set_clipboard('-')
    inp.key('ctrl+c')
    wait_until(lambda: clipboard_text() not in (None, '-'), what='a copy')
    assert clipboard_text() == 'see [docs](https://e.com/a)'


def cursor_image(inp):
    """The mouse cursor's picture, as X shows it (XFixes): through libXfixes,
    as 22.04's python-xlib cannot ask for it."""
    import ctypes
    import hashlib

    class Image(ctypes.Structure):
        _fields_ = [('x', ctypes.c_short), ('y', ctypes.c_short), ('width', ctypes.c_ushort),
                    ('height', ctypes.c_ushort), ('xhot', ctypes.c_ushort), ('yhot', ctypes.c_ushort),
                    ('serial', ctypes.c_ulong), ('pixels', ctypes.POINTER(ctypes.c_ulong)),
                    ('atom', ctypes.c_ulong), ('name', ctypes.c_char_p)]
    xlib = ctypes.CDLL('libX11.so.6')
    xfixes = ctypes.CDLL('libXfixes.so.3')
    xlib.XOpenDisplay.restype = ctypes.c_void_p
    xlib.XOpenDisplay.argtypes = [ctypes.c_char_p]
    xlib.XCloseDisplay.argtypes = [ctypes.c_void_p]
    xfixes.XFixesGetCursorImage.restype = ctypes.POINTER(Image)
    xfixes.XFixesGetCursorImage.argtypes = [ctypes.c_void_p]
    display = xlib.XOpenDisplay(None)
    try:
        image = xfixes.XFixesGetCursorImage(display).contents
        pixels = bytes(memoryview(ctypes.cast(image.pixels, ctypes.POINTER(
            ctypes.c_ulong * (image.width * image.height))).contents))
        return image.width, image.height, hashlib.sha1(pixels).hexdigest()
    finally:
        xlib.XCloseDisplay(display)


def opened_by_click(app, inp, note, dx):
    """Click the text dx from its left, and the address the fake browser
    was asked to open, if one was. It is put in place before Ynote starts
    (start()): one put in place after, the desktop learns of a moment later,
    so a click on a busy machine found no browser."""
    opened = os.path.join(app.home, 'opened')
    x, y = note.text_point(dx, 10)
    app.inp.click(x, y)
    try:
        wait_until(lambda: os.path.exists(opened), timeout=5, what='the link')
    except AssertionError:
        return None
    with open(opened) as f:
        return f.read().strip()


def test_J2_a_click_opens_a_link(app, inp):
    fake_browser(app.home)
    note = start(app, 'see https://example.com/page now', at=(200, 10))
    assert opened_by_click(app, inp, note, 80) == 'https://example.com/page'


def test_J3_a_link_leaves_out_the_punctuation_after_it(app, inp):
    fake_browser(app.home)
    note = start(app, 'at https://example.com:8080/a?b=(c), then', at=(200, 10))
    assert opened_by_click(app, inp, note, 70) == 'https://example.com:8080/a?b=(c)'


def test_J3_a_question_mark_ends_an_address_typed_stays_in_the_link(app, inp):
    start(app, '', at=(200, 10))
    inp.type('https://e.com/a/90? ok')
    wait_until(lambda: saved_link(app) == ('https://e.com/a/90?', 'https://e.com/a/90?'), what='the ? in the link')


def test_J3_a_question_mark_ends_an_address_pasted_stays_in_the_link(app, inp):
    from tests.e2e.driver import set_clipboard
    start(app, '', at=(200, 10))
    set_clipboard('https://e.com/a/90?')
    inp.key('ctrl+v')
    wait_until(lambda: saved_link(app) == ('https://e.com/a/90?', 'https://e.com/a/90?'), what='the ? in the link')


# By an address's link, one piece as a file's is: keys from the start of
# 'ab https://e.com/a cd', then X typed, and the line, each part with whether
# it is a link.
AB_, ADDR, CD_ = ('ab ', False), ('https://e.com/a', True), (' cd', False)
BY_ADDRESS = {
    'J2c Left from just before it goes one letter back': (
        ['home'] + ['right'] * 3 + ['left'], [('abX ', False), ADDR, CD_]),
    'J2c Left from just after it goes before it whole': (
        ['end'] + ['left'] * 4, [('ab X', False), ADDR, CD_]),
    'J2c Right from just before it goes after it whole': (
        ['home'] + ['right'] * 4, [AB_, ADDR, ('X cd', False)]),
    'J2c Shift+Left from just after it selects it whole': (
        ['end'] + ['left'] * 3 + ['shift+left'], [('ab X cd', False)]),
    'J2c Backspace after it takes it whole': (
        ['end'] + ['left'] * 3 + ['backspace'], [('ab X cd', False)]),
    'J2c Delete before it takes it whole': (
        ['home'] + ['right'] * 3 + ['delete'], [('ab X cd', False)]),
}


@pytest.mark.parametrize('case', list(BY_ADDRESS))
def test_by_an_address(app, inp, case):
    from tests.e2e.test_files import line_of
    keys, expected = BY_ADDRESS[case]
    start(app, '', at=(200, 10))
    inp.type('ab https://e.com/a cd')
    wait_until(lambda: line_of(app, 0) and len(line_of(app, 0)) == 3, what='the address linked')
    inp.key('home')
    for key in keys:
        inp.key(key)
    inp.type('X')
    wait_until(lambda: line_of(app, 0) == expected, what=f'the line as {expected}')


def test_J2c_at_an_addresss_end_the_caret_is_drawn_after_it_out_of_its_ground(app, inp):
    from tests.e2e.test_files import dark_columns, line_of, line_shot
    from tests.e2e.test_more import box
    note = start(app, '', at=(200, 10))
    inp.type('ab https://e.com/a cd')
    wait_until(lambda: line_of(app, 0) and len(line_of(app, 0)) == 3, what='the address linked')
    inp.key('home')
    for _ in range(4):                   # past 'ab ', then over the address
        inp.key('right')
    by_it, left = line_shot(note)
    inp.key('end')
    at_end, _left = line_shot(note)
    caret = [left + c for c in dark_columns(by_it, at_end)]
    x, _y, w, _h = box(note, '/a')
    assert caret and min(caret) >= x + w + 2, (caret, x + w)


def test_J2c_up_into_an_address_puts_the_caret_at_its_nearer_end_never_in_its_text(app, inp):
    from tests.e2e.test_files import line_of
    start(app, '', at=(200, 10))
    inp.type('abcdefghijkl\nab https://e.com/a cd')
    wait_until(lambda: line_of(app, 1) and len(line_of(app, 1)) == 3, what='the address linked')
    inp.key('ctrl+home')
    for _ in range(9):                   # in the line's text, above the address's middle
        inp.key('right')
    inp.key('down')
    inp.type('X')
    wait_until(lambda: line_of(app, 1) in ([('ab X', False), ADDR, CD_], [AB_, ADDR, ('X cd', False)]),
               what='X beside the address, not in it')


def test_J2a_an_address_typed_becomes_a_link_as_a_space_ends_it(app, inp):
    start(app, '', at=(200, 10))
    inp.type('see https://e.com/a')
    settle(0.3)
    assert saved_link(app) is None, 'not while it is typed'
    inp.type(' now')
    wait_until(lambda: saved_link(app) == ('https://e.com/a', 'https://e.com/a'), what='the address linked')


def test_J2a_an_address_typed_becomes_a_link_as_enter_ends_it(app, inp):
    start(app, '', at=(200, 10))
    inp.type('https://e.com/a')
    inp.key('enter')
    inp.type('next')
    wait_until(lambda: saved_link(app) == ('https://e.com/a', 'https://e.com/a'), what='the address linked')


def test_J2a_an_address_pasted_becomes_a_link(app, inp):
    from tests.e2e.driver import set_clipboard
    start(app, 'see ', at=(200, 10))
    set_clipboard('https://e.com/a')
    inp.key('ctrl+v')
    wait_until(lambda: saved_link(app) == ('https://e.com/a', 'https://e.com/a'), what='the address linked')


def test_J2b_a_link_shows_the_hand(app, inp):
    note = start(app, 'plain https://e.com/a', at=(200, 10))
    x, y = note.text_point(10, 10)
    inp.move(x, y)
    settle(0.3)
    text = cursor_image(inp)
    x, y = note.text_point(90, 10)
    inp.move(x, y)
    wait_until(lambda: cursor_image(inp) != text, what='the hand over the link')


def test_J6_an_address_gets_text_of_its_own(app, inp):
    start(app, 'see https://e.com/a now', at=(200, 10))
    inp.key('home')
    for _ in range(4):
        inp.key('right')
    inp.key('shift+right')               # the address, whole
    inp.key('ctrl+k')
    link_form(app)
    inp.key('ctrl+a')
    inp.type('docs')
    inp.key('enter')
    wait_until(lambda: saved_link(app) == ('docs', 'https://e.com/a'), what='the address given text')


def test_J6_remove_link_leaves_text_that_a_click_does_not_open(app, inp):
    from tests.e2e.driver import center, find_all, name
    fake_browser(app.home)
    note = start(app, 'see https://e.com/a now', at=(200, 10))
    inp.key('home')
    for _ in range(4):
        inp.key('right')
    inp.key('shift+right')               # the address, whole
    inp.key('ctrl+k')
    form = link_form(app)
    remove = wait_until(lambda: next(iter(find_all(form, lambda a: name(a) == 'Remove link')), None),
                        what='Remove link')
    app.inp.click(*center(remove))
    assert_saved(app, "paragraph('see https://e.com/a now')", last_line=False)
    # Typing after it does not make it a link again.
    inp.key('end')
    inp.type(' more')
    settle(0.5)
    assert saved_link(app) is None
    assert opened_by_click(app, inp, note, 80) is None


def test_J6_the_link_forms_fields_fit_in_it(app, inp):
    from tests.e2e.driver import extents, find_all, role, showing
    doc_note(app, [{'type': 'text', 'text': 'docs', 'marks': [{'type': 'link', 'attrs': {'href': 'https://e.com/a'}}]}])
    inp.key('right')
    inp.key('ctrl+k')
    form = link_form(app)
    buttons = [b for b in find_all(form, lambda a: role(a) in ('button', 'push button')) if showing(b)]
    from tests.e2e.driver import Atspi
    # By being editable: 22.04's WebKit names a field's role otherwise.
    fields = [f for f in find_all(form, lambda a: a.get_state_set().contains(Atspi.StateType.EDITABLE)
                                  and role(a) not in ('document web', 'frame', 'window')) if showing(f)]
    assert len(fields) >= 2, [role(f) for f in fields]
    right = max(extents(b)[0] + extents(b)[2] for b in buttons)
    for f in fields:
        x, y, w, h = extents(f)
        assert x + w <= right + 1, (x + w, right)


# ------------------------ Backspace in, and deleting, code blocks and expands


def test_I12_backspace_in_an_empty_code_block_makes_it_an_empty_line(app, inp):
    start(app, 'x\n---\n', at=(200, 10))
    inp.key('ctrl+end')
    inp.type('```')
    inp.key('backspace')
    inp.type('Z')
    # The divider before it stays, and typing goes on that line.
    assert_saved(app, "paragraph('x') horizontal_rule() paragraph('Z')", last_line=False)


def test_I12_backspace_in_an_empty_code_block_first_in_an_expand(app, inp):
    start(app, 'x\n' + OPEN + 'T\n\n' + END, at=(200, 10))
    inp.key('down')
    inp.key('down')
    inp.type('```')
    inp.key('backspace')
    inp.type('Z')
    assert_saved(app, "paragraph('x') expand(expand_title('T') paragraph('Z'))", last_line=False)


def test_I14_backspace_empties_a_code_block_at_the_end_of_a_note(app, inp):
    start(app, 'x\n', at=(200, 10))
    inp.key('ctrl+end')
    inp.type('```hello')
    for _ in 'hello':
        inp.key('backspace')
    # The last letter went from the screen but stayed in the note, and came
    # back as Backspace went on.
    assert_saved(app, "paragraph('x') code_block() paragraph()")
    inp.type('Z')
    assert_saved(app, "paragraph('x') code_block('Z') paragraph()")


def test_I14_backspace_empties_a_code_block_between_lines(app, inp):
    start(app, 'x\nhello\ny', code_ranges=[[2, 7]], at=(200, 10))
    inp.key('down')
    inp.key('end')
    for _ in 'hello':
        inp.key('backspace')
    # The block stayed as an undrawn space, keeping the last letter.
    assert_saved(app, "paragraph('x') code_block() paragraph('y')", last_line=False)
    inp.type('Z')
    assert_saved(app, "paragraph('x') code_block('Z') paragraph('y')", last_line=False)


def test_I13_delete_code_block_in_its_right_click_menu(app, inp):
    note = start(app, 'x\nls\ny', code_ranges=[[2, 4]], at=(200, 10))
    note.click_text(30, 38, button=3)
    choose(app, 'Delete code block')
    assert_saved(app, "paragraph('x') paragraph('y')", last_line=False)
    inp.key('ctrl+z')
    assert_saved(app, "paragraph('x') code_block('ls') paragraph('y')", last_line=False)
    inp.key('ctrl+shift+z')
    inp.type('Z')
    # The text cursor goes to the line after it.
    assert_saved(app, "paragraph('x') paragraph('Zy')", last_line=False)


def test_M10_backspace_on_an_empty_expand_goes_to_its_title_then_takes_it_away(app, inp):
    note = start(app, 'x\n', at=(200, 10))
    inp.key('ctrl+end')
    note.press('More to insert')
    choose(app, 'Expand')
    inp.key('down')
    inp.key('backspace')
    inp.key('backspace')
    inp.type('Z')
    # The first Backspace puts the text cursor on the title; the second, at
    # the empty title's start, takes the expand away. Before, the first
    # selected the title, and the second went back to the line, and so on.
    assert_saved(app, "paragraph('x') paragraph('Z') paragraph()")


def test_M10_backspace_at_an_expands_first_line_goes_to_the_end_of_its_title(app, inp):
    start(app, 'x\n' + OPEN + 'T\nb\n' + END, at=(200, 10))
    inp.key('down')
    inp.key('down')
    inp.key('home')
    inp.key('backspace')
    inp.type('Z')
    assert_saved(app, "paragraph('x') expand(expand_title('TZ') paragraph('b'))", last_line=False)


def test_M11_delete_expand_in_its_right_click_menu(app, inp):
    note = start(app, 'x\n' + OPEN + 'T\nb\n' + END + '\ny', at=(200, 10))
    note.click_text(40, 38, button=3)
    choose(app, 'Delete expand')
    assert_saved(app, "paragraph('x') paragraph('y')", last_line=False)
    inp.key('ctrl+z')
    assert_saved(app, "paragraph('x') expand(expand_title('T') paragraph('b')) paragraph('y')", last_line=False)
    inp.key('ctrl+shift+z')
    inp.type('Z')
    assert_saved(app, "paragraph('x') paragraph('Zy')", last_line=False)


def test_T8b_the_right_click_menu_starts_with_the_block_under_it_the_innermost_first(app, inp):
    from tests.e2e.web import menu_items
    note = start(app, 'x\n' + OPEN + 'T\nls\n' + END + '\ny', at=(200, 10),
                 code_ranges=[[4 + len(OPEN), 6 + len(OPEN)]])
    note.click_text(14, 56, button=3)       # on ls, the code in the expand
    names = [n.get_name() for n in menu_items(app)]
    first = lambda label: next(i for i, n in enumerate(names) if n.startswith(label))
    assert first('Shell commands') == 0, names
    assert first('Delete code block') < first('Delete expand') < first('Undo'), names


# ---------------------------------------------------------------- expands over lists

LIST3 = B + 'one\n' + B + 'two\n' + B + 'three'


def expand_from_plus(note):
    note.press('More to insert')
    choose(note.app, 'Expand')


def test_M1_items_of_a_list_put_in_an_expand_stay_a_list(app, inp):
    note = start(app, LIST3, at=(200, 10))
    for key in ('down', 'home', 'shift+down', 'shift+end'):
        inp.key(key)
    expand_from_plus(note)
    inp.type('T')
    assert_saved(app, "bullet_list(list_item(paragraph('one'))) expand(expand_title('T') "
                      "bullet_list(list_item(paragraph('two')) list_item(paragraph('three'))))", last_line=False)


def test_M1_an_item_and_the_items_nested_in_it_put_in_an_expand_stay_a_list(app, inp):
    note = start(app, B + 'one\n\t' + B + 'two\n' + B + 'three', at=(200, 10))
    for key in ('home', 'shift+down', 'shift+end'):
        inp.key(key)
    expand_from_plus(note)
    inp.type('T')
    assert_saved(app, "expand(expand_title('T') bullet_list(list_item(paragraph('one') "
                      "bullet_list(list_item(paragraph('two')))))) bullet_list(list_item(paragraph('three')))",
                 last_line=False)


# ---------------------------------------------------------------- Shift+Up and Down over code and dividers

SEL_CODE = 'mkdir -p ~/work\nsudo mount -t cifs //host/work3 ~/work -o username=youngsik,vers=3.0,mfsymlinks'


def sel_note(app, inside):
    def t(s):
        return [{'type': 'text', 'text': s}]
    blocks = [{'type': 'paragraph', 'content': t('work3 mount')},
              {'type': 'code_block', 'content': t(SEL_CODE)},
              {'type': 'horizontal_rule'},
              {'type': 'heading', 'content': t('Misc')},
              {'type': 'paragraph'}]
    content = ([{'type': 'expand', 'attrs': {'open': True},
                 'content': [{'type': 'expand_title', 'content': t('T')}] + blocks}, {'type': 'paragraph'}]
               if inside else blocks)
    app.write_notes([{'id': 'test', 'title': 'test', 'x': 100, 'y': 80, 'w': 420, 'h': 360,
                      'doc': {'type': 'doc', 'content': content}}])
    app.start()
    return WebNote(app, app.note('test').frame)


def copied_now(app, inp):
    from tests.e2e.driver import clipboard_text, set_clipboard
    set_clipboard('-')
    inp.key('ctrl+c')
    return wait_until(lambda: (clipboard_text() or '-') != '-' and clipboard_text(), what='a copy')


@pytest.mark.parametrize('inside', [False, True], ids=['in the note', 'in an expand'])
def test_U30_shift_down_stops_at_a_code_blocks_last_line_end_then_takes_a_divider_as_a_line(app, inp, inside):
    note = sel_note(app, inside)
    note.click_text(200, 32 if inside else 10)
    inp.key('home')
    for _ in range(3):
        inp.key('shift+down')
    assert copied_now(app, inp) == 'work3 mount\n```\n' + SEL_CODE + '\n```'
    inp.key('shift+down')
    assert copied_now(app, inp) == 'work3 mount\n```\n' + SEL_CODE + '\n```\n\n---'
    inp.key('shift+down')
    assert copied_now(app, inp).endswith('---\n# Misc')


def test_U30_shift_up_takes_a_divider_as_a_line_then_stops_at_a_code_blocks_first_line_start(app, inp):
    note = sel_note(app, False)
    note.click_text(200, 10)
    inp.key('ctrl+end')
    inp.key('up')                           # the start of Misc
    inp.key('home')
    inp.key('shift+up')
    assert copied_now(app, inp) == '---'
    inp.key('shift+up')                     # the code's first line
    inp.key('shift+up')                     # its start, not past it
    assert copied_now(app, inp) == '```\n' + SEL_CODE + '\n```\n\n---'


def test_U30_shift_down_over_a_code_block_leaves_its_sideways_scroll(app, inp):
    from tests.e2e.driver import Atspi
    from tests.e2e.web import text_holding
    note = sel_note(app, False)
    note.click_text(200, 10)
    inp.key('home')
    for _ in range(3):                      # to the end of the long last line
        inp.key('shift+down')
    settle(0.5)
    acc, at = text_holding(note, 'mkdir')

    def left():
        return Atspi.Text.get_range_extents(acc, at, at + 1, Atspi.CoordType.SCREEN).x
    assert left() >= note.box[0], (left(), note.box)    # the line's start still in view
    inp.key('shift+down')                   # on past the divider below
    settle(0.5)
    assert left() >= note.box[0], (left(), note.box)



def test_I16_code_is_a_little_heavier_than_regular_near_ubuntus_size(app, inp):
    from tests.e2e.driver import Atspi, find_all
    note = sel_note(app, False)
    settle(0.5)

    def text_of(a):
        try:
            return Atspi.Text.get_text(a, 0, Atspi.Text.get_character_count(a))
        except Exception:
            return None
    acc = wait_until(lambda: next((a for a in find_all(note.frame, lambda a: a.get_text_iface() is not None)
                                   if text_of(a) == SEL_CODE), None), what="the block's text")
    # WebKit answers some offsets with the run before them.
    attrs = next(r[0] for r in (Atspi.Text.get_attribute_run(acc, o, True) for o in (1, 2)) if r[1] <= 1 < r[2])
    assert int(attrs.get('weight', 400)) == 500, attrs
    # Near the size Ubuntu's text editor shows a script. Which font draws
    # it, AT-SPI does not tell, naming the first of the list.
    assert attrs.get('size') == '10pt', attrs
