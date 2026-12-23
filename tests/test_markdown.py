"""Markdown of a note's blocks and blocks from Markdown: what the clipboard,
Export, and the ynote commands give and take."""
import re

import pytest

from ynote.markdown import from_markdown, image_markdown, is_all_code, to_markdown, to_plain
from ynote import notelinks
from ynote.notelinks import note_href


def t(text, *marks, href=None):
    node = {'type': 'text', 'text': text}
    found = [{'type': m} for m in marks] + (
        [{'type': 'link', 'attrs': {'href': href}}] if href else [])
    if found:
        node['marks'] = found
    return node


def p(*content):
    return {'type': 'paragraph', 'content': list(content)} if content else {'type': 'paragraph'}


def h(*content):
    return {'type': 'heading', 'content': list(content)} if content else {'type': 'heading'}


def li(*content, checked=None):
    return {'type': 'list_item', 'attrs': {'checked': checked}, 'content': list(content)}


def ul(*items):
    return {'type': 'bullet_list', 'content': list(items)}


def ol(*items):
    return {'type': 'ordered_list', 'content': list(items)}


def code(text, **attrs):
    node = {'type': 'code_block'}
    if attrs:
        node['attrs'] = attrs
    if text:
        node['content'] = [t(text)]
    return node


def quote(*content):
    return {'type': 'blockquote', 'content': list(content)}


def cell(*content):
    return {'type': 'table_cell', 'attrs': {'colspan': 1, 'rowspan': 1, 'colwidth': None},
            'content': list(content)}


def table(*rows):
    return {'type': 'table', 'content': [
        {'type': 'table_row', 'content': [dict(c, type='table_header' if r == 0 else 'table_cell')
                                          for c in row]} for r, row in enumerate(rows)]}


def expand(title, *content, is_open=True):
    heading = {'type': 'expand_title', 'content': title} if title else {'type': 'expand_title'}
    return {'type': 'expand', 'attrs': {'open': is_open}, 'content': [heading, *content]}


def image(file, name=''):
    return {'type': 'image', 'attrs': {'file': file, 'name': name}}


HR = {'type': 'horizontal_rule'}
BR = {'type': 'hard_break'}


def image_in(name, target):
    """Images under /img/ can be put in, as from the images folder."""
    return {'file': target[5:], 'name': name} if target.startswith('/img/') else None


def image_out(attrs):
    return image_markdown(attrs, '/img')


# --- What Markdown a note gives ----------------------------------------------

def test_formats_become_markdown():
    blocks = [h(t('Title')), p(t('see '), t('ls -l', 'code'), t(' and '), t('bold', 'strong'))]

    assert to_markdown(blocks) == '# Title\nsee `ls -l` and **bold**'


def test_a_line_is_a_paragraph_and_an_empty_line_an_empty_one():
    blocks = [p(t('a')), p(), p(t('b'))]

    assert to_markdown(blocks) == 'a\n\nb'
    assert from_markdown('a\n\nb') == blocks


def test_list_items_nest_under_their_text():
    blocks = [ul(li(p(t('one')), ul(li(p(t('todo')), ul(li(p(t('done')), checked=True)), checked=False)))),
              ol(li(p(t('a')), ul(li(p(t('sub'))))), li(p(t('b'))))]

    assert to_markdown(blocks) == '- one\n  - [ ] todo\n    - [x] done\n1. a\n   - sub\n2. b'


def test_an_item_holds_paragraphs_code_and_quotes_under_its_text():
    blocks = [ul(li(p(t('a')), p(), p(t('b')), code('ls\n\ncd'), quote(p(t('q')))), li(p(t('c'))))]

    md = to_markdown(blocks)

    # Its empty lines keep the item's indent, as the item goes on past them.
    assert md == '- a\n  \n  b\n  ```\n  ls\n  \n  cd\n  ```\n  > q\n- c'
    assert from_markdown(md) == blocks


def test_a_quote_holds_any_blocks():
    blocks = [quote(p(t('a')), p(), ul(li(p(t('b')))), code('x')), p(t('then'))]

    assert to_markdown(blocks) == '> a\n>\n> - b\n> ```\n> x\n> ```\nthen'
    assert from_markdown(to_markdown(blocks)) == blocks


def test_lists_and_quotes_right_after_their_kind_stay_apart():
    blocks = [ul(li(p(t('a')))), ul(li(p(t('b')))), ol(li(p(t('c')))), ol(li(p(t('d')))),
              quote(p(t('e'))), quote(p(t('f')))]

    md = to_markdown(blocks)

    # The other marker, as - and *, starts a list; a blank line a quote.
    assert md == '- a\n* b\n1. c\n1) d\n> e\n\n> f'
    assert from_markdown(md) == blocks


def test_a_list_items_text_that_would_make_a_divider_with_its_marker_stays_text():
    for item in [p(t('--')), p(t('--'), BR, t('x')), p(t('- -'))]:
        blocks = [ul(li(item))]
        assert from_markdown(to_markdown(blocks)) == blocks, to_markdown(blocks)


def test_code_blocks_are_fenced_past_any_backticks_they_hold():
    blocks = [code('```\nx\n```', language='md'), code('a `` b')]

    assert to_markdown(blocks) == '````md\n```\nx\n```\n````\n```\na `` b\n```'


def test_a_code_blocks_title_collapsed_and_terminal_go_in_its_fence_when_asked():
    blocks = [code('make', language='bash', title='Build "all"', collapsed=True),
              code('./run', language='sh', title='Run', collapsed=False),
              code('ls', title='', collapsed=True),
              code('print()', language='python', terminal=False)]
    md = ('```bash title="Build \\"all\\"" collapsed\nmake\n```\n'
          '```sh title="Run"\n./run\n```\n'
          '``` title="" collapsed\nls\n```\n'
          '```python no-terminal\nprint()\n```')

    assert to_markdown(blocks, heads=True) == md
    assert from_markdown(md) == blocks
    # Copied, they are left out, as other apps could show them as code.
    assert to_markdown(blocks) == '```bash\nmake\n```\n```sh\n./run\n```\n```\nls\n```\n```python\nprint()\n```'


def test_a_divider_and_a_table_get_a_blank_line_that_is_no_line_of_the_note():
    blocks = [p(t('text')), HR, table([cell(p(t('a')))]), p(t('after'))]

    md = to_markdown(blocks)

    assert md == 'text\n\n---\n\n| a |\n| --- |\n\nafter'
    assert from_markdown(md) == blocks
    # A blank line of the note's own stays one.
    blocks = [p(t('text')), p(), HR]
    assert from_markdown(to_markdown(blocks)) == blocks


def test_a_table_keeps_its_formats_and_a_cells_lines_joined_by_br():
    blocks = [table([cell(p(t('Name'))), cell(p(t('Notes')))],
                    [cell(p(t('a|b'), t('!', 'strong'))), cell(p(t('first')), ul(li(p(t('x')))), p(t('y', 'code')))])]

    md = to_markdown(blocks)

    assert md == '| Name | Notes |\n| --- | --- |\n| a\\|b**!** | first<br>- x<br>`y` |'
    assert from_markdown(md) == blocks


def test_a_header_rows_bold_is_left_out_as_it_is_bold_anyway():
    blocks = [table([cell(p(t('Name', 'strong'))), cell(p(t('a '), t('b', 'strong')))], [cell(p(t('x')))] * 2)]

    assert to_markdown(blocks).startswith('| Name | a b |\n')


def test_a_section_becomes_details_and_back():
    blocks = [expand([t('Test info')], p(t('run it'))), p(t('after')),
              expand([t('Closed')], table([cell(p(t('a')))]), is_open=False)]

    md = to_markdown(blocks)

    # Blank lines inside, as GitHub needs to read Markdown in HTML.
    assert md == ('<details open>\n<summary>Test info</summary>\n\nrun it\n\n</details>\n\nafter\n'
                  '<details>\n<summary>Closed</summary>\n\n| a |\n| --- |\n\n</details>')
    assert from_markdown(md) == blocks


def test_links_are_markdown_links_and_an_address_linked_to_itself_bare():
    blocks = [p(t('see '), t('the docs', href='https://e.com/a'), t(' or '),
                t('https://x.io', href='https://x.io'), t(' and https://y.io'))]

    md = to_markdown(blocks)

    # An address that is no link is kept from becoming one.
    assert md == 'see [the docs](https://e.com/a) or https://x.io and https\\://y.io'
    assert from_markdown(md) == blocks


def test_a_links_address_goes_in_angle_brackets_when_it_would_end_it():
    blocks = [p(t('f', href='file:///a b/c)'), t(' '), t('w', href='https://w.org/A_(b)'))]

    md = to_markdown(blocks)

    assert md == '[f](<file:///a b/c)>) [w](https://w.org/A_(b))'
    assert from_markdown(md) == blocks


def test_bold_keeps_its_spaces_outside_the_stars():
    assert to_markdown([p(t('a'), t(' bold ', 'strong'), t('b'))]) == 'a **bold** b'


def test_inline_code_takes_more_backticks_than_it_holds():
    blocks = [p(t('a`b', 'code'), t(' '), t('`x', 'code'), t(' '), t(' ', 'code'))]

    md = to_markdown(blocks)

    assert md == '``a`b`` `` `x `` ` `'
    assert from_markdown(md) == blocks


@pytest.mark.parametrize('text', [
    '- not a list', '* x', '+ x', '1. not numbered', '12) x', '# not a heading', '#', '> no quote',
    '---', '***', '___', '- - -', '===', '~~~ x', '```bash', '<details>', '</details>',
    '**not bold**', '2 ** 3', 'a*', '*a', '`tick`', '[a](b)', '![i](j)', 'C:\\path\\*',
    'a | b', '<https://x.io>', '    indented', '\tindented',
])
def test_text_that_looks_like_markdown_stays_text(text):
    blocks = [p(t(text))]

    assert from_markdown(to_markdown(blocks)) == blocks


def test_text_right_under_a_list_that_starts_with_a_space_stays_out_of_it():
    blocks = [ul(li(p(t('a')))), p(), p(t('  b'))]

    md = to_markdown(blocks)

    assert md == '- a\n\n&#32; b'
    assert from_markdown(md) == blocks


def test_a_loose_numbered_list_stays_one_list_with_a_line_break_in_each_item():
    # Blank lines between items, and a line under each, as an AI's answer
    # has them: one list, not one list of one for each.
    blocks = from_markdown('1. **One**  \n   about one\n\n2. **Two**  \n   about two\n\n3. Three')

    assert blocks == [ol(li(p(t('One', 'strong'), BR, t('about one'))),
                         li(p(t('Two', 'strong'), BR, t('about two'))),
                         li(p(t('Three'))))]


def test_blank_lines_between_bullets_keep_the_list_whole_and_those_after_it_stay():
    assert _filled(from_markdown('- a\n\n- b\n\ntext')) == _filled([ul(li(p(t('a'))), li(p(t('b')))), p(), p(t('text'))])


def test_lists_apart_by_an_empty_line_stay_two_lists():
    blocks = [ul(li(p(t('a')))), p(), ul(li(p(t('b')))), p(), ol(li(p(t('c')))), p(), ol(li(p(t('d'))))]

    md = to_markdown(blocks)

    assert _filled(from_markdown(md)) == _filled(blocks), md


def test_a_line_break_is_a_line_under_its_text_in_markdown():
    blocks = [ol(li(p(t('a'), BR, t('b')))), ul(li(p(t('c'), BR, t('d')))), ul(li(p(t('e'), BR, t('f')), checked=False)),
              quote(p(t('i'), BR, t('j'))), p(t('k'), BR, t('l'))]

    md = to_markdown(blocks)

    assert md == '1. a  \n   b\n- c  \n  d\n* [ ] e  \n  f\n> i  \n> j\nk  \nl'
    assert _filled(from_markdown(md)) == _filled(blocks)


def test_a_line_break_after_an_empty_line_is_a_backslash_which_two_spaces_would_not_be():
    blocks = [p(t('a'), BR, BR, t('b')), p(BR, t('c'))]

    md = to_markdown(blocks)

    assert md == 'a  \n\\\nb\n\\\nc'
    assert _filled(from_markdown(md)) == _filled(blocks)
    assert from_markdown('a\\\nb') == [p(t('a'), BR, t('b'))]


def test_two_spaces_that_are_text_at_the_end_of_a_line_are_not_a_break():
    blocks = [p(t('a  ')), p(t('b'))]

    assert _filled(from_markdown(to_markdown(blocks))) == _filled(blocks)
    assert from_markdown('a  \n# b') == [p(t('a  ')), h(t('b'))]


def test_a_line_break_in_a_heading_or_a_cell_is_a_space_or_a_br():
    assert to_markdown([h(t('ab'), BR, t('cd'))]) == '# ab cd'
    # The two spaces tell a break in a paragraph from two paragraphs.
    assert to_markdown([table([cell(p(t('a'), BR, t('b')))])]).split('\n')[0] == '| a  <br>b |'
    assert to_markdown([table([cell(p(t('a')), p(t('b')))])]).split('\n')[0] == '| a<br>b |'


def test_a_line_break_in_a_cell_keeps_through_markdown():
    li = {'type': 'bullet_list', 'content': [{'type': 'list_item', 'attrs': {'checked': True},
                                              'content': [p(t('a '), BR, t('b'))]}]}
    for blocks in ([table([cell(p(t('a'), BR, t('b')))])], [table([cell(li)])]):
        assert _filled(from_markdown(to_markdown(blocks))) == _filled(blocks)


def test_an_indented_line_after_text_is_text():
    assert from_markdown('text\n\n    more') == [p(t('text')), p(), p(t('    more'))]


def test_a_br_that_is_the_codes_own_in_a_table_cell_is_no_line_break():
    # Typed as code in the cell, a <br> would be read as a break, and the code
    # split in two, its backticks left as text.
    for text in ('a<br>b', 'a<br/>b', 'a<BR />b', 'a\\<br>b', 'a\\\\<br>b', '<br><br>'):
        blocks = [table([cell(p(t(text, 'code')))])]

        md = to_markdown(blocks, heads=True)

        assert _filled(from_markdown(md)) == _filled(blocks), (text, md)
    one = [table([cell(p(t('a<br>b', 'code')))])]
    assert to_markdown(one, heads=True).split('\n')[0] == '| `a\\<br>b` |'
    # A copy, for other apps, leaves it as it is.
    assert to_markdown(one).split('\n')[0] == '| `a<br>b` |'
    # What is not code stays as it was: two lines in a cell.
    assert _filled(from_markdown('| a<br>b |\n| --- |')) == _filled([table([cell(p(t('a')), p(t('b')))])])


def test_images_are_left_out_unless_asked_for():
    blocks = [p(t('see', 'strong'), t(' '), image('a.png', 'shot [1].png'), t(' here'))]

    assert to_markdown(blocks) == '**see**  here'
    assert to_markdown(blocks, image_markdown) == r'**see** ![shot \[1\].png](images/a.png) here'


def test_code_alone_is_copied_as_it_is():
    assert is_all_code([code('echo a')])
    assert is_all_code([p(t('ls', 'code'))])
    assert not is_all_code([p(t('run '), t('ls', 'code'))])
    assert not is_all_code([code('')])


# --- What Markdown from other apps gives --------------------------------------

def test_markdown_lists_come_back_nested_by_two_spaces_or_four():
    for step in ('  ', '    '):
        md = f'- one\n{step}- [ ] todo\n{step * 2}* [x] done\n- two'
        assert from_markdown(md) == [
            ul(li(p(t('one')), ul(li(p(t('todo')), ul(li(p(t('done')), checked=True)), checked=False))),
               li(p(t('two'))))]


def test_numbered_items_take_their_number_from_the_list():
    assert from_markdown('1. one\n   - sub\n2. two\n10. ten') == [
        ol(li(p(t('one')), ul(li(p(t('sub'))))), li(p(t('two'))), li(p(t('ten'))))]
    # A list under a number, two spaces in, as some write it.
    assert from_markdown('1. a\n  - b') == [ol(li(p(t('a')), ul(li(p(t('b'))))))]


def test_a_fenced_block_comes_back_as_code_without_its_fences():
    assert from_markdown('run:\n```bash\n# a comment\n\nls\n```\nend') == [
        p(t('run:')), code('# a comment\n\nls', language='bash'), p(t('end'))]


def test_names_with_underscores_and_lone_stars_stay_text():
    for text in ('call __init__ now', '2 * 3 * 4', 'f(*args, **kwargs)', '~~x~~'):
        assert from_markdown(text) == [p(t(text))]


def test_links_escapes_and_bold_code_come_back():
    md = 'see [docs](https://x.io "Title") and <https://y.io>, \\*not\\*, **`ls`** [`cd`](https://c.io)'

    assert from_markdown(md) == [p(
        t('see '), t('docs', href='https://x.io'), t(' and '), t('https://y.io', href='https://y.io'),
        t(', *not*, '), t('ls', 'strong', 'code'), t(' '), t('cd', 'code', href='https://c.io'))]


def test_a_markdown_table_needs_its_delimiter_row_and_ends_at_a_line_without_a_pipe():
    assert from_markdown('a | b\nc | d') == [p(t('a | b')), p(t('c | d'))]
    assert from_markdown('a | b\n:-- | --:\n`x\\|y` | **z**\n| only |\n\ntext') == [
        table([cell(p(t('a'))), cell(p(t('b')))],
              [cell(p(t('x|y', 'code'))), cell(p(t('z', 'strong')))],
              [cell(p(t('only'))), cell(p())]),
        p(t('text'))]


def test_an_item_whose_first_block_is_no_line_gets_one():
    assert from_markdown('- ```\n  ls\n  ```') == [ul(li(p(), code('ls')))]


def test_an_image_is_put_in_where_image_gives_its_file_else_linked():
    blocks = from_markdown('see ![shot](/img/a.png) and ![logo](https://z.io/l.png)', image_in)

    assert blocks == [p(t('see '), image('a.png', 'shot'), t(' and '),
                        t('logo', href='https://z.io/l.png'))]


# --- Round trips ----------------------------------------------------------------

# How ProseMirror fills in what a block leaves out.
_DEFAULTS = {'code_block': {'language': None, 'terminal': True, 'title': '', 'collapsed': False},
             'list_item': {'checked': None}, 'expand': {'open': True}}


def _filled(nodes, header=False):
    """Nodes as ProseMirror reads them: its defaults filled in, a run of
    text with the same marks one node, and bold on spaces alone and in a
    header row left out, as Markdown leaves it out."""
    out = []
    for node in nodes:
        node = dict(node)
        kind = node.get('type')
        bold_shown = not header and kind != 'table_header'
        if kind in _DEFAULTS:
            node['attrs'] = dict(_DEFAULTS[kind], **(node.get('attrs') or {}))
        if kind == 'text':
            parts = re.findall(r'\s+|\S+', node['text'])
            for part in parts:
                marks = [m for m in node.get('marks') or []
                         if m['type'] != 'strong' or (part.strip() and bold_shown)]
                piece = {'type': 'text', 'text': part, **({'marks': marks} if marks else {})}
                if out and out[-1].get('type') == 'text' and out[-1].get('marks') == piece.get('marks'):
                    out[-1] = dict(out[-1], text=out[-1]['text'] + part)
                else:
                    out.append(piece)
            continue
        if node.get('content'):
            node['content'] = _filled(node['content'], not bold_shown)
        if kind == 'image' and not bold_shown:
            node['marks'] = [m for m in node.get('marks') or [] if m['type'] != 'strong']
            if not node['marks']:
                del node['marks']
        out.append(node)
    return out


ROUND_TRIPS = {
    'stars at the edges': [p(t('*')), p(t('**')), p(t('a'), t('*', 'strong'), t('b'))],
    'a delimiter row in text': [p(t('a | b')), p(t('--- | ---'))],
    'heading hashes': [h(t('C #')), h(t('#')), h()],
    'bold link and bare bold address': [p(t('a ', href='https://a.b'), t('b', 'strong', href='https://a.b')),
                                        p(t('https://e.com', 'strong', href='https://e.com'))],
    'address beside text': [p(t('x'), t('https://e.com', href='https://e.com'), t('y'))],
    'address with a dot': [p(t('https://e.com/a.', href='https://e.com/a.'))],
    'link after a bang': [p(t('wow!'), t('docs', href='https://e.com'))],
    'links side by side': [p(t('a', href='https://a.io'), t('b', href='https://b.io'))],
    'link with a space at its end': [p(t('docs ', href='https://e.com/a'), t('x'))],
    'brackets in a link': [p(t('x[1] (v2).pdf', href='file:///a/x%5B1%5D%20%28v2%29.pdf'))],
    'bold on spaces': [p(t('a'), t(' ', 'strong'), t('b')), p(t('bold ', 'strong'), t('x'))],
    'an empty item and to-do': [ul(li(p())), ul(li(p(), checked=False))],
    'an item ending empty': [ul(li(p(t('a')), p()), li(p(t('b'))))],
    'an item starting with a list': [ul(li(ul(li(p(t('b'))))))],
    'an item with spaces first': [ul(li(p(t('  x'))))],
    'to-do text': [ul(li(p(t('[x] not checked'))))],
    'eleven items': [ol(*[li(p(t(str(i))), ul(li(p(t('sub'))))) for i in range(11)])],
    'quotes in quotes': [quote(p(t('a')), quote(p(t('b'))), p(t('c')))],
    'quotes apart by a line': [quote(p(t('a'))), p(), quote(p(t('b')))],
    'a heading and dividers in a quote': [quote(HR, h(t('H')), HR)],
    'deep': [ul(li(p(t('a')), quote(ul(li(p(t('b')), code('x\n\ny')))), p(t('c'))))],
    'code in a cell': [table([cell(p(t('h')))], [cell(code('ls'))])],
    'pipes and br in a cell': [table([cell(p(t('h')))], [cell(p(t('a\\|<br>'), t('b|c', 'code')))])],
    'empty cells': [table([cell(p()), cell(p(t('b')))], [cell(p()), cell(p())])],
    'tables apart': [table([cell(p(t('a')))]), table([cell(p(t('b')))]), p(), p(t('x'))],
    'dividers': [HR, HR, p(t('x')), HR],
    'sections in sections': [expand([t('A')], expand([t('B')], p(t('x'))), p(t('y')))],
    'a section titled with formats': [expand([t('T', 'strong'), t(' </summary> '), t('d', href='https://d.io')],
                                             p(t('x')))],
    'a section with empty lines': [expand(None, p(), p(t('x')), p()), p()],
    'a section holding details in code': [expand([t('T')], code('</details>\n<details>'))],
    'a section in an item': [ul(li(p(t('a')), expand([t('T')], p(t('x')), code('ls')), p(t('b'))))],
    'code with tildes, tabs, and a last empty line': [code('~~~'), code('\tx\n  y'), code('a\n')],
    'code titled with a backtick': [code('ls', language='sh', title='a`b')],
    'an empty code block': [code('')],
    'an image in a link': [p({**image('a.png', 'x'), 'marks': [{'type': 'link', 'attrs': {'href': 'https://e.com'}}]})],
    'text with a less-than': [p(t('a<3, <=4, a <b>'))],
    'Korean and emoji': [p(t('한글 **아님** 🚀 *ok*'))],
    'lines of spaces': [p(t('   ')), ul(li(p(t('a')), p(t(' ')))), quote(p(t('\t')))],
    'spaces at the ends of a cell': [table([cell(p(t(' a ')))], [cell(p(t(' ')))], [cell(p(), p(t('b ')))])],
    'spaces at the ends of headings': [h(t(' C # ')), expand([t('  T\t')], p(t('x')))],
    'control characters': [p(t('a\x00b\x01'), t('c\x00', 'code'), t('\x02', 'strong'))],
    'code beside code': [p(t('a', 'code'), t('b', 'code')), h(t('->', 'code'), t('+', 'code'))],
    'lists starting items': [ul(li(ul(li(ul(li(p()))))), li(ol(li(ol(li(p()))))))],
    'a divider-like item': [ul(li(p(t('    ---'))), li(p(t(' * *'))))],
    'addresses that would end a link': [p(t('a', href='https://e.io)(')), p(t('b', href='x`y'))],
    'a backslash before a link': [p(t('\\!'), t('d', href='https://d.io'))],
    'bold in pieces': [p(t('a'), t('  ', 'strong'), t('    1.~', 'strong'))],
    'no-terminal alone': [code('ls', terminal=False)],
    'code in a cell with a backslash and br': [table([cell(code('a \\\n<br>\n\\|'))])],
    'an item ending empty in a section': [ul(li(p(t('a')), expand([t('T')], ul(li(ul(li(p(t('x')))), p(t('y')), p())))))],
    'a cell ending in an item': [table([cell(ul(li(p(t('y')), p()))), cell(p(t('  ')), p())])],
    'character references as text': [p(t('&#32;a&#9;')), h(t('&#32;')), table([cell(p(t('&#9;')))]),
                                     ul(li(p(t('a')))), p(t('&#32;b\\&#32;')), p(t('x\\ '))],
}


@pytest.mark.parametrize('name', ROUND_TRIPS)
def test_a_notes_markdown_reads_back_as_the_note(name):
    blocks = ROUND_TRIPS[name] + [p()]

    md = to_markdown(blocks, image_out, heads=True)

    assert _filled(from_markdown(md, image_in)) == _filled(blocks), md


# --- Links to notes, [[Note Name]] --------------------------------------------

NOTES = [('a1', 'Note A'), ('k1', '한글 노트'), ('h1', 'Hi!'), ('p1', 'a (b)'), ('u1', 'x_y'),
         ('d1', 'Twice'), ('d2', 'Twice'), ('c1', 'Case'), ('c2', 'CASE'), ('m1', 'a]b'), ('s1', 'a*b'),
         ('e1', '')]


@pytest.fixture
def notes():
    notelinks.set_notes(lambda: NOTES)
    yield
    notelinks.set_notes(None)


def link(text, note_id, *marks):
    return t(text, *marks, href=note_href(note_id))


def test_a_link_to_a_note_is_written_as_its_title_in_double_brackets(notes):
    for note_id, title in NOTES[:5]:
        blocks = [p(t('see '), link(title, note_id), t(' now'))]
        md = to_markdown(blocks)
        assert md == f'see [[{title}]] now'
        assert from_markdown(md) == blocks


def test_double_brackets_written_elsewhere_link_to_the_note_titled_so(notes):
    assert from_markdown('**[[note a]]** and [[Hi!]][[x_y]]') == [
        p(link('note a', 'a1', 'strong'), t(' and '), link('Hi!', 'h1'), link('x_y', 'u1'))]


def test_a_title_in_the_same_case_goes_before_one_that_is_not(notes):
    assert from_markdown('[[CASE]]') == [p(link('CASE', 'c2'))]
    assert from_markdown('[[Case]]') == [p(link('Case', 'c1'))]


def test_a_title_several_notes_share_is_not_guessed(notes):
    for md in ['[[Twice]]', '[[case]]']:
        with pytest.raises(notelinks.AmbiguousTitle):
            from_markdown(md)
    assert from_markdown('[[Twice]]', first_note=True) == [p(link('Twice', 'd1'))]
    # Written with its address, the link reads back as itself.
    blocks = [p(link('Twice', 'd2'))]
    assert to_markdown(blocks) == '[Twice](ynote://note/d2)'
    assert from_markdown(to_markdown(blocks)) == blocks


def test_double_brackets_no_note_is_titled_as_stay_text(notes):
    assert from_markdown('[[Nothing]]') == [p(t('[[Nothing]]'))]
    assert to_markdown(from_markdown('[[Nothing]]')) == '\\[\\[Nothing\\]\\]'


def test_a_link_whose_text_is_not_the_title_or_to_a_note_deleted_keeps_its_address(notes):
    for blocks in ([p(link('the plan', 'a1'))], [p(link('Gone', 'gone1'))], [p(link('Untitled', 'e1'))]):
        md = to_markdown(blocks)
        assert '[[' not in md and 'ynote://note/' in md, md
        assert from_markdown(md) == blocks


def test_a_title_markdown_could_misread_is_written_with_its_address(notes):
    for note_id, title in [('m1', 'a]b'), ('s1', 'a*b')]:
        blocks = [p(link(title, note_id))]
        assert '[[' not in to_markdown(blocks), title
        assert from_markdown(to_markdown(blocks)) == blocks, title
    # A ( after it would make [[Note A]](x) a link to x.
    blocks = [p(link('Note A', 'a1'), t('(x)'))]
    assert from_markdown(to_markdown(blocks)) == blocks


def test_double_brackets_that_are_text_stay_text(notes):
    for md in ['`[[Note A]]`', '\\[\\[Note A\\]\\]', '[[ Note A ]]', '[[]]', '[[a [b]]']:
        assert 'ynote://' not in str(from_markdown(md)), md
        assert from_markdown(to_markdown(from_markdown(md))) == from_markdown(md), md


def test_without_the_notes_a_link_to_a_note_is_written_with_its_address():
    blocks = [p(link('Note A', 'a1'))]
    assert to_markdown(blocks) == '[Note A](ynote://note/a1)'
    assert from_markdown('[[Note A]]') == [p(t('[[Note A]]'))]


# --- Notes made at random -------------------------------------------------------

_PIECES = ['a', 'b ', ' ', '    ', '\t', '*', '**', '`', '\\', '[', ']', '(', ')', '!', '<', '>', '#', '-', '+',
           '1.', '2)', '|', '_', '~', '=', '&#32;', '&#x20;', ':', 'https://e.io', '<br>', '"', '<details>',
           '</summary>', '---', '```', '~~~', '&', '한']
_HREFS = ['https://e.io', 'https://e.io/a b', 'file:///a/b c/', 'https://w.org/A_(b)', 'x)y', 'a<b>', 'q\\w', 'x`y']


def _random_blocks(rand, depth=0, in_cell=False):
    def text():
        return ''.join(rand.choice(_PIECES) for _ in range(rand.randint(1, 5)))

    def inline():
        out = []
        for _ in range(rand.randint(0, 4)):
            if rand.random() < 0.08:
                out.append(image('b c.png', rand.choice(['', 'x]y'])))
                continue
            marks = [m for m in ('strong', 'code') if rand.random() < 0.25]
            words = text()
            # Now and then a link to a note, [[Title]] when its text is the title.
            href = (note_href(rand.choice(['a1', 'k1', 'gone'])) if rand.random() < 0.1
                    else rand.choice(_HREFS) if rand.random() < 0.2 else None)
            if href and href.startswith(notelinks.PREFIX) and rand.random() < 0.5:
                words = notelinks.title_of(notelinks.note_id(href)) or words
            out.append(t(words, *marks, href=href))
        return out

    def lines():
        """A paragraph's content, with a line break in it now and then,
        never at its end: Markdown cannot hold that."""
        nodes = inline()
        if in_cell or len(nodes) < 2 or rand.random() > 0.3:
            return nodes
        at = rand.randint(0, len(nodes) - 1)
        return nodes[:at] + [BR] * rand.randint(1, 2) + nodes[at:]

    def block():
        kinds = ['p', 'p', 'blank', 'h', 'code', 'hr'] + (
            ['ul', 'ol', 'quote', 'expand'] + ([] if in_cell else ['table']) if depth < 3 else [])
        kind = rand.choice(kinds)
        inner = lambda: _random_blocks(rand, depth + 1, in_cell)  # noqa: E731
        if kind == 'p':
            return p(*lines())
        if kind == 'blank':
            return p()
        if kind == 'h':
            return h(*inline())
        if kind == 'hr':
            return HR
        if kind == 'code':
            attrs = {'language': 'bash'} if rand.random() < 0.4 else {}
            if rand.random() < 0.3:
                attrs.update(title=rand.choice(['', 'T', 'a"b', 'x`y']), collapsed=rand.random() < 0.5)
            if rand.random() < 0.2:
                attrs['terminal'] = False
            return code('\n'.join(text() for _ in range(rand.randint(0, 3))), **attrs)
        if kind in ('ul', 'ol'):
            items = []
            for _ in range(rand.randint(1, 3)):
                first = rand.choice([p(*lines()), p(), ul(li(p(*inline())))])
                items.append(li(first, *inner()[:2], checked=rand.choice([None, True, False])))
            return (ul if kind == 'ul' else ol)(*items)
        if kind == 'quote':
            return quote(*inner())
        if kind == 'expand':
            return expand(inline() or None, *inner(), is_open=rand.random() < 0.5)
        columns = rand.randint(1, 3)
        return table(*[[cell(*_random_blocks(rand, depth + 1, True)[:2]) for _ in range(columns)]
                       for _ in range(rand.randint(1, 3))])
    return [block() for _ in range(rand.randint(1, 3))]


@pytest.mark.parametrize('blocks, text', [
    ([h(t('Title')), p(t('a '), t('b', 'strong'), t(' '), t('ls *', 'code'))], 'Title\na b ls *'),
    ([p(t('the docs', href='https://example.com')), code('make -j8\nls')], 'the docs\nmake -j8\nls'),
    ([ul(li(p(t('one')), ol(li(p(t('x'))), li(p(t('y'))))), li(p(t('a'), BR, t('b'))))],
     '- one\n  1. x\n  2. y\n- a\n  b'),
    ([ul(li(p(t('open')), checked=False), li(p(t('done')), checked=True))], '[ ] open\n[x] done'),
    # One item alone is its text.
    ([ul(li(p(t('one', 'strong'))))], 'one'),
    ([table([cell(p(t('k'))), cell(p(t('v')))], [cell(p(t('a|b'))), cell(p(t('c')), p(t('d')))])], 'k\tv\na|b\tc d'),
    ([quote(p(t('q'))), HR, expand([t('More')], p(t('inside'))), p(image('a.png', 'a'))], 'q\n\nMore\ninside\n'),
])
def test_plain_text_leaves_out_the_markdown_and_keeps_what_a_list_says(blocks, text):
    assert to_plain(blocks) == text


@pytest.mark.parametrize('seed', range(20))
def test_notes_made_at_random_read_back_as_themselves(seed, notes):
    import random
    rand = random.Random(seed)
    for _ in range(50):
        blocks = _random_blocks(rand) + [p()]

        md = to_markdown(blocks, image_out, heads=True)

        assert _filled(from_markdown(md, image_in)) == _filled(blocks), md


@pytest.mark.parametrize('seed', range(10))
def test_any_markdown_reads_as_a_note_that_reads_back_as_itself(seed):
    import random
    rand = random.Random(seed)
    pieces = _PIECES + ['\n', '\n', '\n\n', '- ', '* ', '1. ', '> ', '# ', '```bash title="x"', '[ ] ', '| --- |',
                        '<details open>', '<summary>', '</details>', '![', '](', '\r\n', '  ']
    for _ in range(100):
        md = ''.join(rand.choice(pieces) for _ in range(rand.randint(1, 40)))

        blocks = from_markdown(md, image_in)

        again = from_markdown(to_markdown(blocks, image_out, heads=True), image_in)
        assert _filled(again) == _filled(blocks), md
