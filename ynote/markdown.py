"""Markdown of a note's blocks, and blocks from Markdown: what the clipboard
gives other apps and takes from them, what Export writes, and what the
`ynote` commands read and write (agent.py).

Blocks are a document's content, ProseMirror's JSON in the schema of
web/src/schema.js. The Markdown is GitHub's, written a line to a paragraph,
as a note is read: each line is a paragraph of its own, and an empty line an
empty paragraph. A list item or a quote holds blocks of any kind, indented
under the item's text or behind >; a section that folds away is HTML's
<details>; a table cell's lines are joined by <br>. Text Markdown would read
as a format is escaped, and a blank line that only keeps two blocks apart,
as before a table, is written and read alike, so a note's Markdown reads
back as the same note, but for bold on spaces and in a table's header row,
which is bold anyway. What Markdown cannot hold would come back otherwise:
the page checks for that before an edit (agentEdit() in web/src/note.js).
"""
import os
import re

from .convert import URL_RE, blocks_of, paragraph, trim_url
from . import notelinks

# What a backslash escapes, as CommonMark has it: ASCII punctuation.
_PUNCTUATION = set('!"#$%&\'()*+,-./:;<=>?@[\\]^_`{|}~')
_LISTS = ('bullet_list', 'ordered_list')


def _blank(node):
    """Whether node is an empty paragraph: an empty line in Markdown."""
    return node.get('type') == 'paragraph' and not node.get('content')


# A space or a tab as a character reference, where Markdown would drop it:
# at the ends of a heading's text, or starting a line under a list; and,
# with the other kind of reference, at the ends of a table cell, whose
# lines are read after. A reference that is text has a backslash (_escape()).
_SPACE_REFS = {' ': '&#32;', '\t': '&#9;'}
_SPACE_RE = re.compile(r'&#(32|9);')
_SPACE_END_RE = re.compile(r'(\\*)&#(32|9);$')
_CELL_REFS = {' ': '&#x20;', '\t': '&#x9;'}
_CELL_START_RE = re.compile(r'^(?:&#x(?:20|9);)+')
_CELL_END_RE = re.compile(r'(\\*)(&#x(?:20|9);)$')


def _spaces_kept(text, lead=True, trail=True):
    """text with the space or tab at its start, with lead, and at its end,
    with trail, as a character reference."""
    chars = list(text)
    if lead and chars and chars[0] in _SPACE_REFS:
        chars[0] = _SPACE_REFS[chars[0]]
    if trail and chars and chars[-1] in _SPACE_REFS:
        chars[-1] = _SPACE_REFS[chars[-1]]
    return ''.join(chars)


def _spaces_back(text):
    """text with a character reference _spaces_kept() wrote at either end
    a space or a tab again."""
    end = _SPACE_END_RE.search(text)
    if end and len(end.group(1)) % 2 == 0:
        text = text[:end.end(1)] + (' ' if end.group(2) == '32' else '\t')
    start = _SPACE_RE.match(text)
    if start:
        text = (' ' if start.group(1) == '32' else '\t') + text[start.end():]
    return text


def _cell_ends_kept(text):
    """A cell's Markdown with the spaces and tabs at its ends as references."""
    body = text.strip(' \t')
    if not body:
        return ''.join(_CELL_REFS[ch] for ch in text)
    lead = text[:len(text) - len(text.lstrip(' \t'))]
    trail = text[len(text.rstrip(' \t')):]
    return (''.join(_CELL_REFS[ch] for ch in lead) + body
            + ''.join(_CELL_REFS[ch] for ch in trail))


def _cell_ends_back(text):
    """A cell's Markdown with the references _cell_ends_kept() wrote spaces
    and tabs again."""
    def back(refs):
        return refs.replace('&#x20;', ' ').replace('&#x9;', '\t')
    # From the end, up to a reference that is text, after a backslash.
    tail = ''
    while True:
        end = _CELL_END_RE.search(text)
        if not end or len(end.group(1)) % 2:
            break
        tail = back(end.group(2)) + tail
        text = text[:end.start(2)]
    text += tail
    start = _CELL_START_RE.match(text)
    if start:
        text = back(start.group(0)) + text[start.end():]
    return text


def _apart(before, block):
    """Whether a blank line that is no paragraph goes between before and
    block: after a table, which would take the next line as a row, and a
    section, as GitHub needs; before a divider, which under text makes it a
    heading, and a table; and between two quotes, which would be one."""
    a, b = before.get('type'), block.get('type')
    return (a in ('table', 'expand') or b in ('horizontal_rule', 'table')
            or a == b == 'blockquote')


def _without_bold(nodes):
    """nodes, and all they hold, without bold."""
    out = []
    for node in nodes:
        node = dict(node)
        if node.get('marks'):
            node['marks'] = [m for m in node['marks'] if m.get('type') != 'strong']
        if node.get('content'):
            node['content'] = _without_bold(node['content'])
        out.append(node)
    return out


def _marks(node):
    """A node's marks as (bold, code, the address it links to)."""
    bold = code = False
    href = None
    for mark in node.get('marks') or []:
        kind = mark.get('type')
        if kind == 'strong':
            bold = True
        elif kind == 'code':
            code = True
        elif kind == 'link':
            href = (mark.get('attrs') or {}).get('href') or None
    return bold, code, href


def is_all_code(blocks):
    """Whether everything the blocks show is code, a code block's or inline,
    so a copy of them goes out as it is: a command goes into a terminal
    without fences."""
    seen = False

    def code_only(nodes):
        nonlocal seen
        for node in nodes:
            kind = node.get('type')
            if kind == 'code_block':
                seen = seen or bool(node.get('content'))
            elif kind in ('paragraph', 'heading'):
                for child in node.get('content') or []:
                    if child.get('type') != 'text' or not _marks(child)[1]:
                        return False
                    seen = True
            else:
                return False
        return True
    return code_only(blocks_of(blocks)) and seen


def image_markdown(attrs, folder='images'):
    """An image as Markdown, ![its name](folder/its file)."""
    alt = _escape(attrs.get('name') or '', urls=False).replace('\n', ' ')
    return f'![{alt}]({_destination(os.path.join(folder, os.path.basename(attrs.get("file") or "")))})'


# ------------------------------------------------------------------ to Markdown

def _escape(text, urls=True):
    """Text as Markdown that reads back as that text, not as a format: a
    backslash before what would start one. With urls, an address is kept
    from being read as a link: a note's address that is not one."""
    out = []
    last = len(text) - 1
    for i, ch in enumerate(text):
        if ch in '\\`[]':
            out.append('\\' + ch)
        elif ch == '*' and (i in (0, last) or text[i - 1] == '*' or text[i + 1] == '*'):
            # Bold is two stars, and a star at either end could make two
            # with the stars of the bold beside it.
            out.append('\\*')
        elif ch == '&' and i < last and text[i + 1] == '#':
            # What could be a character reference, as &#32; for a space.
            out.append('\\&')
        elif ch == '<' and i < last and (text[i + 1].isalpha() or text[i + 1] in '/!?'):
            # What could be HTML, as <details>, or an address in <>.
            out.append('\\<')
        else:
            out.append(ch)
    escaped = ''.join(out)
    if urls:
        escaped = re.sub(r'(?i)\b(https?):(?=//)', r'\1\\:', escaped)
    return escaped


# A <br> in a table cell, and the backslashes before it: odd, they make it
# the cell's text, as in code, not a break (_cell_lines()).
_BR_ESCAPE_RE = re.compile(r'(\\*)(<br\s*/?>)', re.I)
_BR_ESCAPED_RE = re.compile(r'(\\+)(<br\s*/?>)', re.I)


def _code_span(body):
    """body as inline code, between more backticks than any run of them in
    it, and a space inside each end where Markdown would take one off."""
    longest = max((len(run) for run in re.findall('`+', body)), default=0)
    fence = '`' * (longest + 1)
    if (body[0] == '`' or body[-1] == '`'
            or (body[0] == ' ' and body[-1] == ' ' and body.strip())):
        body = f' {body} '
    return f'{fence}{body}{fence}'


def _destination(href):
    """A link's or an image's address as Markdown writes it: in <> when it
    holds what would end it, as a space or a ) without its (."""
    depth = 0
    for ch in href:
        depth += {'(': 1, ')': -1}.get(ch, 0)
        if depth < 0:
            break
    if not href or depth != 0 or re.search(r'[\s<>\\`]', href):
        # A backtick, too, which would start code.
        return '<' + re.sub(r'([<>\\`])', r'\\\1', href) + '>'
    return href


def _is_bare(href, text, before, after):
    """Whether a link whose text is its address can be written as the
    address alone: Markdown read back makes such an address a link, as
    typing does, of the whole of it."""
    if text != href or not re.fullmatch(r'\S+', text) or _escape(text, urls=False) != text:
        return False
    found = URL_RE.match(text)
    if not found or trim_url(found.group(0)) != text:
        return False
    return (before is None or before.isspace()) and (after is None or after.isspace())


# What a title may hold to be written [[Title]]: nothing Markdown could read
# as a format or end the link, and no space at either end.
_NOTE_NAME_BAD = re.compile(r'[\\`\[\]*&<>|\n]')


def _is_note_link(href, text):
    """Whether a link is one to the note its text is the title of, which
    [[Title]] writes and reads back as the same link (notelinks.py)."""
    note = notelinks.note_id(href)
    if note is None or text == '' or text != text.strip() or _NOTE_NAME_BAD.search(text):
        return False
    if notelinks.title_of(note) != text:
        return False
    try:
        return notelinks.href_for(text) == href
    except notelinks.AmbiguousTitle:
        return False


class _Writer:
    def __init__(self, image=None, heads=False):
        self.image = image
        self.heads = heads
        self.in_cell = False

    # --- inline ---------------------------------------------------------

    def _pieces(self, nodes, urls):
        """Nodes with no link among them, bold or not alike, as Markdown."""
        out = []
        text = ''

        def flush():
            nonlocal text
            if text:
                out.append(_escape(text, urls))
            text = ''
        for node in nodes:
            if node.get('type') == 'image':
                flush()
                if self.image:
                    out.append(self.image(node.get('attrs') or {}))
            elif _marks(node)[1]:
                flush()
                # Code right after code is one span: two would read as one
                # holding backticks.
                if out and isinstance(out[-1], list):
                    out[-1].append(node.get('text', ''))
                else:
                    out.append([node.get('text', '')])
            else:
                text += node.get('text', '')
        flush()
        def span(body):
            if self.in_cell and self.heads:
                body = _BR_ESCAPE_RE.sub(lambda m: '\\' * (2 * len(m.group(1)) + 1) + m.group(2), body)
            return _code_span(body)
        return ''.join(span(''.join(part)) if isinstance(part, list) else part for part in out)

    def _span(self, nodes, urls=True):
        """Nodes with no link among them as Markdown: each run of bold
        between **, the spaces at its ends outside them."""
        out = []
        i = 0
        while i < len(nodes):
            bold = _marks(nodes[i])[0]
            j = i
            while j < len(nodes) and _marks(nodes[j])[0] == bold:
                j += 1
            run = nodes[i:j]
            i = j
            if not bold:
                out.append(self._pieces(run, urls))
                continue
            # Markdown cannot start or end bold with a space: they go
            # outside it, plain.
            first, last = run[0], run[-1]
            lead = trail = ''
            if first.get('type') == 'text' and not _marks(first)[1]:
                body = first.get('text', '')
                lead = body[:len(body) - len(body.lstrip())]
            if last.get('type') == 'text' and not _marks(last)[1]:
                body = last.get('text', '')
                trail = body[len(body.rstrip()):]
            inner = [dict(n) for n in run]
            if lead:
                inner[0]['text'] = inner[0]['text'][len(lead):]
            if trail and inner[-1].get('text', '') != '':
                inner[-1]['text'] = inner[-1]['text'][:len(inner[-1]['text']) - len(trail)]
            inner = [n for n in inner if n.get('type') != 'text' or n.get('text')]
            if not inner:
                out.append(self._pieces(run, urls))
                continue
            out.append(_escape(lead, urls) + '**' + self._pieces(inner, urls) + '**' + _escape(trail, urls))
        return ''.join(out)

    def lines(self, nodes):
        """A paragraph's content as lines of Markdown. A line break in it
        ends a line with two spaces, or with a backslash when the line is
        empty, which two spaces would make a blank line."""
        parts = [[]]
        for node in nodes or []:
            if node.get('type') == 'hard_break':
                parts.append([])
            else:
                parts[-1].append(node)
        out = []
        for number, part in enumerate(parts):
            line = self.inline(part)
            if number < len(parts) - 1:
                # A space of the text before the break's two is kept as a
                # reference.
                out.append(self._plain_line(_spaces_kept(line, lead=False)) + '  ' if line else '\\')
            else:
                # Two spaces at the end of what is not the last line would
                # be read as a break.
                out.append(self._plain_line(_spaces_kept(line, lead=False) if line.endswith('  ') else line))
        return out

    def inline(self, nodes, joint=' '):
        """A paragraph's, a heading's, or a title's content as Markdown; a
        line break in it, as joint."""
        nodes = [dict(n, type='text', text=joint) if n.get('type') == 'hard_break' else n
                 for n in nodes or []]
        nodes = [n for n in nodes if n.get('type') != 'text' or n.get('text')]
        # Text beside text with the same marks is one piece of it.
        merged = []
        for node in nodes:
            if (merged and node.get('type') == merged[-1].get('type') == 'text'
                    and _marks(node) == _marks(merged[-1])):
                merged[-1] = dict(merged[-1], text=merged[-1]['text'] + node['text'])
            else:
                merged.append(node)
        nodes = merged
        out = []
        i = 0
        while i < len(nodes):
            href = _marks(nodes[i])[2]
            j = i
            while j < len(nodes) and _marks(nodes[j])[2] == href:
                j += 1
            run = nodes[i:j]
            if href is None:
                out.append(self._span(run))
                i = j
                continue
            text = ''.join(n.get('text', '') for n in run) if all(
                n.get('type') == 'text' and not _marks(n)[1] for n in run) else None
            before = nodes[i - 1] if i else None
            after = nodes[j] if j < len(nodes) else None
            before = (before.get('text') or ' ')[-1] if before else None
            after = (after.get('text') or ' ')[0] if after else None
            bolds = {_marks(n)[0] for n in run}
            if text is not None and len(bolds) == 1 and _is_bare(href, text, before, after):
                out.append(f'**{text}**' if bolds == {True} else text)
            elif text is not None and len(bolds) == 1 and after != '(' and _is_note_link(href, text):
                out.append(f'**[[{text}]]**' if bolds == {True} else f'[[{text}]]')
            else:
                label = self._span(run, urls=False)
                # ! before a link would make it an image.
                bang = re.search(r'(\\*)!$', out[-1]) if out else None
                if bang and len(bang.group(1)) % 2 == 0:
                    out[-1] = out[-1][:-1] + '\\!'
                out.append(f'[{label}]({_destination(href)})')
            i = j
        return ''.join(out)

    # --- blocks ---------------------------------------------------------

    @staticmethod
    def _plain_line(line):
        """A paragraph's line, with a backslash before what would start a
        block at its start, as a list item or a heading."""
        stripped = line.lstrip(' \t')
        at = len(line) - len(stripped)
        if not stripped:
            # Markdown reads a line of spaces as an empty one.
            return _spaces_kept(line, trail=False)
        numbered = re.match(r'\d{1,9}([.)])(?=[ \t]|$)', stripped)
        if numbered:
            at += numbered.start(1)
        elif not (re.match(r'(?:[-+*]|#{1,6})(?=[ \t]|$)', stripped)
                  or stripped[0] == '>' or stripped.startswith('~~~')
                  or _BREAK_RE.match(stripped) or re.fullmatch(r'=+[ \t]*', stripped)):
            at = None
        if at is not None:
            line = line[:at] + '\\' + line[at:]
        # A line that could be a table's delimiter row, under another.
        if '|' in line and '-' in line and re.fullmatch(r'[|\-: \t\\]+', line):
            line = line.replace('|', '\\|')
        return line

    def blocks(self, nodes, flip=False):
        """Blocks as lines of Markdown; with flip, a bullet list first takes
        the other marker."""
        out = []
        before = None       # the block before, but empty paragraphs
        last = None         # the block right before
        alternate = False   # whether the list right before took the other marker
        for number, node in enumerate(nodes):
            if _blank(node):
                out.append('')
                last = node
                continue
            if before is not None and _apart(before, node):
                out.append('')
            kind = node.get('type')
            # A list right after one of its kind takes the other marker,
            # as - and *, or it would be read as one with it.
            alternate = kind in _LISTS and (
                (before is not None and before.get('type') == kind and not alternate)
                or (number == 0 and flip and kind == 'bullet_list'))
            lines = self.block(node, alternate)
            if kind == 'paragraph' and before is not None and before.get('type') in _LISTS:
                # Indented under a list it would be read as the list's.
                lines[0] = _spaces_kept(lines[0], trail=False)
            out.extend(lines)
            before = last = node
        return out

    def block(self, node, alternate=False):
        kind = node.get('type')
        content = node.get('content') or []
        if kind == 'paragraph':
            return self.lines(content)
        if kind == 'heading':
            text = self.inline(content, joint=' ')
            # Hashes at its end would be read as a closing sequence.
            closing = re.search(r'(?:^|[ \t])(#+)[ \t]*$', text)
            if closing:
                text = text[:closing.start(1)] + '\\' + text[closing.start(1):]
            text = _spaces_kept(text)
            return ['# ' + text if text else '#']
        if kind == 'code_block':
            return self.code(node)
        if kind == 'horizontal_rule':
            return ['---']
        if kind == 'blockquote':
            return ['> ' + line if line else '>' for line in self.blocks(content)]
        if kind in _LISTS:
            return self.list(node, alternate)
        if kind == 'expand':
            return self.expand(node)
        if kind == 'table':
            return self.table(node)
        return self.blocks(content)

    def code(self, node):
        attrs = node.get('attrs') or {}
        text = ''.join(c.get('text', '') for c in node.get('content') or [])
        info = attrs.get('language') or ''
        if self.heads:
            title, collapsed = attrs.get('title') or '', bool(attrs.get('collapsed'))
            if title or collapsed:
                info += ' title="' + re.sub(r'(["\\])', r'\\\1', title) + '"'
            if collapsed:
                info += ' collapsed'
            if attrs.get('terminal') is False:
                info += ' no-terminal'
        # A backtick fence cannot name what has a backtick.
        char = '~' if '`' in info else '`'
        longest = max((len(run) for run in re.findall(re.escape(char) + '+', text)), default=0)
        fence = char * max(3, longest + 1)
        lines = text.split('\n') if text else []
        if self.in_cell:
            # A cell's lines are joined by <br>: one in code, or a backslash
            # ending a line before it, gets a backslash.
            lines = [re.sub(r'([\\<])', r'\\\1', line) for line in lines]
        return [fence + info] + lines + [fence]

    def list(self, node, alternate):
        ordered = node.get('type') == 'ordered_list'
        out = []
        for number, item in enumerate(node.get('content') or [], 1):
            if ordered:
                marker = f'{number}{")" if alternate else "."} '
            else:
                marker = ('*' if alternate else '-') + ' '
            # What follows the item's first line goes under its text.
            indent = ' ' * len(marker)
            checked = (item.get('attrs') or {}).get('checked')
            if checked is not None:
                marker += '[x] ' if checked else '[ ] '
            # A list starting the item takes the other marker: - - - would
            # be a divider.
            lines = self.blocks(item.get('content') or [paragraph()],
                                flip=not ordered and not alternate)
            # Text that makes a divider with the marker, as -- after - , gets
            # a backslash.
            if lines[0][:1] in '-*_' and _BREAK_RE.match(marker + lines[0]):
                lines[0] = '\\' + lines[0]
            out.append(marker + lines[0] if lines[0] else marker.rstrip())
            # An empty line in the item keeps its indent, or it would end it.
            out.extend(indent + line for line in lines[1:])
        return out

    def expand(self, node):
        title, *body = node.get('content') or [{}]
        is_open = (node.get('attrs') or {}).get('open', True)
        # GitHub reads Markdown in <details> after a blank line, and up to a
        # blank line before </details>: those are no lines of the section.
        return ([('<details open>' if is_open else '<details>'),
                 f'<summary>{_spaces_kept(self.inline(title.get("content")))}</summary>', '']
                + self.blocks(body) + ['', '</details>'])

    def cell(self, node):
        """A table cell as one line of Markdown: its lines joined by <br>,
        as GitHub breaks a line in a cell, and its pipes escaped. For heads, a
        <br> that is code's own, in inline code there, has a backslash before
        it, so it is no line break. A header cell's text is bold anyway: its
        bold is left out."""
        content = node.get('content') or [paragraph()]
        if node.get('type') == 'table_header':
            content = _without_bold(content)
        self.in_cell = True
        try:
            lines = self.blocks(content)
        finally:
            self.in_cell = False
        return _cell_ends_kept('<br>'.join(lines)).replace('|', '\\|')

    def table(self, node):
        rows = [row.get('content') or [] for row in node.get('content') or []]
        columns = max((len(row) for row in rows), default=0)
        out = []
        for number, row in enumerate(rows):
            cells = [self.cell(cell) for cell in row] + [''] * (columns - len(row))
            out.append('| ' + ' | '.join(cells) + ' |')
            if number == 0:
                out.append('| ' + ' | '.join(['---'] * columns) + ' |')
        return out


def to_markdown(blocks, image=None, heads=False):
    """Blocks, or the nodes a copy holds, as Markdown. Images are left out,
    as other apps cannot reach their files, unless image is given:
    image(attrs) is the Markdown of an image. With heads, a code block's
    fence holds its title, whether it is collapsed, and whether Run uses no
    terminal: ```bash title="Build" collapsed no-terminal, and a <br> that
    is inline code's own in a table cell has a backslash before it, as
    `ynote read` gives a note, which reads back as the same note; a copy
    leaves them out, as an app that does not read them could show them in
    the code."""
    return '\n'.join(_Writer(image, heads).blocks(blocks_of(blocks)))


# ---------------------------------------------------------------- to plain text

def to_plain(blocks):
    """Blocks, or the nodes a copy holds, as text with no Markdown, for an
    app that would show its marks: formats, links' addresses, fences, and
    images are left out. What a list says stays, its bullets, numbers, boxes,
    and levels, but for one item alone, which is its text. A table's cells
    are apart by tabs, as a spreadsheet takes them."""
    blocks = blocks_of(blocks)
    while len(blocks) == 1 and blocks[0].get('type') in _LISTS and len(blocks[0].get('content') or []) == 1:
        blocks = blocks[0]['content'][0].get('content') or []
    return '\n'.join(_plain_lines(blocks))


def _plain_lines(blocks):
    out = []
    for node in blocks:
        kind, content = node.get('type'), node.get('content') or []
        if kind in ('paragraph', 'heading', 'expand_title', 'code_block'):
            text = ''.join('\n' if n.get('type') == 'hard_break' else n.get('text', '') for n in content)
            out.extend(text.split('\n'))
        elif kind == 'horizontal_rule':
            out.append('')
        elif kind in _LISTS:
            for number, item in enumerate(content, 1):
                marker = f'{number}. ' if kind == 'ordered_list' else '- '
                indent = ' ' * len(marker)
                checked = (item.get('attrs') or {}).get('checked')
                if checked is not None:
                    marker = '[x] ' if checked else '[ ] '
                first, *rest = _plain_lines(item.get('content') or []) or ['']
                out.append((marker + first).rstrip())
                out.extend(indent + line if line else '' for line in rest)
        elif kind == 'table':
            for row in content:
                out.append('\t'.join(' '.join(_plain_lines(cell.get('content') or [])).replace('\t', ' ')
                                     for cell in row.get('content') or []))
        else:
            out.extend(_plain_lines(content))
    return out


# ------------------------------------------------------------------ from Markdown

_FENCE_RE = re.compile(r'^( {0,3})(`{3,}|~{3,})(.*)$')
_HEADING_RE = re.compile(r'^ {0,3}#{1,6}(?:[ \t]+(.*?))?(?:[ \t]+#+)?[ \t]*$')
_BREAK_RE = re.compile(r'^ {0,3}([-*_])(?:[ \t]*\1){2,}[ \t]*$')
_DETAILS_RE = re.compile(
    r'^\s*<details(\s+open)?\s*>\s*(?:<summary>((?:\\.|[^\\])*?)</summary>)?\s*$', re.I)
_SUMMARY_RE = re.compile(r'^\s*<summary>((?:\\.|[^\\])*?)</summary>\s*$', re.I)
_DETAILS_END_RE = re.compile(r'^\s*</details>\s*$', re.I)
_QUOTE_RE = re.compile(r'^ {0,3}>[ \t]?(.*)$')
_ITEM_RE = re.compile(r'^([ \t]*)([-*+]|\d{1,9}[.)])(?:[ \t]|$)')


def _break_at(line):
    """Where the line break a line ends in starts, or None: two or more
    spaces, or a backslash that no backslash escapes."""
    m = re.search(r' {2,}$', line)
    if m:
        return m.start()
    if re.search(r'(?<!\\)(?:\\\\)*\\$', line):
        return len(line) - 1
    return None
_TODO_RE = re.compile(r'^\[([ xX])\](?:[ \t]|$)')
_DELIMITER_CELL_RE = re.compile(r'^:?-+:?$')
_BOLD_RE = re.compile(r'\*\*(?=\S)(.+?)(?<=\S)\*\*')
_AUTOLINK_RE = re.compile(r'<((?:https?|ftp|file)://[^>\s]+)>', re.I)
_BR_RE = re.compile(r'<br\s*/?>', re.I)
_TITLE_RE = re.compile(r'(?:^|\s)title="((?:\\.|[^"\\])*)"')


def _fence_info(info):
    """What a fence says after its backticks, as (language, title,
    collapsed, terminal): ```bash title="Build" collapsed no-terminal, as
    to_markdown() writes it. The language is the first word before the
    title, as other apps read it."""
    m = _TITLE_RE.search(info)
    words = (info[:m.start()] if m else info).split()
    if words and words[0] in ('collapsed', 'no-terminal'):
        # No language, as a fence with only no-terminal.
        words.insert(0, '')
    rest = words[1:] + (info[m.end():].split() if m else [])
    title = re.sub(r'\\(.)', r'\1', m.group(1)) if m else ''
    return (words[0].lower() if words else ''), title, 'collapsed' in rest, 'no-terminal' not in rest


def _indent(line):
    """How far line is indented, a tab to the next of every four columns."""
    width = 0
    for ch in line:
        if ch == ' ':
            width += 1
        elif ch == '\t':
            width += 4 - width % 4
        else:
            break
    return width


def _dedent(line, columns):
    """line without its first columns of indent, as far as it has them."""
    width = i = 0
    while i < len(line) and width < columns and line[i] in ' \t':
        step = 1 if line[i] == ' ' else 4 - width % 4
        if width + step > columns:
            # A tab across the cut: the rest of it as spaces.
            return ' ' * (width + step - columns) + line[i + 1:]
        width += step
        i += 1
    return line[i:]


def _fence(line):
    """The fence a line opens, as (its indent, its run), or None: a run of
    backticks cannot name what holds a backtick."""
    m = _FENCE_RE.match(line)
    if not m or (m.group(2)[0] == '`' and '`' in m.group(3)):
        return None
    return m


def _closes(line, run):
    stripped = line.strip()
    return (_indent(line) < 4 and len(stripped) >= len(run)
            and not stripped.strip(run[0]))


def _table_cells(line):
    """The cells of a Markdown table row, or None for a line that is not
    one. A pipe with a backslash before it is a pipe in a cell, also in
    code, as GitHub reads it."""
    if '|' not in line or _indent(line) >= 4:
        return None
    row = line.strip()
    if row.startswith('|'):
        row = row[1:]
    if row.endswith('|') and not row.endswith('\\|'):
        row = row[:-1]
    cells, cell, i = [], [], 0
    while i < len(row):
        if row[i] == '\\' and row[i + 1:i + 2] == '|':
            cell.append('|')
            i += 2
            continue
        if row[i] == '|':
            cells.append(''.join(cell))
            cell = []
        else:
            cell.append(row[i])
        i += 1
    cells.append(''.join(cell))
    return [c.strip() for c in cells]


def _table_columns(lines, at):
    """How many columns the table starting at lines[at] has: its header row
    and the delimiter row under it agree. None when no table starts there."""
    if at + 1 >= len(lines):
        return None
    header, delimiter = _table_cells(lines[at]), _table_cells(lines[at + 1])
    if (header is None or delimiter is None or len(header) != len(delimiter)
            or not all(_DELIMITER_CELL_RE.match(c) for c in delimiter)):
        return None
    return len(header)


def _cell_lines(cell):
    """A cell's lines, split at each <br> that no backslash escapes."""
    lines, start, i = [], 0, 0
    while i < len(cell):
        if cell[i] == '\\':
            i += 2
            continue
        m = _BR_RE.match(cell, i)
        if m:
            lines.append(cell[start:i])
            i = start = m.end()
            continue
        i += 1
    lines.append(cell[start:])
    return lines


def _text(text, bold=False, code=False, href=None):
    node = {'type': 'text', 'text': text}
    marks = ([{'type': 'strong'}] if bold else []) + ([{'type': 'code'}] if code else []) + (
        [{'type': 'link', 'attrs': {'href': href}}] if href else [])
    if marks:
        node['marks'] = marks
    return node


class _Reader:
    def __init__(self, image=None, first_note=False):
        self.image = image
        self.first_note = first_note
        self.in_cell = False

    # --- inline ---------------------------------------------------------

    def inline(self, text):
        """One line of Markdown as inline nodes: code first, as Markdown
        reads it, then escapes, links and images, bold, and addresses."""
        # Code spans, each one character of the line the rest is read on,
        # with its code by where it is.
        raw, code_at = [], {}
        at = i = 0
        while i < len(text):
            if text[i] == '\\' and i + 1 < len(text):
                raw.append(text[i:i + 2])
                at += 2
                i += 2
                continue
            if text[i] != '`':
                raw.append(text[i])
                at += 1
                i += 1
                continue
            run = len(text[i:]) - len(text[i:].lstrip('`'))
            m = re.compile(r'(?<!`)' + '`' * run + r'(?!`)').search(text, i + run)
            if m is None:
                raw.append(text[i:i + run])
                at += run
                i += run
                continue
            body = text[i + run:m.start()]
            if len(body) >= 2 and body[0] == ' ' and body[-1] == ' ' and body.strip():
                body = body[1:-1]
            if self.in_cell:
                body = _BR_ESCAPED_RE.sub(lambda m: '\\' * (len(m.group(1)) // 2) + m.group(2), body)
            code_at[at] = body
            raw.append('\0')
            at += 1
            i = m.end()
        line = ''.join(raw)
        n = len(line)

        syntax = [False] * n      # a character that is Markdown's, not text
        literal = [False] * n     # one that is text whatever it is
        bold = [False] * n
        link = [None] * n
        images = {}               # where an image is, its node, or text for it

        i = 0
        while i < n:
            if line[i] == '\\' and i + 1 < n and line[i + 1] in _PUNCTUATION:
                syntax[i] = literal[i + 1] = True
                i += 2
            else:
                i += 1

        def plain(at):
            return not literal[at] and not syntax[at]

        def label_end(start):
            """Where the ] that closes the [ at start is, or None."""
            depth = 0
            for at in range(start, n):
                if not plain(at):
                    continue
                if line[at] == '[':
                    depth += 1
                elif line[at] == ']':
                    depth -= 1
                    if depth == 0:
                        return at
            return None

        def destination(start):
            """The address of a link from the ( at start, and where its ) is,
            or None."""
            at = start + 1
            while at < n and line[at] in ' \t':
                at += 1
            href = []
            if at < n and line[at] == '<':
                at += 1
                while at < n and not (line[at] == '>' and plain(at)):
                    if at in code_at or (line[at] == '<' and plain(at)):
                        return None
                    if not syntax[at]:
                        href.append(line[at])
                    at += 1
                if at >= n:
                    return None
                at += 1
            else:
                depth = 0
                while at < n and not line[at].isspace():
                    if at in code_at:
                        return None
                    if plain(at) and line[at] == '(':
                        depth += 1
                    elif plain(at) and line[at] == ')':
                        if depth == 0:
                            break
                        depth -= 1
                    if not syntax[at]:
                        href.append(line[at])
                    at += 1
            # A title, which a note has no place for.
            m = re.compile(r'[ \t]+(?:"[^"]*"|\'[^\']*\')').match(line, at)
            if m:
                at = m.end()
            while at < n and line[at] in ' \t':
                at += 1
            if at >= n or line[at] != ')' or not plain(at):
                return None
            return ''.join(href), at

        def note_link(start):
            """The title of a [[Note Name]] at start, and where its last ] is,
            or None."""
            if start + 1 >= n or line[start + 1] != '[' or not plain(start + 1):
                return None
            at = start + 2
            while at < n and not (line[at] == ']' and plain(at)):
                if at in code_at or not plain(at) or line[at] == '[':
                    return None
                at += 1
            if at + 1 >= n or line[at + 1] != ']' or not plain(at + 1):
                return None
            name = line[start + 2:at]
            return (name, at + 1) if name and name == name.strip() else None

        def links(start, end, in_label):
            at = start
            while at < end:
                image = line[at] == '!' and at + 1 < end and line[at + 1] == '[' and plain(at) and plain(at + 1)
                if not image and not (line[at] == '[' and plain(at)):
                    if line[at] == '<' and plain(at) and not in_label:
                        m = _AUTOLINK_RE.match(line, at)
                        if m and all(x not in code_at for x in range(m.start(), m.end())):
                            syntax[at] = syntax[m.end() - 1] = True
                            for x in range(at + 1, m.end() - 1):
                                literal[x], link[x] = True, m.group(1)
                            at = m.end()
                            continue
                    at += 1
                    continue
                opening = at + 1 if image else at
                close = label_end(opening)
                found = close is not None and close + 1 < end and line[close + 1] == '(' and plain(close + 1)
                found = found and destination(close + 1)
                if not found and not image and not in_label:
                    wiki = note_link(at)
                    href = wiki and wiki[1] < end and notelinks.href_for(wiki[0], self.first_note)
                    if href:
                        name, last = wiki
                        for x in (at, at + 1, last - 1, last):
                            syntax[x] = True
                        for x in range(at + 2, last - 1):
                            link[x] = href
                        at = last + 1
                        continue
                if not found or (in_label and not image):
                    at += 1
                    continue
                href, last = found
                if close + 1 > end or last >= end:
                    at += 1
                    continue
                for x in range(at, opening + 1):
                    syntax[x] = True
                for x in range(close, last + 1):
                    syntax[x] = True
                if image:
                    alt = ''.join(line[x] for x in range(opening + 1, close) if not syntax[x] and x not in code_at)
                    for x in range(opening + 1, close):
                        syntax[x] = True
                    attrs = self.image and self.image(alt, href)
                    # One that cannot be put in, as on the web, a link to it.
                    images[at] = ({'type': 'image', 'attrs': {'file': attrs['file'], 'name': attrs.get('name', alt)}}
                                  if attrs else _text(alt or href, False, False, href or None))
                else:
                    for x in range(opening + 1, close):
                        link[x] = href
                    links(opening + 1, close, True)
                at = last + 1

        links(0, n, False)

        # Bold, read where neither an escape nor a link's own characters are.
        shown = ''.join('\1' if literal[x] else '\2' if syntax[x] else line[x] for x in range(n))
        for m in _BOLD_RE.finditer(shown):
            for x in (m.start(), m.start() + 1, m.end() - 2, m.end() - 1):
                syntax[x] = True
            for x in range(m.start(1), m.end(1)):
                bold[x] = True

        # Addresses in plain text, links as typing makes them.
        at = 0
        while at < n:
            if not plain(at) or at in code_at or link[at] or at in images:
                at += 1
                continue
            end = at
            while end < n and plain(end) and end not in code_at and not link[end] and end not in images:
                end += 1
            run = line[at:end]
            for m in URL_RE.finditer(run):
                url = trim_url(m.group(0))
                if '://' in url and not url.endswith('://'):
                    for x in range(at + m.start(), at + m.start() + len(url)):
                        link[x] = url
            at = end

        nodes = []

        def add(node):
            last = nodes[-1] if nodes else None
            if (last and last.get('type') == 'text' and node.get('type') == 'text'
                    and last.get('marks') == node.get('marks')):
                last['text'] += node['text']
            else:
                nodes.append(node)
        for x in range(n):
            if x in images:
                found = images[x]
                if found['type'] == 'text':
                    if found['text']:
                        add(_text(found['text'], bold[x], False, _marks(found)[2] or link[x]))
                elif bold[x] or link[x]:
                    add(dict(found, marks=_text('', bold[x], False, link[x])['marks']))
                else:
                    add(found)
                continue
            if syntax[x]:
                continue
            if x in code_at:
                if code_at[x]:
                    add(_text(code_at[x], bold[x], True, link[x]))
                continue
            add(_text(line[x], bold[x], False, link[x]))
        return nodes

    # --- blocks ---------------------------------------------------------

    def blocks(self, lines, cell=False):
        """Lines of Markdown as blocks. In a cell, no table."""
        out = []
        blanks = 0      # the empty paragraphs at the end of out, from blank lines
        i = 0
        while i < len(lines):
            line = lines[i]
            if not line.strip():
                out.append(paragraph())
                blanks += 1
                i += 1
                continue
            block, i = self.block(lines, i, cell)
            # The blank line that only keeps two blocks apart is no line.
            if blanks and len(out) > blanks and _apart(out[-blanks - 1], block):
                out.pop()
            out.append(block)
            blanks = 0
        return out

    def block(self, lines, i, cell):
        """The block lines[i] starts, and where the next starts."""
        line = lines[i]
        fence = _fence(line)
        if fence:
            return self.code(lines, i, fence, cell)
        details = _DETAILS_RE.match(line)
        if details:
            return self.expand(lines, i, details, cell)
        if _BREAK_RE.match(line):
            return {'type': 'horizontal_rule'}, i + 1
        m = _HEADING_RE.match(line)
        if m:
            content = self.inline(_spaces_back((m.group(1) or '').strip()))
            return dict({'type': 'heading'}, **({'content': content} if content else {})), i + 1
        if _QUOTE_RE.match(line):
            inner = []
            while i < len(lines) and _QUOTE_RE.match(lines[i]):
                inner.append(_QUOTE_RE.match(lines[i]).group(1))
                i += 1
            return {'type': 'blockquote', 'content': self.blocks(inner, cell) or [paragraph()]}, i
        if _ITEM_RE.match(line):
            return self.list(lines, i, cell)
        columns = None if cell else _table_columns(lines, i)
        if columns:
            return self.table(lines, i, columns)
        return self.paragraph(lines, i)

    def paragraph(self, lines, i):
        """The paragraph lines[i] starts, and where the next block starts: a
        line that ends in two spaces or a backslash and is followed by a line
        of text goes on in the same paragraph, a line break between them."""
        content = []
        while True:
            line = lines[i]
            i += 1
            mark = _break_at(line)
            follows = mark is not None and i < len(lines) and self.continues(lines, i)
            if follows:
                line = line[:mark]
            content.extend(self.inline(_spaces_back(line)))
            if not follows:
                break
            content.append({'type': 'hard_break'})
        return paragraph(content or None), i

    def continues(self, lines, i):
        """Whether lines[i] goes on the paragraph above it: it is text, which
        starts no block, or the backslash alone that is an empty line before
        a break."""
        line = lines[i]
        if not line.strip():
            return False
        if line == '\\':
            return True
        return not (_fence(line) or _DETAILS_RE.match(line) or _DETAILS_END_RE.match(line)
                    or _BREAK_RE.match(line) or _HEADING_RE.match(line) or _QUOTE_RE.match(line)
                    or _ITEM_RE.match(line))

    def code(self, lines, i, fence, cell=False):
        indent, run = len(fence.group(1)), fence.group(2)
        language, title, collapsed, terminal = _fence_info(fence.group(3))
        body = []
        i += 1
        while i < len(lines) and not _closes(lines[i], run):
            line = _dedent(lines[i], indent)
            body.append(re.sub(r'\\([\\<])', r'\1', line) if cell else line)
            i += 1
        block = {'type': 'code_block'}
        attrs = {}
        if language:
            attrs['language'] = language
        if title or collapsed:
            attrs.update(title=title, collapsed=collapsed)
        if not terminal:
            attrs['terminal'] = False
        if attrs:
            block['attrs'] = attrs
        if '\n'.join(body):
            block['content'] = [{'type': 'text', 'text': '\n'.join(body)}]
        return block, i + 1

    def expand(self, lines, i, details, cell=False):
        title = details.group(2)
        i += 1
        if title is None and i < len(lines) and _SUMMARY_RE.match(lines[i]):
            title = _SUMMARY_RE.match(lines[i]).group(1)
            i += 1
        # Up to its </details>, past those of the sections it holds and what
        # code holds.
        inner, depth, fence = [], 0, None
        while i < len(lines):
            line = lines[i]
            if fence:
                if _closes(line.lstrip(), fence):
                    fence = None
            elif _fence(line.lstrip()):
                fence = _fence(line.lstrip()).group(2)
            elif _DETAILS_RE.match(line):
                depth += 1
            elif _DETAILS_END_RE.match(line):
                if depth == 0:
                    i += 1
                    break
                depth -= 1
            inner.append(line)
            i += 1
        # The blank lines GitHub needs around what it holds.
        if inner and not inner[0].strip():
            inner = inner[1:]
        if inner and not inner[-1].strip():
            inner = inner[:-1]
        heading = {'type': 'expand_title'}
        content = self.inline(_spaces_back((title or '').strip()))
        if content:
            heading['content'] = content
        return {'type': 'expand', 'attrs': {'open': bool(details.group(1))},
                'content': [heading] + (self.blocks(inner, cell) or [paragraph()])}, i

    def list(self, lines, i, cell):
        def kind(marker):
            # A list goes on while its items have its marker: -, *, or +,
            # or a number with . or ).
            return marker[-1] if marker[-1] in '.)' else marker
        first = kind(_ITEM_RE.match(lines[i]).group(2))
        ordered = first in '.)'
        items = []
        while i < len(lines):
            m = _ITEM_RE.match(lines[i])
            if not m or _BREAK_RE.match(lines[i]) or kind(m.group(2)) != first:
                break
            indent = _indent(lines[i])
            start = indent + len(m.group(2)) + 1
            rest = _dedent(lines[i], indent)[len(m.group(2)) + 1:]
            checked = None
            todo = _TODO_RE.match(rest)
            if todo:
                checked = todo.group(1) != ' '
                rest = rest[todo.end():]
            # What goes under its text is its own: as far in as the text,
            # or two columns in from the marker, as some write a list
            # under a number.
            least = min(start, indent + 2)
            body = [rest]
            i += 1
            while i < len(lines):
                line = lines[i]
                if line.strip():
                    if _indent(line) < least:
                        break
                    body.append(_dedent(line, start))
                    i += 1
                    continue
                if _indent(line) >= start:
                    body.append(_dedent(line, start))
                    i += 1
                    continue
                # An empty line, of an item only when the next line is.
                ahead = next((x for x in lines[i + 1:] if x.strip()), None)
                if ahead is None:
                    break
                if _indent(ahead) < least:
                    # Blank lines between the items of a list, as an AI's
                    # answer has them, do not end it: the next item is its own.
                    n = _ITEM_RE.match(ahead)
                    if (n and _indent(ahead) == indent and kind(n.group(2)) == first
                            and not _BREAK_RE.match(ahead)):
                        i = lines.index(ahead, i)
                    break
                body.append('')
                i += 1
            content = self.blocks(body, cell) or [paragraph()]
            if content[0].get('type') not in ('paragraph',) + _LISTS:
                content.insert(0, paragraph())
            items.append({'type': 'list_item', 'attrs': {'checked': checked}, 'content': content})
        return {'type': 'ordered_list' if ordered else 'bullet_list', 'content': items}, i

    def table(self, lines, i, columns):
        rows = []
        at = i + 2
        found = [_table_cells(lines[i])]
        while at < len(lines) and lines[at].strip() and _table_cells(lines[at]) is not None:
            found.append(_table_cells(lines[at]))
            at += 1
        for number, cells in enumerate(found):
            cells = (cells + [''] * columns)[:columns]
            row = []
            for cell in cells:
                self.in_cell = True
                try:
                    content = self.blocks(_cell_lines(_cell_ends_back(cell)), cell=True) or [paragraph()]
                finally:
                    self.in_cell = False
                row.append({'type': 'table_header' if number == 0 else 'table_cell',
                            'attrs': {'colspan': 1, 'rowspan': 1, 'colwidth': None},
                            'content': content})
            rows.append({'type': 'table_row', 'content': row})
        return {'type': 'table', 'content': rows}, at


def from_markdown(text, image=None, first_note=False):
    """Markdown as blocks, as a paste of it makes them. An image,
    ![its name](its file), is put in when image is given and
    image(name, file) gives its attrs, {'file', 'name'}; else it is a link
    to its file. [[Title]] is a link to the note titled so, or text when no
    note is; a title several notes have raises notelinks.AmbiguousTitle,
    unless first_note, which links to the first (notelinks.href_for())."""
    lines = text.replace('\r\n', '\n').replace('\r', '\n').split('\n')
    return _Reader(image, first_note).blocks(lines)
