"""S. Korean typed through an input method: see BEHAVIORS.md.

The keys go through ibus with its Korean engine (2-beolsik), as on a Korean
desktop: g k s r m f is 한글. What the note holds is read from what it saves.
"""
import time

import pytest

from tests.e2e.driver import TestError, extents, quiet, wait_until
from tests.e2e.test_files import first_line, made, pasted_link
from tests.e2e.web import WebNote

pytestmark = [pytest.mark.ime]

EXPAND_OPEN = '▾ '
EXPAND_END = '⁤'


def start(app, text='', **fields):
    """Ynote with one note, in the old format; the note's top left."""
    app.write_notes([dict({'id': 'test', 'title': 'test', 'text': text,
                           'x': 100, 'y': 80, 'w': 700, 'h': 500}, **fields)])
    app.start()
    x, y, _w, _h = extents(app.note('test').frame)
    return x, y


def composing(app, text):
    """Until the note shows text, still being composed: a click that is to
    come while composing comes after the input method has shown it."""
    from tests.e2e.web import text_shown
    text_shown(WebNote(app, app.note('test').frame), text)


def click(app, inp, x, y):
    """Click, and wait until the note's text takes keys: keys, and the key
    that turns Korean on, that came before were lost on a busy machine."""
    inp.click(x, y)
    WebNote(app, app.note('test').frame).wait_for_keys()


# Where the first line of text is, from the note's top left: below the title
# bar, inside the editor's padding.
FIRST_LINE = (150, 58)
FIRST_CELL = (25, 65)
EXPAND_TITLE = (60, 66)


def brief(node):
    """A block as kind(content), text as 'text'[marks]."""
    kind = node['type']
    if kind == 'text':
        marks = ','.join(m['type'] for m in node.get('marks', []))
        return repr(node['text']) + (f'[{marks}]' if marks else '')
    inner = ' '.join(brief(c) for c in node.get('content', []))
    return f'{kind}({inner})'


def assert_saved(app, expected, timeout=5):
    """The note's blocks, once saved, are as expected."""
    got = None
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        quiet()
        try:
            doc = app.saved_note('test')['doc']
            got = ' '.join(brief(b) for b in doc['content'])
        except (OSError, ValueError, KeyError, TestError):
            pass
        if got == expected:
            return
        time.sleep(0.2)
    assert got == expected


def test_S1_korean_is_saved_as_composed(app, inp):
    x, y = start(app)
    click(app, inp, x + FIRST_LINE[0], y + FIRST_LINE[1])
    inp.hangul()
    inp.type('gksrmf ')       # 한글, then a space
    inp.type('dkssud')        # 안녕, ended by Enter
    inp.key('enter')
    inp.type('rkqt')          # 값, as ㅂ and ㅅ join under 가
    inp.key('backspace')      # takes the last jamo: 갑
    inp.hangul()
    inp.type(' ok')
    assert_saved(app, "paragraph('한글 안녕') paragraph('갑 ok')")


def test_S2_enter_while_composing_in_a_list_starts_the_next_item(app, inp):
    x, y = start(app)
    click(app, inp, x + FIRST_LINE[0], y + FIRST_LINE[1])
    inp.type('- ')
    inp.hangul()
    inp.type('dkssud')        # 안녕
    inp.key('enter')
    inp.type('gksrmf')        # 한글
    inp.hangul()
    assert_saved(app, "bullet_list(list_item(paragraph('안녕')) "
                      "list_item(paragraph('한글'))) paragraph()")


def test_S3_typed_markdown_around_korean_makes_its_format(app, inp):
    x, y = start(app)
    click(app, inp, x + FIRST_LINE[0], y + FIRST_LINE[1])
    inp.hangul()
    inp.type('**rnfrrp** ')   # **굵게**
    inp.type('`zhem`')        # `코드`
    inp.hangul()
    assert_saved(app, "paragraph('굵게'[strong] ' ' '코드'[code])")


def test_S4_ctrl_b_while_composing_bolds_what_follows(app, inp):
    x, y = start(app)
    click(app, inp, x + FIRST_LINE[0], y + FIRST_LINE[1])
    inp.hangul()
    inp.type('rk')            # 가, still composing
    inp.key('ctrl+b')
    inp.type('sk')            # 나
    inp.hangul()
    assert_saved(app, "paragraph('가' '나'[strong])")


def test_S5_korean_in_a_table_cell_stays_on_its_line(app, inp):
    rows = [[{'text': 'k'}, {'text': 'v'}], [{'text': ''}, {'text': ''}]]
    x, y = start(app, '￼', tables=[{'offset': 0, 'rows': rows}])
    click(app, inp, x + FIRST_CELL[0], y + FIRST_CELL[1])
    inp.key('end')
    inp.key('backspace')      # an empty cell
    inp.hangul()
    inp.type('gksrmf')        # 한글
    inp.key('tab')            # the next cell, its text selected
    inp.type('dkssud')        # 안녕, in place of it
    inp.hangul()
    # A header cell's typing starts bold (U5).
    assert_saved(app, "table(table_row(table_header(paragraph('한글'[strong])) "
                      "table_header(paragraph('안녕'[strong]))) "
                      "table_row(table_cell(paragraph()) table_cell(paragraph()))) paragraph()")


def test_S6_korean_in_an_expand_stays_where_it_is_typed(app, inp):
    x, y = start(app, f'{EXPAND_OPEN}T\nx\n{EXPAND_END}')
    click(app, inp, x + EXPAND_TITLE[0], y + EXPAND_TITLE[1])
    inp.key('end')
    inp.hangul()
    inp.type('wpahr')         # 제목
    inp.key('down')
    inp.key('end')
    inp.type('sodyd')         # 내용
    inp.hangul()
    assert_saved(app, "expand(expand_title('T제목') paragraph('x내용')) paragraph()")


def test_S7_a_click_while_composing_keeps_the_syllable_once(app, inp):
    x, y = start(app)
    click(app, inp, x + FIRST_LINE[0], y + FIRST_LINE[1])
    inp.hangul()
    inp.type('gk')            # 하, still composing
    composing(app, '하')
    click(app, inp, x + 16, y + FIRST_LINE[1])   # on it
    inp.hangul()
    assert_saved(app, "paragraph('하')")


def test_S8_the_same_syllable_typed_twice_stays_twice(app, inp):
    x, y = start(app)
    click(app, inp, x + FIRST_LINE[0], y + FIRST_LINE[1])
    inp.hangul()
    inp.type('gkgk')          # 하하, the second still composing
    composing(app, '하하')
    click(app, inp, x + 16, y + FIRST_LINE[1])
    inp.hangul()
    assert_saved(app, "paragraph('하하')")


def test_S6b_korean_over_a_selection_to_an_expands_title_start_leaves_the_title(app, inp):
    x, y = start(app, f'a\n{EXPAND_OPEN}T\nx\n{EXPAND_END}')
    click(app, inp, x + FIRST_LINE[0], y + FIRST_LINE[1])
    inp.key('end')
    inp.key('shift+down')
    inp.key('shift+home')
    inp.hangul()
    inp.type('gksrmf')        # 한글
    inp.hangul()
    assert_saved(app, "paragraph('a한글') expand(expand_title('T') paragraph('x')) paragraph()")


def test_S9_tab_while_composing_in_code_keeps_the_syllable_and_puts_the_tab_after_it(app, inp):
    x, y = start(app)
    click(app, inp, x + FIRST_LINE[0], y + FIRST_LINE[1])
    inp.type('```')
    inp.hangul()
    inp.type('gksrmf')        # 한글, 글 still composing
    inp.key('tab')
    inp.type('dkssud')        # 안녕
    inp.hangul()
    assert_saved(app, "code_block('한글\\t안녕') paragraph()")


def test_S9_shift_tab_while_composing_takes_the_indent_off_and_keeps_the_syllable(app, inp):
    x, y = start(app)
    click(app, inp, x + FIRST_LINE[0], y + FIRST_LINE[1])
    inp.key('tab')
    inp.hangul()
    inp.type('gksrmf')        # 한글, 글 still composing
    inp.key('shift+tab')
    inp.hangul()
    assert_saved(app, "paragraph('한글')")


def test_S9_tab_while_composing_in_a_list_indents_the_item(app, inp):
    x, y = start(app)
    click(app, inp, x + FIRST_LINE[0], y + FIRST_LINE[1])
    inp.type('- a')
    inp.key('enter')
    inp.hangul()
    inp.type('gksrmf')        # 한글, 글 still composing
    inp.key('tab')
    inp.hangul()
    assert_saved(app, "bullet_list(list_item(paragraph('a') bullet_list(list_item(paragraph('한글'))))) paragraph()")


def test_S10_korean_typed_by_a_folder_link_goes_out_of_the_link(app, inp):
    pasted_link(app, made(app, 'display/'))
    inp.key('home')
    inp.hangul()
    inp.type('gksrmf')        # 한글, before the link
    inp.hangul()
    inp.key('right')          # after the link
    inp.hangul()
    inp.type('dkssud')        # 안녕
    inp.hangul()
    wait_until(lambda: first_line(app) == [('한글', False), ('display', True), ('안녕 end', False)],
               what='한글 before the link and 안녕 after it', timeout=5)


def test_S13_korean_typed_at_the_end_of_inline_code_goes_in_it_or_after_it(app, inp):
    x, y = start(app, 'ls', backtick_ranges=[[0, 2]])
    click(app, inp, x + FIRST_LINE[0], y + FIRST_LINE[1])
    inp.key('end')
    inp.hangul()
    inp.type('gksrmf')        # 한글, after the code
    inp.hangul()
    inp.key('home')
    inp.key('right')
    inp.key('right')
    inp.key('right')          # the code's end, in it
    inp.hangul()
    inp.type('dkssud')        # 안녕
    inp.hangul()
    assert_saved(app, "paragraph('ls안녕'[code] '한글')")


def test_S11_korean_typed_in_hidden_notes_finds_a_korean_title(app, inp):
    from tests.e2e.test_arrange import cards, hidden_titled
    hidden_titled(app, '카메라', 'yocto')
    inp.hangul()
    inp.type('zkapfk')                    # 카메라
    inp.hangul()
    wait_until(lambda: cards(app) == ['카메라'], what='the Korean title alone')


def test_S12_a_korean_title_names_a_code_block(app, inp):
    from tests.e2e.test_code_fold import CODE, typed
    from tests.e2e.web import assert_saved as saved
    note = typed(app, inp)
    note.press('Collapse block')
    inp.hangul()
    inp.type('qlfem')                     # 빌드
    inp.hangul()
    inp.key('enter')
    saved(app, f"paragraph('x') code_block['빌드' collapsed]({CODE!r}) paragraph('y')")


def test_S12_enter_ends_korean_typed_in_a_code_blocks_title_and_names_it(app, inp):
    from tests.e2e.test_code_fold import CODE, typed
    from tests.e2e.web import assert_saved as saved
    note = typed(app, inp)
    note.press('Collapse block')
    inp.hangul()
    inp.type('qlfem')                     # 빌드, still being composed
    inp.key('enter')
    saved(app, f"paragraph('x') code_block['빌드' collapsed]({CODE!r}) paragraph('y')")


def test_S11_enter_ends_korean_typed_in_hidden_notes_and_shows_the_note(app, inp):
    from tests.e2e.test_arrange import cards, hidden_titled
    hidden_titled(app, '카메라', 'yocto')
    inp.hangul()
    inp.type('zkapfk')                    # 카메라, still being composed
    wait_until(lambda: cards(app) == ['카메라'], what='the Korean title alone')
    inp.key('enter')
    app.note('카메라')


def test_S14_enter_ends_korean_in_the_reply_box_and_sends_it_whole(app, inp):
    from tests.e2e.driver import center
    from tests.e2e.test_agent import finished, reply_box, ynote, ynote_later
    x, y = start(app, 'parse makes tokens')
    note = WebNote(app, app.note('test').frame)
    waiting = ynote_later(app, 'wait', 'test')
    box = reply_box(note)
    inp.click(*center(box))
    quiet()
    inp.hangul()
    inp.type('xhzms')                     # 토큰
    inp.type(' ')
    inp.type('dkssud')                    # 안녕, still being composed
    inp.key('enter')
    inp.hangul()
    out, err = finished(waiting)
    assert out == 'reply:\n토큰 안녕\n', (out, err)
    reply_box(note, shown=False)
    # Nothing of it is left behind, in the box or in the note.
    assert ynote(app, 'read', 'test').stdout == 'parse makes tokens\n'
