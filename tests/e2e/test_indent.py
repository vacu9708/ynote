"""IN. Tab and Shift+Tab on lines of text and code. Each case starts from an
empty note and makes what it starts from as a user does, with keys and text
(^tab is a key; a line break typed is Enter; /expand is chosen from the /
menu), then goes to the end of the note's first line, gives keys and text,
and checks what the note saves. See BEHAVIORS.md."""
import pytest

from tests.e2e.driver import wait_until
from tests.e2e.web import assert_saved, menu, put_image_on_clipboard, saved_blocks, start

# a, b, and c on lines of their own, as text or as code
ABC = ['a\nb\nc']
CODE_ABC = ['```a\nb\nc']
# Home on the first line, then Shift+Down twice: a and b, to the start of c.
TWO = ['^home', '^shift+down', '^shift+down']

CASES = {
    # text
    'IN1 Tab puts a tab at the cursor': (
        ['ab'], ['^home', '^right', '^tab'], "paragraph('a\\tb')"),
    'IN1 Tab at a line start indents it': (
        ['ab'], ['^home', '^tab'], "paragraph('\\tab')"),
    'IN1 Tab again goes further in': (
        ['ab'], ['^home', '^tab', '^tab'], "paragraph('\\t\\tab')"),
    'IN2 Shift+Tab takes the indent off, wherever the cursor is in the line': (
        ['ab'], ['^home', '^tab', '^end', '^shift+tab', 'X'], "paragraph('abX')"),
    'IN2 Shift+Tab on a line with no indent changes nothing and keeps the cursor': (
        ['ab'], ['^home', '^right', '^shift+tab', 'X'], "paragraph('aXb')"),
    'IN2 Shift+Tab takes one tab off, not all': (
        ['ab'], ['^home', '^tab', '^tab', '^shift+tab'], "paragraph('\\tab')"),
    'IN2 Shift+Tab takes spaces off, up to a tab': (
        ['      ab'], ['^shift+tab'], "paragraph('  ab')"),
    'IN2 Shift+Tab takes a few spaces and the tab after them as one': (
        ['  ', '^tab', 'ab'], ['^shift+tab'], "paragraph('ab')"),
    'IN2 Shift+Tab with the cursor in the indent leaves it at the line start': (
        ['^tab', '^tab', 'ab'], ['^home', '^right', '^shift+tab', 'X'], "paragraph('X\\tab')"),
    'IN3 Tab over lines indents each line the selection reaches, not the line it ends at the start of': (
        ABC, TWO + ['^tab'], "paragraph('\\ta') paragraph('\\tb') paragraph('c')"),
    'IN3 the selection stays on its lines': (
        ABC, TWO + ['^tab', '^tab', '^shift+tab'], "paragraph('\\ta') paragraph('\\tb') paragraph('c')"),
    'IN3 a selection made upward stays on its lines too': (
        ABC, ['^down', '^down', '^end', '^shift+up', '^shift+up', '^shift+home', '^tab', '^tab', '^shift+tab'],
        "paragraph('\\ta') paragraph('\\tb') paragraph('\\tc')"),
    'IN3 Shift+Tab over lines takes each line one tab off': (
        ['^tab', 'a\n', '^tab', '^tab', 'b\nc'], ['^ctrl+a', '^shift+tab'],
        "paragraph('a') paragraph('\\tb') paragraph('c')"),
    'IN3 the line a selection ends in the middle of is indented': (
        ABC, ['^home', '^shift+down', '^shift+right', '^tab'], "paragraph('\\ta') paragraph('\\tb') paragraph('c')"),
    'IN3 a selection from the end of a line goes in that line too': (
        ABC, ['^shift+right', '^tab'], "paragraph('\\ta') paragraph('b') paragraph('c')"),
    'IN4 Tab does not take empty lines in': (
        ['a\n\nb'], ['^ctrl+a', '^tab'], "paragraph('\\ta') paragraph() paragraph('\\tb')"),
    'IN5 Tab over text in one line indents it and keeps the text': (
        ['hello'], ['^home', '^shift+right', '^shift+right', '^tab'], "paragraph('\\thello')"),
    'IN5 a selected word in a line is not replaced by the tab': (
        ['hello world'], ['^ctrl+shift+left', '^tab'], "paragraph('\\thello world')"),
    'IN6 Tab indents a heading and a quote line': (
        ['ab', '^ctrl+h', '\n> cd'], ['^ctrl+a', '^tab'], "heading('\\tab') blockquote(paragraph('\\tcd'))"),
    'IN7 Ctrl+A and Tab indent every line, code lines too': (
        ['a\n```ls', '^down', 'b'], ['^ctrl+a', '^tab'], "paragraph('\\ta') code_block('\\tls') paragraph('\\tb')"),
    'IN7 Ctrl+Z gives the indent of every line back in one step': (
        ['a\n```ls', '^down', 'b'], ['^ctrl+a', '^tab', '^ctrl+z', '^tab'],
        "paragraph('\\ta') code_block('\\tls') paragraph('\\tb')"),
    'IN8 Tab in an expand title does nothing': (
        ['/expand', 'Title', '^down', 'body'], ['^tab', 'X'], "expand(expand_title('TitleX') paragraph('body'))"),
    'IN8 Shift+Tab in an expand title does nothing': (
        ['/expand', 'Title', '^down', 'body'], ['^shift+tab', 'X'], "expand(expand_title('TitleX') paragraph('body'))"),
    'IN8 Tab over a title and the lines in the expand indents the lines, not the title': (
        ['/expand', 'Title', '^down', 'body'], ['^ctrl+a', '^tab'], "expand(expand_title('Title') paragraph('\\tbody'))"),
    'IN9 Tab over items and lines beyond them changes nothing': (
        ['x\n- one\ntwo'], ['^ctrl+a', '^tab', '^ctrl+end', 'X'],
        "paragraph('x') bullet_list(list_item(paragraph('one')) list_item(paragraph('two'))) paragraph('X')"),
    'IN9 Tab on an item still indents the item': (
        ['- one\ntwo'], ['^down', '^tab'],
        "bullet_list(list_item(paragraph('one') bullet_list(list_item(paragraph('two')))))"),

    # code
    'IN10 Tab in a code block puts a tab at the cursor': (
        ['```ls'], ['^home', '^right', '^tab'], "code_block('l\\ts')"),
    'IN10 Tab at the start of a code line indents that line only': (
        CODE_ABC, ['^down', '^home', '^tab'], "code_block('a\\n\\tb\\nc')"),
    'IN11 Shift+Tab takes a code line indent off from anywhere in it': (
        ['```', '^tab', 'a\n', '^tab', 'b'], ['^down', '^end', '^shift+tab'], "code_block('\\ta\\nb')"),
    'IN11 Shift+Tab on a code line with no indent changes nothing': (
        ['```ab'], ['^shift+tab', 'X'], "code_block('abX')"),
    'IN11 Shift+Tab takes two-space indent off whole': (
        ['```  a\n    b'], ['^ctrl+a', '^shift+tab'], "code_block('a\\nb')"),
    'IN11 Shift+Tab takes four of five spaces': (
        ['```     a'], ['^shift+tab'], "code_block(' a')"),
    'IN12 Tab over code lines indents each, not the line it ends at the start of': (
        CODE_ABC, TWO + ['^tab'], "code_block('\\ta\\n\\tb\\nc')"),
    'IN12 the selection stays on its code lines': (
        CODE_ABC, TWO + ['^tab', '^tab', '^shift+tab'], "code_block('\\ta\\n\\tb\\nc')"),
    'IN12 Shift+Tab over code lines': (
        ['```', '^tab', 'a\n', '^tab', '^tab', 'b\nc'], ['^ctrl+a', '^shift+tab'], "code_block('a\\n\\tb\\nc')"),
    'IN12 Tab over code lines leaves its empty lines empty': (
        ['```a\n\nb'], TWO + ['^shift+end', '^tab'], "code_block('\\ta\\n\\n\\tb')"),
    'IN12 Tab over code text in one line indents the line and keeps the text': (
        ['```ab\ncd'], ['^down', '^home', '^shift+right', '^tab'], "code_block('ab\\n\\tcd')"),

    # the clipboard
    'IN14 indented lines copied and pasted keep their indent': (
        ['^tab', 'a\n', '^tab', '^tab', 'b\nc'], TWO + ['^ctrl+c', '^ctrl+end', '^enter', '^ctrl+v'],
        "paragraph('\\ta') paragraph('\\t\\tb') paragraph('c') paragraph('\\ta') paragraph('\\t\\tb')"),
}


def give(app, inp, steps):
    for step in steps:
        if step.startswith('^'):
            inp.key(step[1:])
        elif step.startswith('/'):
            inp.type(step)
            menu(app)
            inp.key('enter')
        else:
            inp.type(step)


@pytest.mark.parametrize('case', list(CASES))
def test_indent(app, inp, case):
    made, steps, expected = CASES[case]
    start(app)
    give(app, inp, made)
    inp.key('ctrl+home')
    inp.key('end')
    give(app, inp, steps)
    assert_saved(app, expected, last_line=False)


def test_IN13_tab_in_code_in_a_table_cell_indents_the_code_and_stays_in_the_cell(app, inp):
    start(app)
    give(app, inp, ['/table', '```a', '^home', '^tab', '^tab', '^shift+tab', '^shift+tab',
                    '^shift+tab',      # nothing to take off: the cursor stays
                    'X'])
    empty = ' '.join(['table_cell(paragraph())'] * 3)
    assert_saved(app, "table(table_row(table_header(code_block('Xa')) table_header(paragraph()) "
                      f"table_header(paragraph())) table_row({empty}) table_row({empty}))", last_line=False)


def test_IN15_tab_on_a_selected_image_indents_its_line_and_keeps_it(app, inp):
    start(app)
    inp.type('x')
    put_image_on_clipboard()
    inp.key('ctrl+v')
    wait_until(lambda: 'image' in saved_blocks(app), what='the image in the note')
    inp.key('left')             # the image selected
    inp.key('tab')
    assert_saved(app, "paragraph('\\tx' image())", last_line=False)
