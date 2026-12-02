"""I17-I25. A code block collapsed to its title: see BEHAVIORS.md.

Each note is typed: a line, a code block, and a line after it.
"""
from tests.e2e.driver import Atspi, center, clipboard_text, find_all, name, role, set_clipboard, settle, showing, \
    wait_until
from tests.e2e.web import assert_saved, start, text_holding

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
    inp.type(' jetson')
    inp.key('enter')
    assert_saved(app, f"paragraph('x') code_block['build jetson' collapsed]({CODE!r}) paragraph('y')")
    # The caret back where it was in the text, typing goes there.
    inp.type('Z')
    assert_saved(app, f"paragraph('x') code_block['build jetson' collapsed]({CODE!r}) paragraph('yZ')")


def test_I17_collapsed_with_the_caret_in_it_the_caret_goes_after_it(app, inp):
    note = typed(app, inp)
    inp.key('ctrl+home')
    inp.key('down')                         # into the code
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
