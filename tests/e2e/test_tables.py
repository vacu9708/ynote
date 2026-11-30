"""L. Tables: copying cells, a cell's right-click menu, and cells selected,
in two tables, 1 to 9 above and the second below. See BEHAVIORS.md."""
from tests.e2e.driver import Atspi, center, find_all, role, screenshot, settle, showing
from tests.e2e.web import assert_saved, choose, menu_items, start, text_holding

ANCHOR = '￼'


def rows(texts):
    return [[{'text': t.strip()} for t in texts[i:i + 3]] for i in (0, 3, 6)]


def two(app, below='         '):
    return start(app, 'x\n' + ANCHOR + '\n' + ANCHOR, at=(200, 10), tables=[
        {'offset': 2, 'rows': rows('123456789')}, {'offset': 4, 'rows': rows(below)}])


def one(app):
    return start(app, 'x\n' + ANCHOR, at=(200, 10), tables=[{'offset': 2, 'rows': rows('123456789')}])


def cells(note):
    """Every cell's center, the first table's then the second's, row by row."""
    return [center(c) for c in find_all(note.frame, lambda a: role(a) in ('table cell', 'column header'),
                                        limit=200) if showing(c)]


def table(*rows_):
    """The saved form of a table of rows of texts, '' an empty cell."""
    def cell(kind, text):
        return f"{kind}(paragraph('{text}'))" if text.strip() else f'{kind}(paragraph())'
    return 'table(' + ' '.join(
        'table_row(' + ' '.join(cell('table_header' if r == 0 else 'table_cell', t) for t in row) + ')'
        for r, row in enumerate(rows_)) + ')'


DIGITS = table('123', '456', '789')


def select(inp, start_, end):
    inp.drag(start_, end)
    settle(0.3)


def test_L29_cells_copied_paste_into_the_cells_from_the_cursors_on(app, inp):
    note = two(app)
    c = cells(note)
    select(inp, c[1], c[8])            # 2 3, 5 6, 8 9
    inp.key('ctrl+c')
    settle(0.3)
    inp.click(*c[10])                  # the second table, its first row, second cell
    inp.key('ctrl+v')
    assert_saved(app, f"paragraph('x') {DIGITS} " + table(' 23', ' 56', ' 89'), last_line=False)


def test_L30_cells_pasted_on_cells_selected_fill_them_alone(app, inp):
    note = two(app)
    c = cells(note)
    select(inp, c[1], c[8])
    inp.key('ctrl+c')
    settle(0.3)
    select(inp, c[10], c[14])          # two by two
    inp.key('ctrl+v')
    assert_saved(app, f"paragraph('x') {DIGITS} " + table(' 23', ' 56', '   '), last_line=False)


def test_L31_one_cell_copied_pastes_into_the_cell_not_below_the_table(app, inp):
    note = two(app)
    c = cells(note)
    # Out of the cell and back: the cell itself selected, not its text.
    inp.move(*c[4])
    inp.press()
    for point in (c[5], c[4]):
        inp.move(*point)
        settle(0.2)
    inp.release()
    settle(0.3)
    inp.key('ctrl+c')
    settle(0.3)
    inp.click(*c[13])                  # the second table, the middle
    inp.key('ctrl+v')
    assert_saved(app, f"paragraph('x') {DIGITS} " + table('   ', ' 5 ', '   '), last_line=False)


def test_L32_the_right_click_menu_acts_on_the_cell_clicked(app, inp):
    note = one(app)
    c = cells(note)
    select(inp, c[1], c[8])            # cells that 4 is between, but not one of
    inp.click(*c[3], button=3)
    choose(app, 'Add column right')
    assert_saved(app, "paragraph('x') table(table_row(table_header(paragraph('1')) table_header(paragraph()) "
                      "table_header(paragraph('2')) table_header(paragraph('3'))) "
                      "table_row(table_cell(paragraph('4')) table_cell(paragraph()) "
                      "table_cell(paragraph('5')) table_cell(paragraph('6'))) "
                      "table_row(table_cell(paragraph('7')) table_cell(paragraph()) "
                      "table_cell(paragraph('8')) table_cell(paragraph('9'))))", last_line=False)


def test_L33_cells_selected_delete_their_rows(app, inp):
    note = one(app)
    c = cells(note)
    select(inp, c[4], c[8])            # 5 6, 8 9
    inp.click(*c[4], button=3)
    labels = [i.get_name() for i in menu_items(app)]
    assert 'Delete rows' in labels and 'Delete columns' in labels, labels
    choose(app, 'Delete rows')
    assert_saved(app, "paragraph('x') " + table('123'), last_line=False)


def test_L33_cells_selected_delete_their_columns(app, inp):
    note = one(app)
    c = cells(note)
    select(inp, c[4], c[8])
    inp.click(*c[8], button=3)
    choose(app, 'Delete columns')
    assert_saved(app, "paragraph('x') " + table('1', '4', '7'), last_line=False)


def test_L34_a_cells_menu_adds_a_row_below_and_a_column_right(app, inp):
    note = one(app)
    inp.click(*cells(note)[4], button=3)
    labels = [i.get_name() for i in menu_items(app)]
    table_items = labels[:labels.index('Delete table') + 1]
    assert table_items == ['Add row below', 'Add column right', 'Delete row', 'Delete column',
                           'Delete table'], labels


def test_L35_with_cells_selected_the_text_under_the_pointer_shows_no_selection(app, inp):
    note = one(app)
    c = cells(note)
    select(inp, c[0], c[8])
    acc, i = text_holding(note, '9')
    r = Atspi.Text.get_range_extents(acc, i, i + 1, Atspi.CoordType.SCREEN)
    shot = screenshot('/tmp/e2e-cells.png', (r.x, r.y, r.width + 12, r.height))
    n, stride, data = shot.get_n_channels(), shot.get_rowstride(), shot.get_pixels()

    def px(x, y):
        k = y * stride + x * n
        return tuple(data[k:k + 3])
    # Above the 9, in its line, and right of it, in the cell: alike, as the
    # cell's shade alone is there.
    assert px(1, 1) == px(r.width + 8, 1), (px(1, 1), px(r.width + 8, 1))
