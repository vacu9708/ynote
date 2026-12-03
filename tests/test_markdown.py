"""Markdown on the clipboard: a note's text and formats to Markdown and back."""
from ynote.config import CODE_ANCHOR, CODE_PAD_CHAR, LINE_BREAK, NUMBER_MARKER
from ynote.markdown import fit_between, from_markdown, is_all_code, to_markdown

PAD = CODE_PAD_CHAR


def state(text, **ranges):
    return {'text': text, 'bold': ranges.get('bold', []),
            'heading': ranges.get('heading', []),
            'code': ranges.get('code', []),
            'backtick': ranges.get('backtick', []), 'images': []}


def spans(st, key):
    return [st['text'][s:e] for s, e in st[key]]


def test_formats_become_markdown():
    text = f'Title\nsee {PAD}ls -l{PAD} and bold'
    st = state(text, heading=[[0, 5]], backtick=[[10, 17]], bold=[[22, 26]])

    assert to_markdown(st) == '# Title\nsee `ls -l` and **bold**'


def test_list_items_become_markdown_items_by_level():
    st = state('• one\n\t☐ todo\n\t\t☑ done')

    assert to_markdown(st) == '- one\n  - [ ] todo\n    - [x] done'


def test_code_block_lines_are_fenced_and_keep_empty_lines():
    st = state(f'run:\necho a\n{CODE_ANCHOR}\nls\nend',
               code=[[5, 11], [12, 13], [14, 16]])

    assert to_markdown(st) == 'run:\n```\necho a\n\nls\n```\nend'


def test_a_divider_under_text_gets_a_blank_line_so_it_is_not_a_heading():
    assert to_markdown(state('text\n---')) == 'text\n\n---'


def test_bold_keeps_its_spaces_outside_the_stars():
    assert to_markdown(state('a bold b', bold=[[1, 7]])) == 'a **bold** b'


def test_inline_code_with_a_backtick_gets_a_longer_fence():
    text = f'{PAD}a`b{PAD}'
    assert to_markdown(state(text, backtick=[[0, len(text)]])) == '``a`b``'


def test_code_alone_is_copied_as_it_is():
    assert is_all_code(state(f'echo a\n{CODE_ANCHOR}', code=[[0, 6], [7, 8]]))
    assert is_all_code(state(f'{PAD}ls{PAD}', backtick=[[0, 4]]))
    assert not is_all_code(state(f'run {PAD}ls{PAD}', backtick=[[4, 8]]))


def test_markdown_comes_back_with_its_formats():
    st = from_markdown('# Title\nsee `ls -l` and **bold**')

    assert st['text'] == f'Title\nsee {PAD}ls -l{PAD} and bold'
    assert spans(st, 'heading') == ['Title']
    assert spans(st, 'backtick') == [f'{PAD}ls -l{PAD}']
    assert spans(st, 'bold') == ['bold']


def test_bold_code_goes_out_and_comes_back():
    text = f'a {PAD}ls{PAD} and {PAD}x{PAD} b'
    st = state(text, backtick=[[2, 6], [11, 14]], bold=[[2, 16]])
    md = to_markdown(st)
    assert md == 'a **`ls` and `x` b**'
    back = from_markdown(md)
    assert spans(back, 'backtick') == [f'{PAD}ls{PAD}', f'{PAD}x{PAD}']
    assert ''.join(spans(back, 'bold')) == f'{PAD}ls{PAD} and {PAD}x{PAD} b'
    assert to_markdown(back) == md


def test_stars_around_code_alone_make_it_bold():
    st = from_markdown('see **`ls`** here')
    assert st['text'] == f'see {PAD}ls{PAD} here'
    assert spans(st, 'bold') == spans(st, 'backtick') == [f'{PAD}ls{PAD}']


def test_bold_in_a_heading_goes_out_and_comes_back():
    st = state('Big Title', heading=[[0, 9]], bold=[[4, 9]])

    md = to_markdown(st)
    back = from_markdown(md)

    assert md == '# Big **Title**'
    assert spans(back, 'heading') == ['Big Title']
    assert spans(back, 'bold') == ['Title']


def test_markdown_lists_come_back_as_items_at_their_levels():
    # Nested by two spaces as GitHub writes them, or by four.
    for step in ('  ', '    '):
        md = f'- one\n{step}- [ ] todo\n{step * 2}* [x] done\n- two'
        assert from_markdown(md)['text'] == \
            '• one\n\t☐ todo\n\t\t☑ done\n• two'


def test_a_fenced_block_comes_back_as_code_lines_without_its_fences():
    st = from_markdown('run:\n```bash\n# a comment\n\nls\n```\nend')

    assert st['text'] == f'run:\n# a comment\n{CODE_ANCHOR}\nls\nend'
    assert spans(st, 'code') == ['# a comment', CODE_ANCHOR, 'ls']
    assert spans(st, 'heading') == []


def test_a_divider_links_and_escapes():
    st = from_markdown('***\n[docs](https://x.io) and <https://y.io>\n\\*not\\*')

    # A link keeps its text, linked to its address.
    assert st['text'] == '---\ndocs and https://y.io\n*not*'
    assert st['links'] == [[4, 8, 'https://x.io']]


def test_the_blank_line_before_a_divider_is_not_a_line_of_the_note():
    assert from_markdown('text\n\n---\n# Misc')['text'] == 'text\n---\nMisc'
    # After a code block too, as the fence's own line is none; code and a
    # table's rows are left as they are.
    assert from_markdown('```\nls\n```\n\n---')['text'] == 'ls\n---'
    assert from_markdown('```\nls\n\n---\n```')['text'].count('\n') == 2
    assert from_markdown('a | b\n--- | ---\n1 | 2\n\n---')['text'].endswith('\n\n---')


def test_names_with_underscores_and_lone_stars_stay_text():
    for text in ('call __init__ now', '2 * 3 * 4', 'f(*args, **kwargs)'):
        st = from_markdown(text)
        assert st['text'] == text and st['bold'] == []


def test_a_round_trip_keeps_the_note():
    text = f'Title\n• a {PAD}x{PAD}\n\t☐ b\n---\necho\nend'
    st = state(text, heading=[[0, 5]], backtick=[[10, 13]],
               bold=[[8, 9]], code=[[23, 27]])

    back = from_markdown(to_markdown(st))

    # The blank line that keeps --- from making a heading is not a line.
    assert back['text'] == text
    assert spans(back, 'bold') == ['a']
    assert spans(back, 'code') == ['echo']


def test_a_list_or_code_pasted_after_text_starts_a_line_of_its_own():
    st = from_markdown('- item')

    assert fit_between(st, 'text ', '')['text'] == '\n• item'
    assert fit_between(st, '  ', 'rest')['text'] == '• item'

    code = from_markdown('```\nls\n```')
    fitted = fit_between(code, 'x', 'y')
    assert fitted['text'] == '\nls\n'
    assert spans(fitted, 'code') == ['ls']


TABLE_MARKER = '⁣'


def test_a_table_becomes_a_markdown_table_with_its_header():
    st = state(f'{TABLE_MARKER}Name\tAge\n{TABLE_MARKER}a|b\t3',
               bold=[[1, 5]])

    assert to_markdown(st) == ('| **Name** | Age |\n| --- | --- |\n'
                               '| a\\|b | 3 |')


def test_text_right_under_a_table_gets_a_blank_line():
    st = state(f'{TABLE_MARKER}a\tb\nafter')

    assert to_markdown(st) == '| a | b |\n| --- | --- |\n\nafter'


def test_a_markdown_table_becomes_rows_of_tab_separated_cells():
    st = from_markdown('| a | b |\n|:--|--:|\n| `x\\|y` | **z** |\n| only |')

    assert st['text'] == (f'{TABLE_MARKER}a\tb\n'
                          f'{TABLE_MARKER}{PAD}x|y{PAD}\tz\n'
                          f'{TABLE_MARKER}only\t')
    assert spans(st, 'bold') == ['z']
    assert spans(st, 'backtick') == [f'{PAD}x|y{PAD}']


def test_pipes_without_a_delimiter_row_are_not_a_table():
    assert from_markdown('a | b\nc | d')['text'] == 'a | b\nc | d'


def test_a_table_ends_at_a_line_without_a_pipe():
    st = from_markdown('a | b\n--- | ---\n1 | 2\n\ntext')

    assert st['text'] == f'{TABLE_MARKER}a\tb\n{TABLE_MARKER}1\t2\n\ntext'


def test_a_pasted_table_starts_and_ends_a_line_of_its_own():
    st = fit_between(from_markdown('| a |\n| - |'), 'text ', ' more')

    assert st['text'] == f'\n{TABLE_MARKER}a\n'


QUOTE = '\u258d '


def test_a_quote_becomes_a_markdown_quote_and_back():
    st = state(f'{QUOTE}stay calm\nthen')

    assert to_markdown(st) == '> stay calm\nthen'
    assert from_markdown('> stay **calm**\n>\nthen')['text'] == (
        f'{QUOTE}stay calm\n{QUOTE}\nthen')


OPEN, END = '▾ ', '⁤'


def test_a_section_becomes_details_and_back_without_extra_lines():
    text = f'{OPEN}Test info\nrun it\n{END}\nafter'
    md = to_markdown(state(text))

    # A blank line after </details> too, as Markdown after HTML needs.
    assert md == ('<details open>\n<summary>Test info</summary>\n\nrun it\n\n'
                  '</details>\n\nafter')
    assert from_markdown(md)['text'] == text


def test_a_table_of_editors_becomes_a_markdown_table_with_br_line_breaks():
    def cell(text, **ranges):
        return state(text, **ranges)
    st = dict(state('Intro\n￼\nafter'), tables=[{'offset': 6, 'rows': [
        [cell('Name'), cell('Notes')],
        [cell('Kim'), cell('first\nsecond|x', bold=[[0, 5]])]]}])

    assert to_markdown(st) == ('Intro\n\n| Name | Notes |\n| --- | --- |\n'
                               '| Kim | **first**<br>second\\|x |\n\nafter')


def test_br_in_a_pasted_table_cell_is_a_line_break_to_come():
    st = from_markdown('| a |\n| - |\n| one<br>two |')

    assert st['text'] == f'{TABLE_MARKER}a\n{TABLE_MARKER}one two'


def test_links_go_out_as_markdown_links_and_come_back():
    state = {'text': 'see the docs or https://x.io', 'links': [[4, 12, 'https://e.com/a'], [16, 28, 'https://x.io']]}
    assert to_markdown(state) == 'see [the docs](https://e.com/a) or https://x.io'
    back = from_markdown('see [the docs](https://e.com/a) or https://x.io')
    assert back['text'] == 'see the docs or https://x.io' and back['links'] == [[4, 12, 'https://e.com/a']]


def test_numbered_items_are_numbered_in_each_list_and_nest_under_their_text():
    n = NUMBER_MARKER
    st = state(f'{n}one\n\t• sub\n{n}two\n\t{n}first\n\t{n}second\nbreak\n{n}again')

    assert to_markdown(st) == ('1. one\n   - sub\n2. two\n   1. first\n   2. second\n'
                               'break\n1. again')


def test_markdown_numbered_items_come_back_numbered():
    st = from_markdown('1. one\n   - sub\n2) two\n10. ten')

    n = NUMBER_MARKER
    assert st['text'] == f'{n}one\n\t• sub\n{n}two\n{n}ten'


def test_a_loose_numbered_list_stays_one_list_with_a_line_break_in_each_item():
    # Blank lines between items, and a line indented under each, as an AI's
    # answer has them: one list, not one list of one for each, and the line
    # under an item a line break in it.
    st = from_markdown('1. **One**  \n   about one\n\n2. **Two**  \n   about two\n\n3. Three')

    n, b = NUMBER_MARKER, LINE_BREAK
    assert st['text'] == f'{n}One{b}about one\n{n}Two{b}about two\n{n}Three'
    assert st['bold'] == [[2, 5], [18, 21]]


def test_a_line_break_in_an_item_is_a_line_under_its_text_in_markdown():
    from ynote.config import BULLET_MARKER, CHECKBOX_MARKER, QUOTE_MARKER
    b = LINE_BREAK
    text = (f'{NUMBER_MARKER}a{b}b\n{BULLET_MARKER}c{b}d\n{CHECKBOX_MARKER}e{b}f\n'
            f'\t{BULLET_MARKER}g{b}h\n{QUOTE_MARKER}i{b}j\nk{b}l')

    md = to_markdown(state(text))

    assert md == ('1. a  \n   b\n- c  \n  d\n- [ ] e  \n  f\n  - g  \n    h\n> i  \n> j\nk  \nl')
    assert from_markdown(md)['text'].split('\n')[:4] == [
        f'{NUMBER_MARKER}a{b}b', f'{BULLET_MARKER}c{b}d', f'{CHECKBOX_MARKER}e{b}f', f'\t{BULLET_MARKER}g{b}h']


def test_a_line_break_in_a_heading_or_a_cell_is_a_space_or_a_br():
    from ynote.config import TABLE_MARKER
    b = LINE_BREAK
    assert to_markdown(state(f'ab{b}cd', heading=[[0, 5]])) == '# ab cd'
    assert to_markdown(state(f'{TABLE_MARKER}a{b}b\tc\n{TABLE_MARKER}d\te')).split('\n')[0] == '| a<br>b | c |'


def test_blank_lines_between_bullets_keep_the_list_whole_and_those_after_it_stay():
    st = from_markdown('- a\n\n- b\n\ntext')

    assert st['text'] == '• a\n• b\n\ntext'


def test_an_indented_line_after_text_or_a_code_fence_in_an_item_is_not_folded():
    assert from_markdown('text\n\n    more')['text'] == 'text\n\n    more'
    assert from_markdown('- a\n  ```\n  x\n  ```\n- b')['text'].split('\n')[0] == '• a'
    assert from_markdown('- a\n  ```\n  x\n  ```\n- b')['text'].count('\n') == 2


def test_images_are_left_out_unless_asked_for():
    from ynote.config import IMAGE_ANCHOR
    from ynote.markdown import image_markdown
    st = dict(state(f'see {IMAGE_ANCHOR} here', bold=[[0, 3]]),
              images=[{'file': 'a.png', 'original_name': 'shot [1].png', 'offset': 4}])

    assert to_markdown(st) == '**see**  here'
    assert to_markdown(st, image_markdown) == r'**see** ![shot \[1\].png](images/a.png) here'


def test_brackets_in_a_links_text_come_back_as_they_were():
    text = 'x[1] (v2).pdf'
    state = {'text': text, 'links': [[0, len(text), 'file:///a/x%5B1%5D%20%28v2%29.pdf']]}
    md = to_markdown(state)
    assert md == '[x\\[1\\] (v2).pdf](file:///a/x%5B1%5D%20%28v2%29.pdf)'
    back = from_markdown(md)
    assert back['text'] == text and back['links'] == [[0, len(text), 'file:///a/x%5B1%5D%20%28v2%29.pdf']]


def blocks_of(markdown, image=None):
    from ynote.convert import state_blocks
    return state_blocks(from_markdown(markdown, image))


def markdown_of(blocks, heads=False):
    from ynote.convert import state_of
    return to_markdown(state_of(blocks), heads=heads)


def test_a_code_blocks_title_and_collapsed_go_in_its_fence_when_asked_and_come_back():
    md = ('```bash title="Build \\"all\\"" collapsed\nmake\n```\n'
          '```sh title="Run"\n./run\n```\n'
          '``` title="" collapsed\nls\n```')
    blocks = blocks_of(md)

    assert [b['attrs'] for b in blocks] == [
        {'language': 'bash', 'title': 'Build "all"', 'collapsed': True},
        {'language': 'sh', 'title': 'Run', 'collapsed': False},
        {'title': '', 'collapsed': True}]
    assert markdown_of(blocks, heads=True) == md
    # Copied, they are left out, as other apps could show them as code.
    assert markdown_of(blocks) == '```bash\nmake\n```\n```sh\n./run\n```\n```\nls\n```'


def test_a_table_ending_an_expand_has_one_blank_line_after_it():
    md = '<details>\n<summary>T</summary>\n\n| a | b |\n| --- | --- |\n| 1 | 2 |\n\n</details>'
    blocks = blocks_of(md)

    assert markdown_of(blocks) == md
    assert [b['type'] for b in blocks[0]['content']] == ['expand_title', 'table']


def test_an_image_is_put_in_where_image_gives_its_file_else_left_as_text():
    def image(name, target):
        return {'file': 'f.png', 'original_name': name} if target == 'a.png' else None
    blocks = blocks_of('see ![shot](a.png) and ![no](b.png)', image)

    assert blocks[0]['content'][:2] == [
        {'type': 'text', 'text': 'see '},
        {'type': 'image', 'attrs': {'file': 'f.png', 'name': 'shot'}}]
    assert blocks[0]['content'][2]['text'].startswith(' and ')
