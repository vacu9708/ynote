"""E. Formats, F. Markdown typed, G. lists, H. quotes, in a note.
Each case starts from a note in the old format, with the cursor at the end of its first line,
gives keys (^ctrl+b) and text, and checks what the note saves, leaving out
the empty line a note always ends with when its last block is no line. See
BEHAVIORS.md."""
import pytest

from tests.e2e.web import assert_saved, start



B, TODO, DONE, Q = '• ', '☐ ', '☑ ', '▍ '
# a; b with c under it; d
NEST = B + 'a\n' + B + 'b\n\t' + B + 'c\n' + B + 'd'
N = '\u2062 '                     # a numbered item, as 2.0's clipboard marks it
CODE_ANCHOR = '⁠'

P = "paragraph({})".format


def item(text, kind='list_item'):
    return f"{kind}(paragraph({text}))"


CASES = {
    # E. formats
    'E1 Ctrl+B bolds a selection': (
        ('ab',), {}, ['^shift+home', '^ctrl+b'], P("'ab'[strong]")),
    'E1 Ctrl+B with no selection bolds what is typed': (
        ('ab',), {}, ['^ctrl+b', 'c'], P("'ab' 'c'[strong]")),
    'E1 Ctrl+B again turns it off': (
        ('ab',), {}, ['^ctrl+b', '^ctrl+b', 'c'], P("'abc'")),
    'E2 after bold text, typing goes on bold': (
        ('ab',), {'bold_ranges': [[0, 2]]}, ['c'], P("'abc'[strong]")),
    'E3 at a line start, the text after counts': (
        ('ab',), {'bold_ranges': [[0, 2]]}, ['^home', 'x'], P("'xab'[strong]")),
    'E4 at a list item text start, the text after counts': (
        (B + 'ab',), {'bold_ranges': [[2, 4]]}, ['^home', 'x'],
        "bullet_list(" + item("'xab'[strong]") + ")"),
    'E5 at the left edge of bold within a line, bold is off': (
        ('abc',), {'bold_ranges': [[1, 3]]}, ['^home', '^right', 'x'], P("'ax' 'bc'[strong]")),
    'E6 Ctrl+B on a selection partly bold takes the bold off': (
        ('abcd',), {'bold_ranges': [[0, 2]]}, ['^shift+home', '^ctrl+b'], P("'abcd'")),
    'E7 bold turned off in bold text types plain there': (
        ('abcd',), {'bold_ranges': [[0, 4]]}, ['^home', '^right', '^right', '^ctrl+b', 'x'],
        P("'ab'[strong] 'x' 'cd'[strong]")),
    'E8 Enter turns every format off': (
        ('ab',), {'bold_ranges': [[0, 2]]}, ['^enter', 'c'], P("'ab'[strong]") + ' ' + P("'c'")),
    'E9 Ctrl+H makes the line a heading, and again takes it away': (
        ('ab',), {}, ['^ctrl+h'], "heading('ab')"),
    'E9 Ctrl+H again takes the heading away': (
        ('ab',), {'heading_ranges': [[0, 2]]}, ['^ctrl+h'], P("'ab'")),
    'E9 Ctrl+H makes every line of a selection a heading': (
        ('a\nb',), {}, ['^ctrl+a', '^ctrl+h'], "heading('a') heading('b') paragraph()"),
    'E10 Ctrl+H on an empty line makes what is typed a heading': (
        ('',), {}, ['^ctrl+h', 'x'], "heading('x') paragraph()"),
    'E11 a list item does not become a heading': (
        (B + 'a',), {}, ['^ctrl+h'], "bullet_list(" + item("'a'") + ") paragraph()"),
    'E11 a code line does not become a heading': (
        ('ls',), {'code_ranges': [[0, 2]]}, ['^ctrl+h'], "code_block('ls') paragraph()"),
    'E12 Enter at the end of a heading starts a plain line': (
        ('T',), {'heading_ranges': [[0, 1]]}, ['^enter', 'b'], "heading('T') paragraph('b')"),
    'E14 making a line a heading keeps its bold': (
        ('ab',), {'bold_ranges': [[0, 1]]}, ['^ctrl+h'], "heading('a'[strong] 'b')"),
    'E16 Ctrl+E makes a selection code': (
        ('ab',), {}, ['^shift+home', '^ctrl+e'], P("'ab'[code]")),
    'E16 Ctrl+E with no selection makes what is typed code': (
        ('a',), {}, ['^ctrl+e', 'b'], P("'a' 'b'[code]")),
    'E18 text typed right after inline code is plain': (
        ('ab',), {'backtick_ranges': [[0, 2]]}, ['c'], P("'ab'[code] 'c'")),
    'E18 text typed inside inline code is code': (
        ('ab',), {'backtick_ranges': [[0, 2]]}, ['^left', '^left', 'x'], P("'axb'[code]")),
    'E19 Left at the end of inline code goes in it, and what is typed on there is code': (
        ('ab',), {'backtick_ranges': [[0, 2]]}, ['^left', 'x', 'y'], P("'abxy'[code]")),
    'E19 Right at the end of inline code, in it, goes out of it': (
        ('ab',), {'backtick_ranges': [[0, 2]]}, ['^left', '^right', 'x'], P("'ab'[code] 'x'")),
    'E19 Right at the start of inline code goes in it': (
        ('ab',), {'backtick_ranges': [[0, 2]]}, ['^home', '^right', 'x'], P("'xab'[code]")),
    'E19 Left at the start of inline code, in it, goes out of it': (
        ('ab',), {'backtick_ranges': [[0, 2]]}, ['^home', '^right', '^left', 'x'], P("'x' 'ab'[code]")),
    'E19 text typed at the start of inline code is plain': (
        ('ab',), {'backtick_ranges': [[0, 2]]}, ['^home', 'x'], P("'x' 'ab'[code]")),
    'E19 Left onto the start of inline code from in it stays in it': (
        ('ab',), {'backtick_ranges': [[0, 2]]}, ['^left'] * 3 + ['x'], P("'xab'[code]")),
    'E19 Right onto the end of inline code from in it stays in it': (
        ('ab c',), {'backtick_ranges': [[0, 2]]}, ['^home', '^right', '^right', '^right', 'x'], P("'abx'[code] ' c'")),
    'E19 Backspace at the end of inline code, in it, leaves the caret in it': (
        ('ab',), {'backtick_ranges': [[0, 2]]}, ['^left', '^backspace', 'x'], P("'ax'[code]")),
    'E24 Enter does not carry inline code to the next line': (
        ('ab',), {'backtick_ranges': [[0, 2]]}, ['^enter', 'c'], P("'ab'[code]") + ' ' + P("'c'")),
    'E25 Ctrl+B on inline code makes it bold code': (
        ('x ls',), {'backtick_ranges': [[2, 4]]}, ['^shift+left', '^shift+left', '^ctrl+b'],
        P("'x ' 'ls'[strong,code]")),
    'E25 **`code`** typed makes bold code': (
        ('',), {}, ['**`ls`**'], P("'ls'[strong,code]") + ' paragraph()'),

    # F. Markdown typed
    'F1 **text** makes bold': (
        ('',), {}, ['a **bold**'], P("'a ' 'bold'[strong]") + ' paragraph()'),
    'F1 stars around spaces stay': (
        ('',), {}, ['** a **'], P("'** a **'") + ' paragraph()'),
    'F1 a glob stays': (
        ('',), {}, ['ls *.txt **x'], P("'ls *.txt **x'") + ' paragraph()'),
    'F2b ` typed before text that ends with ` makes it code': (
        ('hello`',), {}, ['^home', '`'], P("'hello'[code]")),
    'F2b the same within a line': (
        ('say hello` now',), {}, ['^home', '^right', '^right', '^right', '^right', '`'],
        P("'say ' 'hello'[code] ' now'")),
    'F1b ** typed before text that ends with ** makes it bold': (
        ('hello**',), {}, ['^home', '**'], P("'hello'[strong]")),
    'F10 [text](address) typed makes a link': (
        ('',), {}, ['see [docs](https://e.com/a)'], P("'see ' 'docs'[link]") + ' paragraph()'),
    'F2 `text` makes inline code, and what follows is plain': (
        ('',), {}, ['`ls` x'], P("'ls'[code] ' x'") + ' paragraph()'),
    'F3 backticks in a code block stay': (
        ('ls',), {'code_ranges': [[0, 2]]}, [' `a`'], "code_block('ls `a`') paragraph()"),
    'F3 backticks on two lines do not make code': (
        ('',), {}, ['`a', '^enter', 'b`'], P("'`a'") + ' ' + P("'b`'") + ' paragraph()'),
    'F4 # on an empty line makes a heading': (
        ('',), {}, ['# T'], "heading('T') paragraph()"),
    'F4 # before text makes its line a heading': (
        ('abc',), {}, ['^home', '# '], "heading('abc')"),
    'F4 # after text stays': (
        ('',), {}, ['a # b'], P("'a # b'") + ' paragraph()'),
    'F5 ``` on an empty line starts a code block': (
        ('',), {}, ['```', 'ls'], "code_block('ls') paragraph()"),
    'F5 ``` after text stays text': (
        ('',), {}, ['a ```'], P("'a ```'") + ' paragraph()'),
    'F6 - makes a bullet': (
        ('',), {}, ['- a'], "bullet_list(" + item("'a'") + ") paragraph()"),
    'F6 [ ] makes a to-do': (
        ('',), {}, ['[ ] a'], "bullet_list(" + item("'a'", 'todo') + ") paragraph()"),
    'F6 [ ] after a bullet makes it a to-do': (
        ('',), {}, ['- [ ] a'], "bullet_list(" + item("'a'", 'todo') + ") paragraph()"),
    'F6 - in a code block stays': (
        ('ls',), {'code_ranges': [[0, 2]]}, ['^enter', '- a'], "code_block('ls\\n- a') paragraph()"),
    'F7 > starts a quote': (
        ('',), {}, ['> a'], "blockquote(paragraph('a')) paragraph()"),
    'F8 a line of --- is a divider': (
        ('',), {}, ['---'], "horizontal_rule() paragraph()"),
    'F11 Ctrl+Z right after **bold** gives it as typed, and typing on makes nothing of it': (
        ('',), {}, ['**bold**', '^ctrl+z', ' x'], P("'**bold** x'") + ' paragraph()'),
    'F11 Redo after Ctrl+Z makes it bold again': (
        ('',), {}, ['**bold**', '^ctrl+z', '^ctrl+shift+z'], P("'bold'[strong]") + ' paragraph()'),
    'F11 Redo with Ctrl+Y does the same': (
        ('',), {}, ['**bold**', '^ctrl+z', '^ctrl+y'], P("'bold'[strong]") + ' paragraph()'),
    'F11 Redo after Ctrl+Z makes the heading again': (
        ('',), {}, ['# T', '^ctrl+z', '^ctrl+z', '^ctrl+shift+z', '^ctrl+shift+z'],
        "heading('T') paragraph()"),
    'F11 Backspace right after **bold** deletes a character of the bold text': (
        ('',), {}, ['**bold**', '^backspace'], P("'bol'[strong]") + ' paragraph()'),
    'F11 Ctrl+Z right after `code` gives it as typed': (
        ('',), {}, ['`ls`', '^ctrl+z', 'x'], P("'`ls`x'") + ' paragraph()'),
    'F11 Ctrl+Z right after a link gives it as typed': (
        ('',), {}, ['[x](http://a.b)', '^ctrl+z'], P("'[x](http://a.b)'") + ' paragraph()'),
    'F11 Ctrl+Z right after # gives it as typed': (
        ('',), {}, ['# ', '^ctrl+z', 'x'], P("'# x'") + ' paragraph()'),
    'F11 Ctrl+Z right after - gives it as typed': (
        ('',), {}, ['- ', '^ctrl+z', 'x'], P("'- x'") + ' paragraph()'),
    'F11 Ctrl+Z right after --- gives it as typed': (
        ('',), {}, ['---', '^ctrl+z', 'x'], P("'---x'") + ' paragraph()'),
    'F11 text typed after a rule is its own Ctrl+Z step': (
        ('',), {}, ['hi **bold**', 'x', '^ctrl+z'], P("'hi ' 'bold'[strong]") + ' paragraph()'),
    'F11 text typed after # is its own Ctrl+Z step': (
        ('',), {}, ['# ', 'T', '^ctrl+z'], "heading() paragraph()"),
    'F11 Ctrl+Z right after // gives the slashes as typed': (
        ('',), {}, ['a //', '^ctrl+z', ' b'], P("'a // b'") + ' paragraph()'),
    'F11 Backspace right after - takes the bullet away': (
        ('',), {}, ['- ', '^backspace', 'x'], P("'x'") + ' paragraph()'),

    # G. lists
    'G1 Ctrl+8 makes a bullet': (
        ('a',), {}, ['^ctrl+8'], "bullet_list(" + item("'a'") + ") paragraph()"),
    'G1 Ctrl+9 makes a to-do': (
        ('a',), {}, ['^ctrl+9'], "bullet_list(" + item("'a'", 'todo') + ") paragraph()"),
    'G1 Ctrl+8 on a to-do makes it a bullet': (
        (TODO + 'a',), {}, ['^ctrl+8'], "bullet_list(" + item("'a'") + ") paragraph()"),
    'G1 Ctrl+8 on a bullet takes it away': (
        (B + 'a',), {}, ['^ctrl+8'], P("'a'")),
    'G2 Enter starts the next item of the kind, a to-do unchecked': (
        (DONE + 'a',), {}, ['^enter', 'b'],
        "bullet_list(" + item("'a'", 'done') + " " + item("'b'", 'todo') + ") paragraph()"),
    'G2 Enter on an empty item ends the list': (
        (B + 'a',), {}, ['^enter', '^enter', 'b'], "bullet_list(" + item("'a'") + ") paragraph('b')"),
    'G3 Enter at an item start adds an empty item above': (
        (B + 'a',), {}, ['^home', '^enter'],
        "bullet_list(" + "list_item(paragraph()) " + item("'a'") + ") paragraph()"),
    'G3 Enter in an item text splits it': (
        (B + 'ab',), {}, ['^left', '^enter'],
        "bullet_list(" + item("'a'") + " " + item("'b'") + ") paragraph()"),
    'G4 Tab indents an item, Shift+Tab outdents it': (
        (B + 'a\n' + B + 'b',), {}, ['^down', '^tab'],
        "bullet_list(list_item(paragraph('a') bullet_list(" + item("'b'") + "))) paragraph()"),
    'G4 Shift+Tab outdents an item': (
        (B + 'a\n\t' + B + 'b',), {}, ['^down', '^shift+tab'],
        "bullet_list(" + item("'a'") + " " + item("'b'") + ") paragraph()"),
    'G5 Tab over a selection indents each item in it': (
        (B + 'a\n' + B + 'b\n' + B + 'c',), {}, ['^down', '^home', '^shift+down', '^shift+end', '^tab', 'X'],
        "bullet_list(list_item(paragraph('a') bullet_list(" + item("'X'") + "))) paragraph()"),
    'G6 Backspace at a top item start takes its marker': (
        (B + 'a',), {}, ['^home', '^backspace'], P("'a'")),
    'G6 Backspace at a nested item start outdents it': (
        (B + 'a\n\t' + B + 'b',), {}, ['^down', '^home', '^backspace'],
        "bullet_list(" + item("'a'") + " " + item("'b'") + ") paragraph()"),
    'G6b Backspace held on the last item empties it, goes up to the item before, and on': (
        (B + 'one\n' + B + 'tw',), {}, ['^down', '^end', '^backspace', '^backspace', '^backspace', '^backspace', 'X'],
        "bullet_list(" + item("'onX'") + ") paragraph()"),
    'G6b the same in a checklist': (
        (TODO + 'one\n' + TODO + 'tw',), {}, ['^down', '^end', '^backspace', '^backspace', '^backspace', '^backspace', 'X'],
        "bullet_list(" + item("'onX'", 'todo') + ") paragraph()"),
    'G6c Backspace on an empty numbered item goes up to the item before, and the numbers close up': (
        (N + 'a\n' + N + '\n' + N + 'c',), {}, ['^down', '^backspace', 'X'],
        "ordered_list(" + item("'aX'") + " " + item("'c'") + ") paragraph()"),
    'G6c Backspace at the start of an item with text joins it to the item before': (
        (B + 'a\n' + B + 'b',), {}, ['^down', '^home', '^backspace', 'X'], "bullet_list(" + item("'aXb'") + ") paragraph()"),
    'G6c the same in a checklist': (
        (TODO + 'a\n' + TODO + 'b',), {}, ['^down', '^home', '^backspace', 'X'],
        "bullet_list(" + item("'aXb'", 'todo') + ") paragraph()"),
    'G6c the same in a nested list': (
        (B + 'a\n\t' + B + 'n\n\t' + B + 'm',), {}, ['^down', '^down', '^home', '^backspace', 'X'],
        "bullet_list(list_item(paragraph('a') bullet_list(" + item("'nXm'") + "))) paragraph()"),
    'G6c Backspace joins the line above in a nested item, and the items under it go along': (
        (B + 'a\n\t' + B + 'n\n' + B + 'b\n\t' + B + 'm',), {}, ['^down', '^down', '^home', '^backspace', 'X'],
        "bullet_list(list_item(paragraph('a') bullet_list(" + item("'nXb'") + " " + item("'m'") + "))) paragraph()"),
    'G6b Backspace at the start of the line after a list joins it to the last item': (
        (B + 'one\nx',), {}, ['^down', '^home', '^backspace', 'Y'], "bullet_list(" + item("'oneYx'") + ")"),
    'G7 Delete at an item end joins the next item text': (
        (B + 'a\n' + B + 'b',), {}, ['^delete'], "bullet_list(" + item("'ab'") + ") paragraph()"),
    'G9 Ctrl+Enter checks the to-dos on the selected lines only': (
        (TODO + 'a\n' + TODO + 'b\n' + TODO + 'c',), {}, ['^shift+down', '^ctrl+enter'],
        "bullet_list(" + item("'a'", 'done') + " " + item("'b'", 'done') + " "
        + item("'c'", 'todo') + ") paragraph()"),
    'G9 Ctrl+Enter again unchecks them': (
        (DONE + 'a',), {}, ['^ctrl+enter'], "bullet_list(" + item("'a'", 'todo') + ") paragraph()"),
    'G13 Left from an item start goes to the end of the line before': (
        ('x\n' + B + 'a',), {}, ['^down', '^home', '^left', 'y'],
        P("'xy'") + " bullet_list(" + item("'a'") + ") paragraph()"),
    'G19 1. typed starts a numbered list, and Enter numbers the next item': (
        ('',), {}, ['1. a', '^enter', 'b'], "ordered_list(" + item("'a'") + " " + item("'b'") + ") paragraph()"),
    'G19 2. typed stays text': (
        ('',), {}, ['2. a'], P("'2. a'")),
    'G19 Enter on an empty numbered item ends the list': (
        (N + 'a',), {}, ['^enter', '^enter', 'b'], "ordered_list(" + item("'a'") + ") paragraph('b')"),
    'G20 Ctrl+7 numbers a line': (
        ('a',), {}, ['^ctrl+7'], "ordered_list(" + item("'a'") + ") paragraph()"),
    'G20 Ctrl+7 on a numbered item takes its number away': (
        (N + 'a',), {}, ['^ctrl+7'], P("'a'")),
    'G20 Ctrl+7 numbers a whole list of bullets and to-dos': (
        (B + 'a\n' + TODO + 'b',), {}, ['^ctrl+7'],
        "ordered_list(" + item("'a'") + " " + item("'b'") + ") paragraph()"),
    'G20 Ctrl+8 makes a numbered list bullets': (
        (N + 'a\n' + N + 'b',), {}, ['^ctrl+8'],
        "bullet_list(" + item("'a'") + " " + item("'b'") + ") paragraph()"),
    'G20 Ctrl+9 on a numbered item makes a to-do, in a bullet list': (
        (N + 'a',), {}, ['^ctrl+9'], "bullet_list(" + item("'a'", 'todo') + ") paragraph()"),
    'G20 [ ] typed in a numbered item makes a to-do, in a bullet list': (
        (N + 'a',), {}, ['^home', '[ ] '], "bullet_list(" + item("'a'", 'todo') + ") paragraph()"),
    'G21 Tab nests a numbered item in a numbered list': (
        (N + 'a\n' + N + 'b',), {}, ['^down', '^tab'],
        "ordered_list(list_item(paragraph('a') ordered_list(" + item("'b'") + "))) paragraph()"),
    'G15 Ctrl+8 in a code block does nothing': (
        ('ls',), {'code_ranges': [[0, 2]]}, ['^ctrl+8'], "code_block('ls') paragraph()"),

    "G4b Tab on a list's first item indents it, in an item with no line of its own": (
        (B + 'one\n' + B + 'two',), {}, ['^home', '^tab', '^end', 'X'],
        "bullet_list(list_item(bullet_list(" + item("'oneX'") + ")) " + item("'two'") + ")"),
    'G4b Tab again indents it further': (
        (B + 'one\n' + B + 'two',), {}, ['^home', '^tab', '^tab'],
        "bullet_list(list_item(bullet_list(list_item(bullet_list(" + item("'one'") + ")))) " + item("'two'") + ")"),
    'G4b Shift+Tab brings it back': (
        (B + 'one\n' + B + 'two',), {}, ['^home', '^tab', '^shift+tab'],
        "bullet_list(" + item("'one'") + " " + item("'two'") + ")"),
    'G4b Backspace at its start brings it back': (
        (B + 'one\n' + B + 'two',), {}, ['^home', '^tab', '^home', '^backspace'],
        "bullet_list(" + item("'one'") + " " + item("'two'") + ")"),
    'G4b Enter after it starts an item at its level, and Enter on that empty one goes out': (
        (B + 'one\n' + B + 'two',), {}, ['^home', '^tab', '^end', '^enter', 'a', '^enter', '^enter', 'b'],
        "bullet_list(list_item(bullet_list(" + item("'one'") + " " + item("'a'") + ")) " + item("'b'") + " " + item("'two'") + ")"),
    'G4b Delete at its end joins the next item': (
        (B + 'one\n' + B + 'two',), {}, ['^home', '^tab', '^end', '^delete'],
        "bullet_list(list_item(bullet_list(" + item("'onetwo'") + ")))"),
    'G4b Backspace at the next item joins it to the end of it': (
        (B + 'one\n' + B + 'two',), {}, ['^home', '^tab', '^down', '^home', '^backspace'],
        "bullet_list(list_item(bullet_list(" + item("'onetwo'") + ")))"),
    "G5b Tab over items from a list's first, bullets and to-dos, indents them together": (
        (B + 'one\n' + TODO + 'two\n' + B + 'three',), {}, ['^home', '^shift+down', '^shift+end', '^tab'],
        "bullet_list(list_item(bullet_list(" + item("'one'") + " " + item("'two'", 'todo') + ")) " + item("'three'") + ")"),
    'G5b Ctrl+A, beyond the list, and Tab leave the note as it is': (
        (B + 'one\n' + B + 'two',), {}, ['^ctrl+a', '^tab', '^ctrl+end', 'X'],
        "bullet_list(" + item("'one'") + " " + item("'two'") + ") paragraph('X')"),
    'G30 Shift+Enter in a bullet item breaks the line in the item': (
        (B + 'a',), {}, ['^shift+enter', 'b'], "bullet_list(" + item("'a' hard_break() 'b'") + ") paragraph()"),
    'G30 Shift+Enter in a numbered item breaks the line in the item, and the next item is numbered 2': (
        (N + 'a\n' + N + 'c',), {}, ['^up', '^end', '^shift+enter', 'b'],
        "ordered_list(" + item("'a' hard_break() 'b'") + " " + item("'c'") + ") paragraph()"),
    'G30 Shift+Enter in a to-do item breaks the line in the item': (
        (TODO + 'a',), {}, ['^shift+enter', 'b'],
        "bullet_list(" + item("'a' hard_break() 'b'", 'todo') + ") paragraph()"),
    'G30 Shift+Enter in a plain line breaks it': (
        ('ab',), {}, ['^left', '^shift+enter'], P("'a' hard_break() 'b'")),
    'G30 Enter after a break splits the item at the cursor, the line before it kept': (
        (B + 'a',), {}, ['^shift+enter', 'b', '^enter', 'c'],
        "bullet_list(" + item("'a' hard_break() 'b'") + " " + item("'c'") + ") paragraph()"),
    'G30 Backspace after a break takes it away': (
        (B + 'a',), {}, ['^shift+enter', '^backspace', 'b'], "bullet_list(" + item("'ab'") + ") paragraph()"),
    'G30 Shift+Enter keeps the bold typed on': (
        (B + 'a',), {}, ['^ctrl+b', '^shift+enter', 'b'], "bullet_list(" + item("'a' hard_break() 'b'[strong]") + ") paragraph()"),
    'G30 Shift+Enter over a selection replaces it': (
        (B + 'abc',), {}, ['^left', '^shift+left', '^shift+enter'],
        "bullet_list(" + item("'a' hard_break() 'c'") + ") paragraph()"),
    'G21 a numbered first item indented counts no number of its own': (
        ('\u2062 one\n\u2062 two',), {}, ['^home', '^tab'],
        "ordered_list(list_item(ordered_list(" + item("'one'") + ")) " + item("'two'") + ")"),
    'G4d Tab moves the item alone, its items under it staying where they are': (
        (NEST,), {}, ['^down', '^tab'],
        "bullet_list(list_item(paragraph('a') bullet_list(" + item("'b'") + " " + item("'c'") + ")) " + item("'d'") + ")"),
    'G4d Shift+Tab moves the item alone out, its items staying a level in': (
        (NEST,), {}, ['^down', '^shift+tab'],
        "bullet_list(" + item("'a'") + ") paragraph('b') bullet_list(list_item(bullet_list(" + item("'c'") + ")) "
        + item("'d'") + ")"),
    'G4d Tab over an item and the items under it moves them together': (
        (NEST,), {}, ['^down', '^home', '^shift+down', '^shift+end', '^tab'],
        "bullet_list(list_item(paragraph('a') bullet_list(list_item(paragraph('b') bullet_list(" + item("'c'")
        + ")))) " + item("'d'") + ")"),
    "G4d a nested list's first item goes deeper too": (
        (NEST,), {}, ['^down', '^down', '^tab'],
        "bullet_list(" + item("'a'") + " list_item(paragraph('b') bullet_list(list_item(bullet_list(" + item("'c'")
        + ")))) " + item("'d'") + ")"),
    'G5 Tab over bullets and to-dos after the first nests them all': (
        (B + 'one\n' + TODO + 'two\n' + B + 'three',), {}, ['^down', '^home', '^shift+down', '^shift+end', '^tab'],
        "bullet_list(list_item(paragraph('one') bullet_list(" + item("'two'", 'todo') + " " + item("'three'") + ")))"),

    # H. quotes
    'H2 Enter continues a quote': (
        (Q + 'a',), {}, ['^enter', 'b'], "blockquote(paragraph('a') paragraph('b')) paragraph()"),
    'H2 Enter on an empty quote line ends it': (
        (Q + 'a',), {}, ['^enter', '^enter', 'b'], "blockquote(paragraph('a')) paragraph('b')"),
}


@pytest.mark.parametrize('case', list(CASES))
def test_text(app, inp, case):
    (text,), ranges, steps, expected = CASES[case]
    # Right of the first line's text, away from a to-do's box.
    start(app, text, at=(200, 10), **ranges)
    for step in steps:
        if step.startswith('^'):
            inp.key(step[1:])
        else:
            inp.type(step)
    assert_saved(app, expected.removesuffix(' paragraph()'), last_line=False)


def test_G8_a_click_on_a_box_checks_it_without_moving_the_cursor(app, inp):
    note = start(app, TODO + 'a\n' + TODO + 'b', at=(200, 10))
    inp.key('down')
    note.click_text(0, 10)              # the first item's box
    inp.type('X')
    assert_saved(app, "bullet_list(done(paragraph('a')) todo(paragraph('bX')))", last_line=False)


def test_E19_at_the_end_of_inline_code_the_caret_is_drawn_in_its_box_or_after_it(app, inp):
    from tests.e2e.test_files import dark_columns, line_shot
    from tests.e2e.test_more import box
    note = start(app, 'ab', at=(200, 10), backtick_ranges=[[0, 2]])
    inp.key('home')
    away, _left = line_shot(note)
    inp.key('end')
    out, left = line_shot(note)
    inp.key('left')
    inside, _left = line_shot(note)
    x, _y, w, _h = box(note, 'b')
    out = [left + c for c in dark_columns(out, away)]
    inside = [left + c for c in dark_columns(inside, away)]
    # Out of it, past its padding and border; in it, by its last letter.
    assert out and min(out) >= x + w + 4, (out, x + w)
    assert inside and max(inside) <= x + w + 2, (inside, x + w)


def test_E25_bold_inline_code_is_drawn_bold(app, inp):
    # The same code, plain and bold: WebKit tells code's weight as normal
    # either way, so the pixels tell them apart.
    from tests.e2e.driver import Atspi, screenshot
    from tests.e2e.web import text_holding
    note = start(app, 'Lollol Lollol', at=(200, 10), backtick_ranges=[[0, 6], [7, 13]])
    for _ in range(6):
        inp.key('shift+left')
    inp.key('ctrl+b')
    inp.key('end')
    assert_saved(app, P("'Lollol'[code] ' ' 'Lollol'[strong,code]"), last_line=False)
    acc, at = text_holding(note, 'Lollol Lollol')

    def dark(start):
        box = Atspi.Text.get_range_extents(acc, start, start + 6, Atspi.CoordType.SCREEN)
        pb = screenshot('/tmp/ink.png', (box.x, box.y, box.width, box.height))
        n, stride, data = pb.get_n_channels(), pb.get_rowstride(), pb.get_pixels()
        return sum((data[y * stride + x * n] + data[y * stride + x * n + 1] + data[y * stride + x * n + 2]) / 3 < 160
                   for y in range(pb.get_height()) for x in range(pb.get_width()))
    plain, bold = dark(at), dark(at + 7)
    # Code is medium (500) and bold code the heaviest (800): less apart
    # than regular and bold, as bold in a heading is (U3).
    assert bold > plain * 1.08, (plain, bold)


def test_G4c_a_first_item_indented_is_drawn_a_level_in(app, inp):
    from tests.e2e.driver import Atspi
    from tests.e2e.web import text_holding
    note = start(app, B + 'one\n' + B + 'two', at=(200, 10))
    inp.key('home')
    inp.key('tab')
    assert_saved(app, "bullet_list(list_item(bullet_list(" + item("'one'") + ")) " + item("'two'") + ")",
                 last_line=False)

    def left(word):
        acc, at = text_holding(note, word)
        return Atspi.Text.get_range_extents(acc, at, at + 1, Atspi.CoordType.SCREEN).x
    assert 15 < left('one') - left('two') < 40, (left('one'), left('two'))


def test_G4_ctrl_z_right_after_typing_and_tab_takes_back_the_indent_only(app, inp):
    start(app)
    inp.type('- one\ntwo')
    inp.key('tab')
    inp.key('ctrl+z')
    assert_saved(app, "bullet_list(" + item("'one'") + " " + item("'two'") + ")", last_line=False)


def test_G4_ctrl_z_right_after_typing_and_shift_tab_takes_back_the_outdent_only(app, inp):
    start(app)
    inp.type('- one\n')
    inp.key('tab')
    inp.type('two')
    inp.key('shift+tab')
    inp.key('ctrl+z')
    assert_saved(app, "bullet_list(list_item(paragraph('one') bullet_list(" + item("'two'") + ")))",
                 last_line=False)
