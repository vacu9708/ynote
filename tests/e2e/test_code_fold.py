"""I17-I29. A code block collapsed to its title: see BEHAVIORS.md.

Each note is typed: a line, a code block, and a line after it.
"""
from tests.e2e.driver import Atspi, center, clipboard_text, extents, find_all, name, role, screenshot, \
    set_clipboard, settle, showing, wait_until
from tests.e2e.web import assert_saved, choose, start, text_holding

CODE = 'make all'


def typed(app, inp, before='x', after='y'):
    """A note of a line, a code block, and a line; the caret ends the last."""
    note = start(app, before)
    inp.key('enter')
    inp.type('```')
    inp.type(CODE)
    inp.key('ctrl+end')
    inp.type(after)
    assert_saved(app, f"paragraph({before!r}) code_block({CODE!r}) paragraph({after!r})")
    return note


def collapsed(app, inp, title='build', **kw):
    """The note typed, its block collapsed under title by Collapse block."""
    note = typed(app, inp, **kw)
    note.press('Collapse block')
    inp.type(title)
    inp.key('enter')
    assert_saved(app, f"paragraph({kw.get('before', 'x')!r}) code_block[{title!r} collapsed]({CODE!r}) "
                      f"paragraph({kw.get('after', 'y')!r})")
    return note


def collapse_in_turn(app, inp, note, titles, saved, last_line=True):
    """Collapse the blocks one after another, each under its title, and wait
    for the note to be saved as saved says after each one. A click right
    after keys can be taken before them: WebKit hands the page one key at a
    time, and a click at once, so on a busy machine the title got the text
    meant for the note."""
    for title, expected in zip(titles, saved):
        note.press('Collapse block')
        inp.type(title)
        inp.key('enter')
        assert_saved(app, expected, last_line=last_line)


def caret_in_code(note):
    """Whether the caret is in the block's code: the keys that put it there
    have been taken by the page."""
    try:
        acc, start_at = text_holding(note, CODE)
        return start_at <= Atspi.Text.get_caret_offset(acc) <= start_at + len(CODE)
    except Exception:
        return False


def code_shown(note):
    """Whether the block's code is drawn."""
    try:
        acc, start_at = text_holding(note, CODE)
    except Exception:
        return False
    box = Atspi.Text.get_range_extents(acc, start_at, start_at + len(CODE), Atspi.CoordType.SCREEN)
    return showing(acc) and box.width > 0 and box.height > 0


def title_field(note):
    return wait_until(lambda: next((a for a in find_all(note.frame, lambda a: name(a) == 'Code block title'
                                                        and role(a) in ('entry', 'embedded'))
                                    if showing(a)), None), what='the title field')


def test_I17_collapse_names_a_block_and_shows_its_title_alone_with_run_and_copy(app, inp):
    note = collapsed(app, inp)
    wait_until(lambda: not code_shown(note), what='the code unseen')
    assert 'Expand block' in note.buttons()
    # Copy, shown on the collapsed block, copies its code.
    set_clipboard('-')
    copy = note.find_button('Copy')
    inp.click(*center(copy))
    wait_until(lambda: clipboard_text() == CODE, what='the code copied')


def test_I17_a_collapsed_block_opens_collapsed(app, inp):
    collapsed(app, inp)
    app.quit()
    app.start()
    from tests.e2e.web import WebNote
    note = WebNote(app, app.note('test').frame)
    assert 'Expand block' in note.buttons()
    assert not code_shown(note)


def test_I18_esc_while_naming_leaves_the_block_as_it_was(app, inp):
    note = typed(app, inp)
    note.press('Collapse block')
    inp.type('build')
    inp.key('esc')
    settle(0.3)
    assert_saved(app, f"paragraph('x') code_block({CODE!r}) paragraph('y')")
    assert code_shown(note)


def test_I18_enter_with_no_title_leaves_the_block_as_it_was(app, inp):
    note = typed(app, inp)
    note.press('Collapse block')
    inp.key('enter')
    settle(0.3)
    assert_saved(app, f"paragraph('x') code_block({CODE!r}) paragraph('y')")
    assert code_shown(note)


def test_I19_the_chevron_expands_and_collapses_and_keeps_the_title(app, inp):
    note = collapsed(app, inp)
    note.press('Expand block')
    assert_saved(app, f"paragraph('x') code_block['build']({CODE!r}) paragraph('y')")
    wait_until(lambda: code_shown(note), what='the code shown')
    note.press('Collapse block')
    assert_saved(app, f"paragraph('x') code_block['build' collapsed]({CODE!r}) paragraph('y')")


def test_I19_ctrl_z_takes_back_naming_and_collapsing_in_one_step(app, inp):
    note = collapsed(app, inp)
    inp.key('ctrl+z')
    assert_saved(app, f"paragraph('x') code_block({CODE!r}) paragraph('y')")
    wait_until(lambda: code_shown(note), what='the code shown')


def test_I20_right_and_left_go_over_a_collapsed_block(app, inp):
    collapsed(app, inp)
    inp.key('ctrl+home')
    inp.key('end')
    inp.key('right')
    inp.type('R')
    inp.key('left')
    inp.key('left')
    inp.type('L')
    assert_saved(app, f"paragraph('xL') code_block['build' collapsed]({CODE!r}) paragraph('Ry')")


def test_I20_down_and_up_go_over_a_collapsed_block(app, inp):
    collapsed(app, inp)
    inp.key('ctrl+home')
    inp.key('down')
    inp.type('D')
    inp.key('up')
    inp.type('U')
    assert_saved(app, f"paragraph('xU') code_block['build' collapsed]({CODE!r}) paragraph('Dy')")


def test_I21_backspace_after_a_collapsed_block_selects_it_then_takes_it(app, inp):
    collapsed(app, inp)
    inp.key('home')
    inp.key('backspace')
    settle(0.2)
    assert_saved(app, f"paragraph('x') code_block['build' collapsed]({CODE!r}) paragraph('y')")
    inp.key('backspace')
    assert_saved(app, "paragraph('x') paragraph('y')")


def test_I21_delete_before_a_collapsed_block_selects_it_then_takes_it(app, inp):
    collapsed(app, inp)
    inp.key('ctrl+home')
    inp.key('end')
    inp.key('delete')
    settle(0.2)
    assert_saved(app, f"paragraph('x') code_block['build' collapsed]({CODE!r}) paragraph('y')")
    inp.key('delete')
    assert_saved(app, "paragraph('x') paragraph('y')")


def test_I21_backspace_on_an_empty_line_after_a_collapsed_block_takes_the_line_then_selects_it(app, inp):
    two_collapsed(app, inp)
    inp.key('ctrl+home')
    inp.key('end')
    inp.key('right')                        # a line made between A and B
    inp.type('M')
    inp.key('backspace')                    # an empty line, kept
    assert_saved(app, "paragraph('x') code_block['A' collapsed]('one') paragraph() "
                      "code_block['B' collapsed]('two') paragraph('y')")
    inp.key('backspace')                    # the line goes, A selected
    assert_saved(app, "paragraph('x') code_block['A' collapsed]('one') code_block['B' collapsed]('two') "
                      "paragraph('y')")
    inp.key('backspace')                    # A goes
    assert_saved(app, "paragraph('x') code_block['B' collapsed]('two') paragraph('y')")


def test_I21_delete_on_an_empty_line_before_a_collapsed_block_takes_the_line_then_selects_it(app, inp):
    two_collapsed(app, inp)
    inp.key('ctrl+home')
    inp.key('end')
    inp.key('right')
    inp.type('M')
    inp.key('backspace')
    assert_saved(app, "paragraph('x') code_block['A' collapsed]('one') paragraph() "
                      "code_block['B' collapsed]('two') paragraph('y')")
    inp.key('delete')                       # the line goes, B selected
    assert_saved(app, "paragraph('x') code_block['A' collapsed]('one') code_block['B' collapsed]('two') "
                      "paragraph('y')")
    inp.key('delete')                       # B goes
    assert_saved(app, "paragraph('x') code_block['A' collapsed]('one') paragraph('y')")


def accent_pixels(box):
    """How many pixels in box are of the accent's blue, as a selected
    block's edge."""
    pb = screenshot('/tmp/e2e-area.png', box)
    n, stride, data = pb.get_n_channels(), pb.get_rowstride(), pb.get_pixels()
    return sum(1 for y in range(pb.get_height()) for x in range(pb.get_width())
               if data[y * stride + x * n + 2] > data[y * stride + x * n] + 100)


def test_I29_a_collapsed_block_selected_is_drawn_selected(app, inp):
    note = collapsed(app, inp)
    x, y, w, h = extents(title_field(note))
    head = (x - 40, y - 10, w + 60, h + 20)   # the head's edge around its title
    assert accent_pixels(head) == 0
    inp.key('home')
    inp.key('backspace')                    # the block selected
    wait_until(lambda: accent_pixels(head) > w, what='the block drawn selected')
    inp.key('right')                        # the caret back on y
    wait_until(lambda: accent_pixels(head) == 0, what='the block drawn as before')


def test_I22_a_find_match_in_a_collapsed_block_opens_it_while_current(app, inp):
    note = collapsed(app, inp, before='call')
    inp.key('ctrl+f')
    inp.type('all')                         # in "call"
    settle(0.3)
    assert not code_shown(note)
    inp.key('enter')                        # in the code
    wait_until(lambda: code_shown(note), what='the block opened')
    inp.key('enter')                        # back in "call"
    wait_until(lambda: not code_shown(note), what='the block collapsed again')


def test_I23_copy_as_markdown_takes_a_collapsed_block_as_plain_code(app, inp):
    collapsed(app, inp)
    set_clipboard('-')
    inp.key('ctrl+shift+m')
    wait_until(lambda: clipboard_text() not in (None, '-'), what='a copy')
    assert clipboard_text() == f'x\n```\n{CODE}\n```\ny'


def test_I24_a_title_emptied_expands_the_block(app, inp):
    note = collapsed(app, inp)
    inp.click(*center(title_field(note)))
    inp.key('ctrl+a')
    inp.key('backspace')
    inp.key('enter')
    assert_saved(app, f"paragraph('x') code_block({CODE!r}) paragraph('y')")
    wait_until(lambda: code_shown(note), what='the code shown')


def test_I25_a_title_changed_is_kept(app, inp):
    note = collapsed(app, inp)
    inp.click(*center(title_field(note)))
    inp.key('end')
    inp.type(' board')
    inp.key('enter')
    assert_saved(app, f"paragraph('x') code_block['build board' collapsed]({CODE!r}) paragraph('y')")
    # The caret back where it was in the text, typing goes there.
    inp.type('Z')
    assert_saved(app, f"paragraph('x') code_block['build board' collapsed]({CODE!r}) paragraph('yZ')")


def test_I17_collapsed_with_the_caret_in_it_the_caret_goes_after_it(app, inp):
    note = typed(app, inp)
    inp.key('ctrl+home')
    inp.key('down')                         # into the code
    wait_until(lambda: caret_in_code(note), what='the caret in the code')
    note.press('Collapse block')
    inp.type('build')
    inp.key('enter')
    inp.type('Z')
    assert_saved(app, f"paragraph('x') code_block['build' collapsed]({CODE!r}) paragraph('Zy')")


def test_I26_a_collapsed_block_copied_is_pasted_collapsed(app, inp):
    collapsed(app, inp)
    inp.key('home')
    inp.key('backspace')                    # the block selected
    inp.key('ctrl+c')
    inp.key('ctrl+end')
    inp.key('ctrl+v')
    assert_saved(app, f"paragraph('x') code_block['build' collapsed]({CODE!r}) paragraph('y') "
                      f"code_block['build' collapsed]({CODE!r})", last_line=False)


def two_collapsed(app, inp):
    """A line, two collapsed blocks one right after the other, and a line."""
    note = start(app, 'x')
    inp.key('enter')
    inp.type('```')
    inp.type('one')
    inp.key('down')                         # out, onto the last line
    inp.type('```')
    inp.type('two')
    inp.key('ctrl+end')
    inp.type('y')
    assert_saved(app, "paragraph('x') code_block('one') code_block('two') paragraph('y')")
    # The first block's, then, titled, the second's.
    collapse_in_turn(app, inp, note, ('A', 'B'), [
        "paragraph('x') code_block['A' collapsed]('one') code_block('two') paragraph('y')",
        "paragraph('x') code_block['A' collapsed]('one') code_block['B' collapsed]('two') paragraph('y')"])
    return note


def test_I20_down_and_up_go_over_two_collapsed_blocks(app, inp):
    two_collapsed(app, inp)
    inp.key('ctrl+home')
    inp.key('down')
    inp.type('D')
    inp.key('up')
    inp.type('U')
    assert_saved(app, "paragraph('xU') code_block['A' collapsed]('one') code_block['B' collapsed]('two') "
                      "paragraph('Dy')")


def test_I20_left_between_two_collapsed_blocks_makes_a_line_there(app, inp):
    two_collapsed(app, inp)
    inp.key('home')
    inp.key('left')
    inp.type('M')
    assert_saved(app, "paragraph('x') code_block['A' collapsed]('one') paragraph('M') "
                      "code_block['B' collapsed]('two') paragraph('y')")


def test_I20_right_between_two_collapsed_blocks_makes_a_line_there(app, inp):
    two_collapsed(app, inp)
    inp.key('ctrl+home')
    inp.key('end')
    inp.key('right')
    inp.type('M')
    assert_saved(app, "paragraph('x') code_block['A' collapsed]('one') paragraph('M') "
                      "code_block['B' collapsed]('two') paragraph('y')")


def test_I20_up_above_a_collapsed_block_first_in_a_note_makes_a_line_there(app, inp):
    note = start(app, '')
    inp.type('```')
    inp.type(CODE)
    inp.key('ctrl+end')
    inp.type('y')
    # Saved before the block is collapsed, as typed() does: keys and a click
    # reach the page by ways of their own, so a click right after the keys
    # could be taken before them, and the title got what was meant for the
    # code.
    assert_saved(app, f"code_block({CODE!r}) paragraph('y')")
    note.press('Collapse block')
    inp.type('build')
    inp.key('enter')
    inp.key('home')
    inp.key('up')
    inp.type('T')
    assert_saved(app, f"paragraph('T') code_block['build' collapsed]({CODE!r}) paragraph('y')")


def test_I20_shift_right_selects_a_collapsed_block_whole(app, inp):
    collapsed(app, inp)
    inp.key('ctrl+home')
    inp.key('end')
    inp.key('shift+right')
    inp.type('Z')
    assert_saved(app, "paragraph('xZy')")


def test_I20_shift_down_selects_a_collapsed_block_whole(app, inp):
    collapsed(app, inp)
    inp.key('ctrl+home')
    inp.key('end')
    inp.key('shift+down')
    inp.key('shift+end')
    inp.type('Z')
    assert_saved(app, "paragraph('xZ')")


def titled_open(app, inp):
    """The note typed, its block titled and expanded."""
    note = collapsed(app, inp)
    note.press('Expand block')
    assert_saved(app, f"paragraph('x') code_block['build']({CODE!r}) paragraph('y')")
    return note


def test_I27_down_onto_a_titled_block_goes_into_its_code_not_its_title(app, inp):
    titled_open(app, inp)
    inp.key('ctrl+home')
    inp.key('down')
    inp.key('home')
    inp.type('Z')
    assert_saved(app, f"paragraph('x') code_block['build']({'Z' + CODE!r}) paragraph('y')")


def test_I27_up_from_a_titled_blocks_code_goes_to_the_line_above(app, inp):
    titled_open(app, inp)
    inp.key('ctrl+home')
    inp.key('down')
    inp.key('up')
    inp.type('Z')
    assert_saved(app, f"paragraph('xZ') code_block['build']({CODE!r}) paragraph('y')")


def test_I27_left_and_right_go_by_a_titled_block_as_by_any(app, inp):
    titled_open(app, inp)
    inp.key('ctrl+home')
    inp.key('end')
    inp.key('right')                        # into the code
    inp.type('R')
    inp.key('left')
    inp.key('left')                         # out, to the end of x
    inp.type('L')
    assert_saved(app, f"paragraph('xL') code_block['build']({'R' + CODE!r}) paragraph('y')")


def test_I20_a_line_made_between_collapsed_blocks_goes_if_left_empty(app, inp):
    two_collapsed(app, inp)
    inp.key('home')
    inp.key('left')                         # a line made between them
    inp.key('right')                        # left as it is: over B, to y
    inp.type('R')
    assert_saved(app, "paragraph('x') code_block['A' collapsed]('one') code_block['B' collapsed]('two') "
                      "paragraph('Ry')")


# ---------------------------------------------------------------- dragging

def char_point(note, needle, index, side='left'):
    """The screen point at the left or right edge of needle's index-th
    character, halfway down."""
    acc, at = text_holding(note, needle)
    box = Atspi.Text.get_character_extents(acc, at + index, Atspi.CoordType.SCREEN)
    # A pixel or two in from the edge toward the side, so the point is
    # beside that edge, not between two characters.
    return (box.x + (box.width + 2 if side == 'right' else 1), box.y + box.height // 2)


def past_the_end(note, line):
    """A point right of a line's end, on that line."""
    x, y = char_point(note, line, len(line) - 1, 'right')
    return x + 30, y


def test_I28_a_drag_over_a_collapsed_block_selects_it_whole(app, inp):
    note = collapsed(app, inp, before='first', after='last')
    inp.drag(char_point(note, 'first', 0), past_the_end(note, 'last'))
    inp.type('Z')
    assert_saved(app, "paragraph('Z')")


def test_I28_a_drag_up_over_a_collapsed_block_selects_it_whole(app, inp):
    note = collapsed(app, inp, before='first', after='last')
    inp.drag(past_the_end(note, 'last'), char_point(note, 'first', 0))
    inp.type('Z')
    assert_saved(app, "paragraph('Z')")


def test_I28_a_drag_ending_on_a_collapsed_blocks_title_takes_it_whole(app, inp):
    note = collapsed(app, inp, before='first', after='last')
    inp.drag(char_point(note, 'first', 2), center(title_field(note)))
    inp.type('Z')
    # The block whole, as going up, never a part of its code unseen.
    assert_saved(app, "paragraph('fiZlast')")


def test_I28_a_drag_up_ending_on_a_collapsed_blocks_title_takes_it_whole(app, inp):
    note = collapsed(app, inp, before='first', after='last')
    inp.drag(past_the_end(note, 'last'), center(title_field(note)))
    inp.type('Z')
    # The block whole, never a part of its code unseen, and what is typed
    # goes in place of it and of the line.
    assert_saved(app, "paragraph('firstZ')")


def titles(note):
    """The titles of the note's titled blocks, top first."""
    fields = wait_until(lambda: [a for a in find_all(note.frame, lambda a: name(a) == 'Code block title'
                                                     and role(a) in ('entry', 'embedded')) if showing(a)],
                        what='the title fields')
    return sorted(fields, key=lambda a: extents(a)[1])


def test_I28_a_drag_ending_on_the_first_of_two_collapsed_blocks_takes_it_alone(app, inp):
    note = two_collapsed(app, inp)
    inp.drag(char_point(note, 'x', 0), center(titles(note)[0]))
    inp.type('Z')
    assert_saved(app, "paragraph('Z') code_block['B' collapsed]('two') paragraph('y')")


def test_I28_a_drag_up_ending_on_the_second_of_two_collapsed_blocks_takes_it_alone(app, inp):
    note = two_collapsed(app, inp)
    inp.drag(past_the_end(note, 'y'), center(titles(note)[1]))
    inp.type('Z')
    assert_saved(app, "paragraph('x') code_block['A' collapsed]('one') paragraph('Z')")


def selection_pixels(box):
    """How many pixels in box are of the selection's color on the note's
    yellow: light, and not yellow."""
    pb = screenshot('/tmp/e2e-area.png', box)
    n, stride, data = pb.get_n_channels(), pb.get_rowstride(), pb.get_pixels()
    return sum(1 for y in range(pb.get_height()) for x in range(pb.get_width())
               if 150 < data[y * stride + x * n] < 230
               and data[y * stride + x * n + 2] > data[y * stride + x * n] - 40)


def test_I28_a_drag_ending_on_the_second_of_two_collapsed_blocks_takes_both(app, inp):
    note = two_collapsed(app, inp)
    inp.drag(char_point(note, 'x', 0), center(titles(note)[1]))
    inp.type('Z')
    assert_saved(app, "paragraph('Zy')")


def test_I28_a_press_on_a_chevron_moved_a_little_selects_nothing(app, inp):
    note = two_collapsed(app, inp)
    x, y = center(note.button('Expand block'))
    inp.drag((x, y), (x + 3, y + 4))
    inp.type('Z')
    # The first block opened, nothing selected: Z goes where the caret was.
    assert_saved(app, "paragraph('x') code_block['A']('one') code_block['B' collapsed]('two') paragraph('yZ')")


def first_two_collapsed(app, inp):
    """Two collapsed blocks first in a note, one after the other, and a
    line."""
    note = start(app, '')
    inp.type('```')
    inp.type('one')
    inp.key('down')                         # out, onto the last line
    inp.type('```')
    inp.type('two')
    inp.key('ctrl+end')
    inp.type('y')
    assert_saved(app, "code_block('one') code_block('two') paragraph('y')")
    collapse_in_turn(app, inp, note, ('A', 'B'), [
        "code_block['A' collapsed]('one') code_block('two') paragraph('y')",
        "code_block['A' collapsed]('one') code_block['B' collapsed]('two') paragraph('y')"])
    return note


def test_I28_a_drag_up_to_a_collapsed_block_first_in_a_note_takes_all_it_passes(app, inp):
    note = first_two_collapsed(app, inp)
    inp.drag(past_the_end(note, 'y'), center(titles(note)[0]))
    inp.type('Z')
    assert_saved(app, "paragraph('Z')")


def test_I28_shift_down_over_a_collapsed_block_leaves_code_after_it(app, inp):
    note = start(app, 'x')
    inp.key('enter')
    inp.type('```')
    inp.type('one')
    inp.key('down')
    inp.type('```')
    inp.type('two')
    inp.key('ctrl+end')
    inp.type('y')
    assert_saved(app, "paragraph('x') code_block('one') code_block('two') paragraph('y')")
    note.press('Collapse block')            # the first block's
    inp.type('A')
    inp.key('enter')
    assert_saved(app, "paragraph('x') code_block['A' collapsed]('one') code_block('two') paragraph('y')")
    inp.key('ctrl+home')
    inp.key('shift+down')                   # x and A, not into the code after
    inp.type('Z')
    assert_saved(app, "paragraph('Z') code_block('two') paragraph('y')")


def test_I20_a_line_made_and_left_for_another_goes(app, inp):
    first_two_collapsed(app, inp)
    inp.key('ctrl+end')
    inp.key('home')
    inp.key('left')                         # a line made between A and B
    inp.key('left')                         # one made above A, the first gone
    inp.type('Z')
    assert_saved(app, "paragraph('Z') code_block['A' collapsed]('one') code_block['B' collapsed]('two') "
                      "paragraph('y')")


def test_I28_a_drag_in_a_titled_blocks_code_selects_what_it_passes(app, inp):
    note = collapsed(app, inp)
    note.press('Expand block')
    assert_saved(app, f"paragraph('x') code_block['build']({CODE!r}) paragraph('y')")
    inp.drag(char_point(note, CODE, 0), char_point(note, CODE, 3, 'right'))
    inp.type('Z')
    assert_saved(app, "paragraph('x') code_block['build']('Z all') paragraph('y')")


def test_I28_a_drag_ending_on_a_titled_blocks_head_ends_at_its_code(app, inp):
    note = collapsed(app, inp, before='first', after='last')
    note.press('Expand block')
    assert_saved(app, f"paragraph('first') code_block['build']({CODE!r}) paragraph('last')")
    inp.drag(char_point(note, 'first', 2), center(title_field(note)))
    inp.type('Z')
    # The line and the code joined, as from a line into any code block.
    assert_saved(app, f"paragraph({'fiZ' + CODE!r}) paragraph('last')")


def test_I20_ctrl_home_above_a_collapsed_block_first_in_a_note_makes_a_line_there(app, inp):
    first_two_collapsed(app, inp)
    inp.key('ctrl+home')
    inp.type('Z')
    assert_saved(app, "paragraph('Z') code_block['A' collapsed]('one') code_block['B' collapsed]('two') "
                      "paragraph('y')")


def test_I20_ctrl_shift_home_takes_a_collapsed_block_first_in_a_note(app, inp):
    first_two_collapsed(app, inp)
    inp.key('ctrl+shift+home')
    inp.type('Z')
    assert_saved(app, "paragraph('Z')")


def one_collapsed_then_code(app, inp):
    """A line, a collapsed block, an open code block right after it, and a
    line."""
    note = start(app, 'x')
    inp.key('enter')
    inp.type('```')
    inp.type('one')
    inp.key('down')
    inp.type('```')
    inp.type('two')
    inp.key('ctrl+end')
    inp.type('y')
    assert_saved(app, "paragraph('x') code_block('one') code_block('two') paragraph('y')")
    note.press('Collapse block')            # the first block's
    inp.type('A')
    inp.key('enter')
    assert_saved(app, "paragraph('x') code_block['A' collapsed]('one') code_block('two') paragraph('y')")
    return note


def test_I28_right_on_a_selection_ending_at_a_collapsed_blocks_edge_makes_a_line_there(app, inp):
    one_collapsed_then_code(app, inp)
    inp.key('ctrl+home')
    inp.key('shift+down')                   # x and A, to A's edge
    inp.key('right')
    inp.type('Z')
    assert_saved(app, "paragraph('x') code_block['A' collapsed]('one') paragraph('Z') code_block('two') "
                      "paragraph('y')")


def test_I28_left_on_a_selection_ending_at_a_collapsed_blocks_edge_makes_a_line_there(app, inp):
    first_two_collapsed(app, inp)
    inp.key('ctrl+end')
    inp.key('shift+up')                     # y, B, and A, to the note's start
    inp.key('left')
    inp.type('Z')
    assert_saved(app, "paragraph('Z') code_block['A' collapsed]('one') code_block['B' collapsed]('two') "
                      "paragraph('y')")


def test_I28_shift_down_over_a_divider_stops_at_a_collapsed_blocks_edge(app, inp):
    note = start(app, 'x\n---\ny')
    inp.key('ctrl+end')
    inp.key('home')
    inp.key('enter')                        # an empty line above y
    inp.key('up')
    inp.type('```')
    inp.type('one')
    assert_saved(app, "paragraph('x') horizontal_rule() code_block('one') paragraph('y')")
    note.press('Collapse block')
    inp.type('A')
    inp.key('enter')
    assert_saved(app, "paragraph('x') horizontal_rule() code_block['A' collapsed]('one') paragraph('y')")
    inp.key('ctrl+home')
    inp.key('shift+down')                   # x and the divider, not A
    inp.type('Z')
    assert_saved(app, "paragraph('Z') code_block['A' collapsed]('one') paragraph('y')")


def test_I21_backspace_after_an_expand_ending_in_a_collapsed_block_selects_it(app, inp):
    note = start(app, 'x')
    inp.key('enter')
    note.press('More to insert')
    choose(app, 'Expand')
    inp.type('T')
    inp.key('down')                         # into the expand
    inp.type('```')
    inp.type('one')
    assert_saved(app, "paragraph('x') expand(expand_title('T') code_block('one'))", last_line=False)
    note.press('Collapse block')
    inp.type('A')
    inp.key('enter')
    inp.key('ctrl+end')                     # the line after the expand
    inp.type('y')
    assert_saved(app, "paragraph('x') expand(expand_title('T') code_block['A' collapsed]('one')) paragraph('y')")
    inp.key('home')
    inp.key('backspace')                    # A selected
    inp.key('backspace')                    # A goes, the title stays
    assert_saved(app, "paragraph('x') expand(expand_title('T') paragraph()) paragraph('y')")


def line_then_two_collapsed(app, inp):
    """A line, then two collapsed blocks, one after the other, ending the
    note; the caret on the line's end."""
    note = start(app, 'example text')
    inp.key('enter')
    inp.type('```')
    inp.type('one')
    inp.key('down')                         # out, onto the last line
    inp.type('```')
    inp.type('two')
    assert_saved(app, "paragraph('example text') code_block('one') code_block('two')", last_line=False)
    collapse_in_turn(app, inp, note, ('A', 'B'), [
        "paragraph('example text') code_block['A' collapsed]('one') code_block('two')",
        "paragraph('example text') code_block['A' collapsed]('one') code_block['B' collapsed]('two')"],
        last_line=False)
    # The caret is back in the text only a moment after the last title.
    settle(0.5)
    inp.key('ctrl+home')
    inp.key('end')
    return note


def test_I28_right_on_a_collapsed_block_selected_goes_over_it_to_a_line_made_before_the_next(app, inp):
    line_then_two_collapsed(app, inp)
    inp.key('right')                        # a line made between A and B
    inp.key('backspace')                    # the line goes, A selected
    inp.key('right')                        # over A: a line between A and B again
    inp.type('Z')
    assert_saved(app, "paragraph('example text') code_block['A' collapsed]('one') paragraph('Z') "
                      "code_block['B' collapsed]('two')", last_line=False)


def test_I28_left_on_a_collapsed_block_selected_goes_over_it(app, inp):
    line_then_two_collapsed(app, inp)
    inp.key('right')
    inp.key('backspace')                    # A selected
    inp.key('left')                         # over A, to the end of the line
    inp.type('Z')
    assert_saved(app, "paragraph('example textZ') code_block['A' collapsed]('one') "
                      "code_block['B' collapsed]('two')", last_line=False)


def test_I28_a_click_past_the_end_of_a_line_after_a_collapsed_block_selected_puts_the_caret_there(app, inp):
    note = line_then_two_collapsed(app, inp)
    inp.key('right')
    inp.key('backspace')                    # A selected
    inp.click(*past_the_end(note, 'example text'))
    inp.type('Z')
    assert_saved(app, "paragraph('example textZ') code_block['A' collapsed]('one') "
                      "code_block['B' collapsed]('two')", last_line=False)


def test_I28_a_click_on_a_line_after_a_collapsed_block_selected_puts_the_caret_there(app, inp):
    note = line_then_two_collapsed(app, inp)
    inp.key('right')
    inp.key('backspace')                    # A selected
    inp.click(*char_point(note, 'example text', 0))
    inp.type('Z')
    assert_saved(app, "paragraph('Zexample text') code_block['A' collapsed]('one') "
                      "code_block['B' collapsed]('two')", last_line=False)


def test_I28_down_on_a_collapsed_block_selected_goes_over_it_as_right_does(app, inp):
    line_then_two_collapsed(app, inp)
    inp.key('right')
    inp.key('backspace')                    # A selected
    inp.key('down')
    inp.type('Z')
    assert_saved(app, "paragraph('example text') code_block['A' collapsed]('one') paragraph('Z') "
                      "code_block['B' collapsed]('two')", last_line=False)


def test_I28_up_on_a_collapsed_block_selected_goes_over_it_as_left_does(app, inp):
    line_then_two_collapsed(app, inp)
    inp.key('right')
    inp.key('backspace')                    # A selected
    inp.key('up')
    inp.type('Z')
    assert_saved(app, "paragraph('example textZ') code_block['A' collapsed]('one') "
                      "code_block['B' collapsed]('two')", last_line=False)


def test_I28_right_on_the_second_of_two_collapsed_blocks_selected_goes_to_the_line_after(app, inp):
    line_then_two_collapsed(app, inp)
    inp.key('right')
    inp.key('right')                        # past A: a line between, then over it
    inp.key('end')
    inp.key('ctrl+end')                     # the note's end, after B
    inp.key('backspace')                    # B selected, or the empty line gone
    inp.key('backspace')
    inp.key('right')
    inp.type('Z')
    assert_saved(app, "paragraph('example text') code_block['A' collapsed]('one') paragraph('Z')", last_line=False)


# ---------------------------------------------------------------- dividers

def collapsed_pair_by_divider(app, inp, line_first):
    """Two collapsed blocks and a divider with a heading below them, as
    typed; with line_first, a line x above them."""
    note = start(app, 'x' if line_first else '')
    if line_first:
        inp.key('enter')
    inp.type('```')
    inp.type('one')
    inp.key('down')
    inp.type('```')
    inp.type('two')
    inp.key('down')
    inp.type('---')
    inp.type('# Misc')
    head = "paragraph('x') " if line_first else ''
    assert_saved(app, head + "code_block('one') code_block('two') horizontal_rule() heading('Misc')",
                 last_line=False)
    collapse_in_turn(app, inp, note, ('A', 'B'), [
        head + "code_block['A' collapsed]('one') code_block('two') horizontal_rule() heading('Misc')",
        head + "code_block['A' collapsed]('one') code_block['B' collapsed]('two') "
               "horizontal_rule() heading('Misc')"], last_line=False)
    inp.key('ctrl+end')
    inp.key('up')
    inp.key('home')
    return head


def test_I20_up_from_a_divider_selected_goes_over_the_collapsed_blocks_above_it_to_the_line_there(app, inp):
    collapsed_pair_by_divider(app, inp, True)
    inp.key('up')                           # the divider, selected
    inp.key('up')                           # over both blocks, to x
    inp.type('Z')
    assert_saved(app, "paragraph('xZ') code_block['A' collapsed]('one') code_block['B' collapsed]('two') "
                      "horizontal_rule() heading('Misc')", last_line=False)


def test_I20_up_from_a_divider_selected_makes_a_line_above_collapsed_blocks_first_in_a_note(app, inp):
    collapsed_pair_by_divider(app, inp, False)
    inp.key('up')
    inp.key('up')
    inp.type('Z')
    assert_saved(app, "paragraph('Z') code_block['A' collapsed]('one') code_block['B' collapsed]('two') "
                      "horizontal_rule() heading('Misc')", last_line=False)


def test_I20_down_from_a_divider_selected_goes_over_the_collapsed_blocks_below_it_to_the_line_there(app, inp):
    note = start(app, 'x')
    inp.key('enter')
    inp.type('---')
    inp.type('```')
    inp.type('one')
    inp.key('down')
    inp.type('```')
    inp.type('two')
    inp.key('down')
    inp.type('y')
    assert_saved(app, "paragraph('x') horizontal_rule() code_block('one') code_block('two') paragraph('y')")
    collapse_in_turn(app, inp, note, ('A', 'B'), [
        "paragraph('x') horizontal_rule() code_block['A' collapsed]('one') code_block('two') paragraph('y')",
        "paragraph('x') horizontal_rule() code_block['A' collapsed]('one') "
        "code_block['B' collapsed]('two') paragraph('y')"])
    inp.key('ctrl+home')
    inp.key('end')
    inp.key('down')                         # the divider, selected
    inp.key('down')                         # over both blocks, to y
    inp.type('Z')
    assert_saved(app, "paragraph('x') horizontal_rule() code_block['A' collapsed]('one') "
                      "code_block['B' collapsed]('two') paragraph('Zy')")


# ---------------------------------------------------------------- out of a title

def test_I30_up_and_down_go_out_of_a_collapsed_blocks_title_to_the_lines_around_it(app, inp):
    note = collapsed(app, inp)
    inp.click(*center(title_field(note)))
    inp.key('up')
    inp.type('U')
    inp.click(*center(title_field(note)))
    inp.key('down')
    inp.type('D')
    assert_saved(app, f"paragraph('xU') code_block['build' collapsed]({CODE!r}) paragraph('Dy')")


def test_I30_left_at_the_start_and_right_at_the_end_of_a_title_go_out_of_it(app, inp):
    note = collapsed(app, inp)
    inp.click(*center(title_field(note)))
    inp.key('home')
    inp.key('right')                        # still in it
    inp.key('left')
    inp.key('left')                         # out, above
    inp.type('L')
    inp.click(*center(title_field(note)))
    inp.key('end')
    inp.key('left')                         # still in it
    inp.key('right')
    inp.key('right')                        # out, below
    inp.type('R')
    assert_saved(app, f"paragraph('xL') code_block['build' collapsed]({CODE!r}) paragraph('Ry')")


def test_I30_an_open_blocks_title_goes_up_to_the_line_above_and_down_into_its_code(app, inp):
    note = titled_open(app, inp)
    inp.click(*center(title_field(note)))
    inp.key('up')
    inp.type('U')
    inp.click(*center(title_field(note)))
    inp.key('down')
    inp.type('D')
    assert_saved(app, f"paragraph('xU') code_block['build']({'D' + CODE!r}) paragraph('y')")


def test_I30_a_title_changed_is_kept_as_the_caret_goes_out(app, inp):
    note = collapsed(app, inp)
    inp.click(*center(title_field(note)))
    inp.key('end')
    inp.type('2')
    inp.key('down')
    inp.type('D')
    assert_saved(app, f"paragraph('x') code_block['build2' collapsed]({CODE!r}) paragraph('Dy')")


def expand_ending_collapsed(app, before):
    """An expand T whose last blocks, A and B, are collapsed, with before
    ahead of them in it, and a divider and a heading after the expand: as a
    note of build commands is kept. The caret at the heading's start."""
    def text(s):
        return [{'type': 'text', 'text': s}]

    def code(title, body, collapsed=True):
        return {'type': 'code_block', 'attrs': {'title': title, 'collapsed': collapsed}, 'content': text(body)}
    inner = [{'type': 'expand_title', 'content': text('T')}] + before + [code('A', 'one'), code('B', 'two')]
    app.write_notes([{'id': 'test', 'title': 'test', 'x': 100, 'y': 80, 'w': 420, 'h': 360, 'doc': {
        'type': 'doc', 'content': [{'type': 'expand', 'attrs': {'open': True}, 'content': inner},
                                   {'type': 'horizontal_rule'}, {'type': 'heading', 'content': text('Misc')},
                                   {'type': 'paragraph'}]}}])
    app.start()
    from tests.e2e.web import WebNote
    note = WebNote(app, app.note('test').frame)
    note.click_text(200, 10)
    inp = app.inp
    inp.key('ctrl+end')
    inp.key('up')
    inp.key('home')
    return note


def test_I20_up_from_a_divider_selected_goes_over_the_collapsed_blocks_ending_an_expand_above_it(app, inp):
    expand_ending_collapsed(app, [{'type': 'code_block', 'attrs': {'title': 'V'},
                                   'content': [{'type': 'text', 'text': 'view'}]}])
    inp.key('up')                           # the divider, selected
    inp.key('up')                           # over A and B, into the open block's code
    inp.type('Z')
    assert_saved(app, "expand(expand_title('T') code_block['V']('viewZ') code_block['A' collapsed]('one') "
                      "code_block['B' collapsed]('two')) horizontal_rule() heading('Misc') paragraph()")


def test_I20_up_from_a_divider_selected_goes_over_an_expands_collapsed_blocks_to_its_title(app, inp):
    expand_ending_collapsed(app, [])
    inp.key('up')
    inp.key('up')
    inp.type('Z')
    assert_saved(app, "expand(expand_title('TZ') code_block['A' collapsed]('one') "
                      "code_block['B' collapsed]('two')) horizontal_rule() heading('Misc') paragraph()")


def test_I28_a_selection_ending_between_collapsed_blocks_in_an_expand_is_drawn_on_its_text(app, inp):
    note = expand_ending_collapsed(app, [])
    last = extents(titles(note)[-1])
    x, _y, w, _h = note.box
    below = (x + 10, last[1] + last[3] + 15, w - 20, 70)     # the divider and Misc
    assert selection_pixels(below) < 20
    # From right of Misc, on its line below the divider, up onto B, the first
    # reached of two: the end stays between A and B, in the expand.
    inp.drag((x + 200, last[1] + last[3] + 52), center(titles(note)[-1]))
    # WebKit, the selection's end between blocks, drew no color on Misc.
    wait_until(lambda: selection_pixels(below) > 150, what='Misc drawn selected')
    inp.type('Z')
    # What is typed takes the place of B and all after it, in the expand.
    assert_saved(app, "expand(expand_title('T') code_block['A' collapsed]('one') paragraph('Z')) paragraph()")
