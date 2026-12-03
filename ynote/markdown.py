"""Markdown for the clipboard: a copy goes out as Markdown, and Markdown pasted
in comes back with its formats.

A note is kept as plain text with format ranges (see models.py), not as
Markdown, so search, undo and the editor see the text as it is shown. These
functions convert between that and Markdown at the clipboard only. They take
and give a rich state as NoteWindow uses it for its own clipboard: 'text' and
the 'bold', 'heading', 'code' (code block lines) and 'backtick' (inline code)
ranges, as [start, end] offsets into the text. A table is in the text itself:
each row starts with TABLE_MARKER and has its cells separated by tabs. So is a
section that folds away, which is HTML's <details> in Markdown.
"""
import os
import re

from .config import (
    BULLET_MARKER, CHECKBOX_MARKER, CHECKED_MARKER, CODE_ANCHOR, CODE_PAD_CHAR,
    NUMBER_MARKER, EXPAND_CLOSED, EXPAND_END, EXPAND_OPEN, QUOTE_MARKER,
    DIVIDER_TEXT, IMAGE_ANCHOR, LINE_BREAK, TABLE_MARKER,
)

MARKDOWN_MARKERS = {
    BULLET_MARKER: '- ',
    CHECKBOX_MARKER: '- [ ] ',
    CHECKED_MARKER: '- [x] ',
    # Numbered in to_markdown(), 1. 2. 3. in each list.
    NUMBER_MARKER: '1. ',
    QUOTE_MARKER: '> ',
}
# A level of a nested list in Markdown, as GitHub writes it.
MARKDOWN_INDENT = '  '
FENCE = '```'

_INVISIBLE = {CODE_ANCHOR: '', CODE_PAD_CHAR: '', IMAGE_ANCHOR: '',
              TABLE_MARKER: '', EXPAND_END: ''}


def _clean(text):
    return ''.join(_INVISIBLE.get(c, c) for c in text)


def _flags(length, ranges):
    flags = [False] * length
    for start, end in ranges:
        for i in range(max(0, start), min(length, end)):
            flags[i] = True
    return flags


def is_all_code(state):
    """Whether every character of the state but its line breaks is code, so
    it is copied as it is: a command goes into a terminal without fences."""
    text = state.get('text', '')
    code = _flags(len(text), state.get('code', []) + state.get('backtick', []))
    visible = [i for i, c in enumerate(text) if c != '\n']
    return bool(visible) and all(code[i] for i in visible)


# ------------------------------------------------------------------ to Markdown

def _code_span(body):
    """body as an inline code span, with a fence longer than any run of
    backticks in it."""
    longest = max((len(run) for run in re.findall('`+', body)), default=0)
    fence = '`' * (longest + 1)
    if body.startswith('`') or body.endswith('`'):
        body = f' {body} '
    return f'{fence}{body}{fence}'


def _inline(text, bold, code, link=None):
    """One line of text with its bold, inline code, and links as Markdown:
    a link as [its text](its address), or the address alone when that is
    its text."""
    out = []
    i = 0
    while i < len(text):
        if link and link[i]:
            j = i
            while j < len(text) and link[j] == link[i]:
                j += 1
            label = _inline(text[i:j], bold[i:j], code[i:j]).strip()
            href = link[i]
            # Brackets in the text, as a file's name may have, would end it.
            label = re.sub(r'([\\\[\]])', r'\\\1', label)
            out.append(href if label in (href, '') else f'[{label}]({href})')
            i = j
            continue
        # A run bold or not, its inline code as spans in it: bold around
        # code is **`code`**.
        j = i
        while j < len(text) and bold[j] == bold[i] and not (link and link[j]):
            j += 1
        parts = []
        k = i
        while k < j:
            m = k
            while m < j and code[m] == code[k]:
                m += 1
            piece = _clean(text[k:m])
            if not code[k]:
                parts.append(piece)
            elif piece.strip():
                parts.append(_code_span(piece))
            k = m
        run = ''.join(parts)
        if bold[i] and run.strip():
            # Emphasis cannot start or end with a space in Markdown.
            lead = run[:len(run) - len(run.lstrip())]
            trail = run[len(run.rstrip()):]
            out.append(f'{lead}**{run.strip()}**{trail}')
        else:
            out.append(run)
        i = j
    return ''.join(out)


def _list_parts(line):
    stripped = line.lstrip(' \t')
    indent = line[:len(line) - len(stripped)]
    for marker in MARKDOWN_MARKERS:
        if stripped.startswith(marker):
            return indent, marker, stripped[len(marker):]
    return None


def _table_row(text, start, end, bold, inline, link, columns):
    """One row of a table, the text from start to end, as a Markdown row of
    `columns` cells."""
    cells = []
    cell_start = start + len(TABLE_MARKER)
    for cell in text[cell_start:end].split('\t'):
        cell_end = cell_start + len(cell)
        body = _inline(cell, bold[cell_start:cell_end], inline[cell_start:cell_end], link[cell_start:cell_end]).strip()
        cells.append(body.replace(LINE_BREAK, '<br>').replace('|', '\\|'))
        cell_start = cell_end + 1
    cells += [''] * (columns - len(cells))
    return '| ' + ' | '.join(cells) + ' |'


def _cell_markdown(cell, image=None):
    """A table cell's text and formats as the Markdown of one cell: its
    lines joined by <br>, as GitHub breaks a line in a cell, and any pipe
    escaped."""
    # A line of code is inline code there, as a cell has no room for fences.
    cell = dict(cell, code=[],
                backtick=cell.get('backtick', []) + cell.get('code', []))
    lines = [line.strip() for line in to_markdown(cell, image).split('\n')]
    return '<br>'.join(lines).replace('|', '\\|')


def _rich_table(rows, image=None):
    """A table of editors' rows as a Markdown table, its first row the
    header."""
    columns = max(len(row) for row in rows)
    out = []
    for number, row in enumerate(rows):
        # A header is bold in Markdown already.
        cells = [_cell_markdown(dict(cell, bold=[]) if number == 0 else cell, image)
                 for cell in row]
        cells += [''] * (columns - len(cells))
        out.append('| ' + ' | '.join(cells) + ' |')
        if number == 0:
            out.append('| ' + ' | '.join(['---'] * columns) + ' |')
    return out


def _with_images(text, images, rich_tables, image):
    """The text with each image's anchor made a character of its own, and
    what each such character stands for, image(meta) of its image. The
    characters are of a private use plane the text does not hold, one per
    image, so the ranges keep their offsets and the image goes through the
    formats as one character."""
    chars = list(text)
    shown = {}
    code = 0xF0000
    for meta in images or []:
        offset = int(meta.get('offset', -1))
        if not (0 <= offset < len(text)) or text[offset] != IMAGE_ANCHOR or offset in rich_tables:
            continue
        while chr(code) in text:
            code += 1
        chars[offset] = chr(code)
        shown[chr(code)] = image(meta)
        code += 1
    return ''.join(chars), shown


def image_markdown(meta, folder='images'):
    """An image as Markdown, ![its name](folder/its file)."""
    alt = re.sub(r'([\\\[\]])', r'\\\1', meta.get('original_name') or '').replace('\n', ' ')
    return f'![{alt}]({folder}/{os.path.basename(meta.get("file", ""))})'


def _fence(language, head=None):
    """A code block's opening fence: ```bash, and with head, its title and
    whether it is collapsed, (title, collapsed), after the language:
    ```bash title="Build" collapsed. Other apps read the language alone."""
    info = language or ''
    title, collapsed = head or ('', False)
    if title or collapsed:
        info += ' title="' + re.sub(r'(["\\])', r'\\\1', title) + '"'
    if collapsed:
        info += ' collapsed'
    return FENCE + info


def to_markdown(state, image=None, heads=False):
    """The state's text as Markdown. Images are left out, as other apps
    cannot reach their files, unless image is given: image(meta) is the
    Markdown of an image, from its metadata (images.py). With heads, each
    code block's fence holds its title and whether it is collapsed (_fence()),
    as `ynote read` gives a note; the clipboard leaves them out, as an app
    that does not read them could show them as code."""
    text = state.get('text', '')
    # A table of editors is a placeholder in the text at its offset.
    rich_tables = {table.get('offset'): table.get('rows') or []
                   for table in state.get('tables', []) or []}
    shown = {}
    if image:
        text, shown = _with_images(text, state.get('images'), rich_tables, image)
    bold = _flags(len(text), state.get('bold', []))
    heading = _flags(len(text), state.get('heading', []))
    block = _flags(len(text), state.get('code', []))
    inline = _flags(len(text), state.get('backtick', []))
    languages = {at: language for at, language in state.get('languages') or []}
    code_heads = ({at: (title, collapsed) for at, title, collapsed in state.get('code_heads') or []}
                  if heads else {})
    link = [None] * len(text)
    for start, end, href in state.get('links', []) or []:
        for i in range(max(0, start), min(len(text), end)):
            link[i] = href

    lines = text.split('\n')
    starts = []
    offset = 0
    for line in lines:
        starts.append(offset)
        offset += len(line) + 1

    def is_row(n):
        start = starts[n]
        end = start + len(lines[n])
        return (lines[n].startswith(TABLE_MARKER)
                and not all(block[start:end]))

    out = []
    in_block = False
    table_columns = None   # inside a table, how many columns it has
    # For each level of the list items open: the number of the last item if
    # numbered, else 0; and how wide its marker is, as an item nested in it
    # is indented to its text.
    numbers, widths = [], []
    for number, line in enumerate(lines):
        start = starts[number]
        end = start + len(line)
        if line == IMAGE_ANCHOR and start in rich_tables:
            if in_block:
                out.append(FENCE)
                in_block = False
            if out and out[-1].strip():
                out.append('')
            out.extend(_rich_table(rich_tables[start], image))
            # Text right under a table would be read as one more row.
            table_columns = 0
            continue
        is_block = end > start and all(block[start:end])
        language = languages.get(start) if is_block else None
        if is_block and in_block and language is not None:
            # A block right after another.
            out.extend([FENCE, _fence(language, code_heads.get(start))])
        elif is_block != in_block:
            out.append(_fence(language, code_heads.get(start)) if is_block else FENCE)
            in_block = is_block
        if is_block:
            table_columns = None
            out.append(_clean(line))
            continue

        if is_row(number):
            header = table_columns is None
            if header:
                last = number
                while last + 1 < len(lines) and is_row(last + 1):
                    last += 1
                table_columns = max(lines[n].count('\t') + 1
                                    for n in range(number, last + 1))
            out.append(_table_row(text, start, end, bold, inline, link,
                                  table_columns))
            if header:
                out.append('| ' + ' | '.join(['---'] * table_columns) + ' |')
            continue
        if table_columns is not None:
            table_columns = None
            # Text right under a table would be read as one more row. The
            # end of an expand puts a blank line of its own.
            if line.strip() and line != EXPAND_END:
                out.append('')

        # A section: GitHub reads Markdown inside <details> only after a
        # blank line, and ends it at a blank line before </details>.
        for marker, tag in ((EXPAND_OPEN, '<details open>'),
                            (EXPAND_CLOSED, '<details>')):
            if line.startswith(marker):
                body = start + len(marker)
                title = _inline(text[body:end], bold[body:end], inline[body:end], link[body:end]).strip().replace(LINE_BREAK, ' ')
                out.extend([tag, f'<summary>{title}</summary>', ''])
                break
        else:
            if line == EXPAND_END:
                # A blank line after it too, as Markdown after HTML needs:
                # always one, which the reader drops (_sections()).
                out.extend(['', '</details>', ''])
                continue
        if line.startswith((EXPAND_OPEN, EXPAND_CLOSED)):
            continue

        if line == DIVIDER_TEXT:
            # Right under text, --- would make that text a heading.
            if out and out[-1].strip():
                out.append('')
            out.append(DIVIDER_TEXT)
            continue

        parts = _list_parts(line)
        if parts is not None:
            indent, marker, _body = parts
            level = indent.count('\t') + indent.count(' ') // 4
            # A quote in an item is indented to the item's text and leaves
            # the numbering as it is.
            if marker != QUOTE_MARKER:
                del numbers[level + 1:], widths[level + 1:]
            while len(widths) < level + (marker != QUOTE_MARKER):
                numbers.append(0)
                widths.append(len(MARKDOWN_INDENT))
            prefix = MARKDOWN_MARKERS[marker]
            if marker == NUMBER_MARKER:
                numbers[level] += 1
                prefix = f'{numbers[level]}. '
                widths[level] = len(prefix)
            elif marker != QUOTE_MARKER:
                numbers[level] = 0
                widths[level] = len(MARKDOWN_INDENT)
            body_start = start + len(indent) + len(marker)
            lead = ' ' * sum(widths[:level])
            # A line break in the item goes on under its text, as in a quote
            # under its >.
            under = lead + (prefix if marker == QUOTE_MARKER else ' ' * widths[level])
            body = _inline(text[body_start:end], bold[body_start:end], inline[body_start:end], link[body_start:end])
            out.append(lead + prefix + body.replace(LINE_BREAK, '  \n' + under))
            continue
        del numbers[:], widths[:]
        if end > start and all(heading[start:end]):
            out.append('# ' + _inline(text[start:end], bold[start:end], inline[start:end], link[start:end]).strip().replace(LINE_BREAK, ' '))
        else:
            out.append(_inline(line, bold[start:end], inline[start:end], link[start:end]).replace(LINE_BREAK, '  \n'))
    if in_block:
        out.append(FENCE)
    # Nothing follows a last expand: no blank line after it.
    if lines and lines[-1] == EXPAND_END and out and out[-1] == '':
        out.pop()
    markdown = '\n'.join(out)
    for char, image_md in shown.items():
        markdown = markdown.replace(char, image_md)
    return markdown


# ------------------------------------------------------------------ from Markdown

_FENCE_RE = re.compile(r'^ {0,3}(`{3,}|~{3,})')
_HEADING_RE = re.compile(r'^ {0,3}#{1,6}(?:[ \t]+(.*?))?(?:[ \t]+#+)?[ \t]*$')
_BREAK_RE = re.compile(r'^ {0,3}([-*_])(?:[ \t]*\1){2,}[ \t]*$')
_DETAILS_RE = re.compile(
    r'^\s*<details(\s+open)?\s*>\s*(?:<summary>(.*?)</summary>)?\s*$', re.I)
_SUMMARY_RE = re.compile(r'^\s*<summary>(.*?)</summary>\s*$', re.I)
_DETAILS_END_RE = re.compile(r'^\s*</details>\s*$', re.I)
_QUOTE_RE = re.compile(r'^ {0,3}>[ \t]?(.*)$')
_ITEM_RE = re.compile(r'^([ \t]*)[-*+][ \t]+(?:\[([ xX])\][ \t]+)?(.*)$')
_NUMBERED_RE = re.compile(r'^([ \t]*)\d{1,9}[.)][ \t]+(.*)$')
# Only **: __ would take apart names like __init__ in pasted text.
_BOLD_RE = re.compile(r'\*\*(?=\S)(.+?)(?<=\S)\*\*')
_LINK_RE = re.compile(r'!?\[((?:\\.|[^\]\\])*)\]\(([^)\s]+)(?:\s+"[^"]*")?\)')
_AUTOLINK_RE = re.compile(r'<((?:https?|ftp|file)://[^>\s]+)>')
_ESCAPE_RE = re.compile(r'\\([!-/:-@\[-`{-~])')
_DELIMITER_CELL_RE = re.compile(r'^:?-+:?$')
_TITLE_RE = re.compile(r'(?:^|\s)title="((?:\\.|[^"\\])*)"')


def _fence_info(info):
    """What a fence says after its backticks, as (language, title,
    collapsed): ```bash title="Build" collapsed, as _fence() writes it. The
    language is the first word before the title, as other apps read it."""
    m = _TITLE_RE.search(info)
    words = (info[:m.start()] if m else info).split()
    rest = words[1:] + (info[m.end():].split() if m else [])
    title = re.sub(r'\\(.)', r'\1', m.group(1)) if m else ''
    return (words[0].lower() if words else ''), title, 'collapsed' in rest


class _Builder:
    def __init__(self, image=None):
        self.text = []
        self.length = 0
        self.ranges = {'bold': [], 'heading': [], 'code': [], 'backtick': []}
        self.links = []
        self.languages = []
        self.code_heads = []
        self.image = image
        self.images = []

    def add(self, text, kind=None):
        if kind is not None and text:
            self.ranges[kind].append([self.length, self.length + len(text)])
        self.text.append(text)
        self.length += len(text)

    def add_plain(self, text, kind=None):
        """Text outside code: a link [its text](its address) as its text,
        linked; the rest as _plain() gives it."""
        pos = 0
        for m in _LINK_RE.finditer(text):
            meta = None
            if m.group(0).startswith('!'):
                meta = self.image and self.image(_plain(m.group(1)), m.group(2))
                if not meta:
                    continue
            self.add(_plain(text[pos:m.start()]), kind)
            if meta:
                self.images.append(dict(meta, offset=self.length))
                self.add(IMAGE_ANCHOR)
                pos = m.end()
                continue
            label = _plain(m.group(1)) or m.group(2)
            start = self.length
            self.add(label, kind)
            self.links.append([start, self.length, m.group(2)])
            pos = m.end()
        self.add(_plain(text[pos:]), kind)

    def state(self):
        return dict(self.ranges, text=''.join(self.text), images=self.images, links=self.links,
                    languages=self.languages, code_heads=self.code_heads)


def _plain(text):
    """Text outside code: links as their text and address, escapes undone."""
    def link(m):
        label, url = m.group(1), m.group(2)
        return url if not label or label == url else f'{label} ({url})'
    text = _LINK_RE.sub(link, text)
    text = _AUTOLINK_RE.sub(r'\1', text)
    return _ESCAPE_RE.sub(r'\1', text)


def _add_inline(builder, text):
    """Add one line of Markdown text: code spans first, then bold in what is
    left, as Markdown reads them."""
    i = 0
    plain_start = 0
    pieces = []
    while i < len(text):
        if text[i] == '\\' and i + 1 < len(text):
            i += 2
            continue
        if text[i] != '`':
            i += 1
            continue
        run = len(text[i:]) - len(text[i:].lstrip('`'))
        close = re.compile(r'(?<!`)' + '`' * run + r'(?!`)')
        m = close.search(text, i + run)
        if m is None:
            i += run
            continue
        body = text[i + run:m.start()]
        if (len(body) > 2 and body[0] == ' ' and body[-1] == ' '
                and body.strip()):
            body = body[1:-1]
        pieces.append(('text', text[plain_start:i]))
        pieces.append(('code', body))
        i = plain_start = m.end()
    pieces.append(('text', text[plain_start:]))

    # Bold is found on the line with each code span as one character, so
    # bold may hold code, as **`code`** does.
    line = ''.join('\0' if kind == 'code' else piece for kind, piece in pieces)
    state = [None] * len(line)          # None plain, True bold, False a marker
    for m in _BOLD_RE.finditer(line):
        for k in range(m.start(), m.end()):
            state[k] = m.start(1) <= k < m.end(1) or False
    at = 0
    for kind, piece in pieces:
        if kind == 'code':
            if piece.strip():
                start = builder.length
                builder.add(CODE_PAD_CHAR + piece + CODE_PAD_CHAR, 'backtick')
                if state[at]:
                    builder.ranges['bold'].append([start, builder.length])
            at += 1
            continue
        k = 0
        while k < len(piece):
            j = k
            while j < len(piece) and state[at + j] == state[at + k]:
                j += 1
            if state[at + k] is not False:
                builder.add_plain(piece[k:j], 'bold' if state[at + k] else None)
            k = j
        at += len(piece)


def _table_cells(line):
    """The cells of a Markdown table row, or None for a line that is not
    one. An escaped pipe is a pipe in a cell, also in code."""
    if '|' not in line or line.startswith('    '):
        return None
    row = line.strip()
    if row.startswith('|'):
        row = row[1:]
    if row.endswith('|') and not row.endswith('\\|'):
        row = row[:-1]
    cells, cell, i = [], [], 0
    while i < len(row):
        if row[i] == '\\' and i + 1 < len(row):
            cell.append('|' if row[i + 1] == '|' else row[i:i + 2])
            i += 2
            continue
        if row[i] == '|':
            cells.append(''.join(cell))
            cell = []
        else:
            cell.append(row[i])
        i += 1
    cells.append(''.join(cell))
    # A cell is one line of a note's table, where a tab is between cells.
    # A cell is one line of tab-separated text until it is made a table of
    # editors, which takes U+2028 for a line break in a cell.
    return [re.sub(r'<br\s*/?>', '\u2028', c.strip(), flags=re.I)
            .replace('\t', ' ') for c in cells]


def _table_columns(lines, at):
    """How many columns the table starting at lines[at] has: its header row
    and the delimiter row under it agree. None when no table starts there."""
    if at + 1 >= len(lines):
        return None
    header, delimiter = _table_cells(lines[at]), _table_cells(lines[at + 1])
    if (header is None or delimiter is None
            or len(header) != len(delimiter)
            or not all(_DELIMITER_CELL_RE.match(c) for c in delimiter)):
        return None
    return len(header)


def _add_table_row(builder, cells, columns):
    cells = (cells + [''] * columns)[:columns]
    builder.add(TABLE_MARKER)
    for index, cell in enumerate(cells):
        if index:
            builder.add('\t')
        _add_inline(builder, cell)


def _sections(lines):
    """The lines with each <details> block made a title line, its summary
    in it, and an end line, without the blank lines that only Markdown needs
    around a block's content. Code fences are left as they are."""
    out = []
    fence = None
    i = 0
    while i < len(lines):
        line = lines[i]
        m = _FENCE_RE.match(line)
        if fence is not None or m:
            if fence is None:
                fence = m.group(1)
            elif (line.strip() and not line.strip().lstrip(fence[0])
                  and len(line.strip()) >= len(fence)):
                fence = None
            out.append(line)
            i += 1
            continue
        m = _DETAILS_RE.match(line)
        if m:
            title = m.group(2)
            if title is None and i + 1 < len(lines):
                summary = _SUMMARY_RE.match(lines[i + 1])
                if summary:
                    title = summary.group(1)
                    i += 1
            marker = EXPAND_OPEN if m.group(1) else EXPAND_CLOSED
            out.append(('section', marker, title or ''))
            i += 1
            if i < len(lines) and not lines[i].strip():
                i += 1
            continue
        if _DETAILS_END_RE.match(line):
            if out and out[-1] == '':
                out.pop()
            out.append(('end',))
            i += 1
            if i < len(lines) and not lines[i].strip():
                i += 1
            continue
        out.append(line)
        i += 1
    return out


def _without_divider_gaps(lines):
    """The lines without the one blank line before a divider that to_markdown
    makes, so --- does not make the text above it a heading: it is no line of
    the note, and pasted back it left an empty one above the divider, where
    the caret went and seemed lost. Code, and a table's rows, are left."""
    out = []
    fence = None
    for line in lines:
        if isinstance(line, tuple):
            out.append(line)
            continue
        m = _FENCE_RE.match(line)
        if fence is not None or m:
            if fence is None:
                fence = m.group(1)
            elif (line.strip() and not line.strip().lstrip(fence[0])
                  and len(line.strip()) >= len(fence)):
                fence = None
            out.append(line)
            continue
        if (_BREAK_RE.match(line) and len(out) >= 2 and out[-1] == ''
                and isinstance(out[-2], str) and out[-2].strip() and '|' not in out[-2]):
            out.pop()
        out.append(line)
    return out


def _folded_items(lines):
    """The lines with a list kept whole: the blank lines between its items go,
    and a line indented under an item, which a note's item cannot hold as a
    line of its own, goes on the item's line, so a numbered list that has
    them is still one list, numbered 1, 2, 3, not many lists of one."""
    out = []
    fence = None
    last = None     # the index in out of the item the list is at, or None
    gap = []        # blank lines since it
    indent = 0
    for line in lines:
        if isinstance(line, tuple):
            out.extend(gap)
            gap = []
            last = None
            out.append(line)
            continue
        m = _FENCE_RE.match(line)
        if fence is not None or m:
            if fence is None:
                fence = m.group(1)
            elif (line.strip() and not line.strip().lstrip(fence[0])
                  and len(line.strip()) >= len(fence)):
                fence = None
            out.extend(gap)
            gap = []
            last = None
            out.append(line)
            continue
        item = _ITEM_RE.match(line) or _NUMBERED_RE.match(line)
        if item:
            if last is None:
                out.extend(gap)
            gap = []
            indent = len(item.group(1).expandtabs(4))
            last = len(out)
            out.append(line)
        elif not line.strip():
            gap.append(line)
        elif (last is not None and len(line) - len(line.lstrip()) > indent
              and not _HEADING_RE.match(line) and not _QUOTE_RE.match(line)
              and not _BREAK_RE.match(line) and '|' not in line):
            out[last] = out[last].rstrip() + LINE_BREAK + line.strip()
            gap = []
        else:
            out.extend(gap)
            gap = []
            last = None
            out.append(line)
    out.extend(gap)
    return out


def from_markdown(text, image=None):
    """A state for Markdown text, ready to paste into a note. An image,
    ![its name](its file), is put in when image is given and
    image(name, file) gives its metadata (images.py); else it is text.
    A fence's title and whether it is collapsed (_fence()) are kept."""
    builder = _Builder(image)
    fence = None
    language = None   # the language of the fence just opened
    head = None       # its title and whether it is collapsed
    levels = []   # the indents of the list items open, one per level
    first = True
    lines = _folded_items(_without_divider_gaps(_sections(text.replace('\r\n', '\n').split('\n'))))
    table_columns = None   # inside a table, how many columns it has
    skip_delimiter = False
    for number, line in enumerate(lines):
        if skip_delimiter:
            skip_delimiter = False
            continue
        if isinstance(line, tuple):
            table_columns = None
            levels = []
            if not first:
                builder.add('\n')
            first = False
            if line[0] == 'end':
                builder.add(EXPAND_END)
            else:
                builder.add(line[1])
                _add_inline(builder, line[2])
            continue
        if table_columns is not None:
            cells = _table_cells(line) if line.strip() else None
            if cells is None:
                table_columns = None
            else:
                builder.add('\n')
                _add_table_row(builder, cells, table_columns)
                continue
        if fence is None:
            columns = _table_columns(lines, number)
            if columns is not None:
                if not first:
                    builder.add('\n')
                first = False
                _add_table_row(builder, _table_cells(line), columns)
                table_columns = columns
                skip_delimiter = True
                levels = []
                continue
        # A fence line leaves no line of its own.
        if fence is not None:
            if line.strip() and not line.strip().lstrip(fence[0]) \
                    and len(line.strip()) >= len(fence):
                fence = language = None
                continue
        else:
            m = _FENCE_RE.match(line)
            if m:
                fence = m.group(1)
                # ```bash: the language, the first word after the fence.
                language, *head = _fence_info(line.strip()[len(fence):])
                levels = []
                continue

        if not first:
            builder.add('\n')
        first = False

        if fence is not None:
            if language is not None:
                builder.languages.append([builder.length, language])
                if head[0] or head[1]:
                    builder.code_heads.append([builder.length, *head])
                language = None
            builder.add(line or CODE_ANCHOR, 'code')
            continue
        if _BREAK_RE.match(line):
            builder.add(DIVIDER_TEXT)
            levels = []
            continue
        m = _HEADING_RE.match(line)
        if m:
            start = builder.length
            # Bold in a heading makes it bolder.
            _add_inline(builder, (m.group(1) or '').strip())
            if builder.length > start:
                builder.ranges['heading'].append([start, builder.length])
            levels = []
            continue
        m = _QUOTE_RE.match(line)
        if m:
            builder.add(QUOTE_MARKER)
            _add_inline(builder, m.group(1))
            levels = []
            continue
        m = _ITEM_RE.match(line)
        numbered = None if m else _NUMBERED_RE.match(line)
        if m or numbered:
            indent = len((m or numbered).group(1).expandtabs(4))
            while levels and indent < levels[-1]:
                levels.pop()
            if not levels or indent > levels[-1]:
                levels.append(indent)
            if numbered:
                marker, body = NUMBER_MARKER, numbered.group(2)
            else:
                check = m.group(2)
                marker = (BULLET_MARKER if check is None
                          else CHECKBOX_MARKER if check == ' ' else CHECKED_MARKER)
                body = m.group(3)
            builder.add('\t' * (len(levels) - 1) + marker)
            _add_inline(builder, body)
            continue
        levels = []
        _add_inline(builder, line)
    return builder.state()


def _line_kinds(state):
    """For the first and the last line of the state, whether it must be a
    line of its own: a list item, a divider, a heading, or code."""
    text = state['text']
    heading = _flags(len(text), state.get('heading', []))
    block = _flags(len(text), state.get('code', []))

    def whole(start, end):
        line = text[start:end]
        return (line == DIVIDER_TEXT or line.startswith(TABLE_MARKER)
                or (end > start and (
            all(heading[start:end]) or all(block[start:end]))))
    first_end = text.find('\n') if '\n' in text else len(text)
    last_start = text.rfind('\n') + 1
    first = whole(0, first_end) or _list_parts(text[:first_end]) is not None
    return first, whole(last_start, len(text))


def fit_between(state, before, after):
    """The state with a line break added in front when its first line must
    start a line and `before`, the text ahead of it on the line, is not blank,
    and one added behind when its last line must end a line and `after` is
    not empty. A list item takes the text after it on as its own."""
    first, last = _line_kinds(state)
    lead = 1 if first and before.strip() else 0
    trail = last and after != ''
    if not lead and not trail:
        return state
    shifted = {key: [[s + lead, e + lead] for s, e in ranges]
               for key, ranges in state.items()
               if key not in ('text', 'images', 'languages', 'code_heads')}
    shifted['languages'] = [[at + lead, language] for at, language in state.get('languages') or []]
    shifted['code_heads'] = [[at + lead, *head] for at, *head in state.get('code_heads') or []]
    text = '\n' * lead + state['text'] + ('\n' if trail else '')
    return dict(shifted, text=text, images=state.get('images', []))
