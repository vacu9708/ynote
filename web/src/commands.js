// What the Format and Insert menus and the shortcuts do. Each is a
// ProseMirror command: (state, dispatch) => whether it applies.
import {setBlockType, toggleMark, wrapIn, lift} from 'prosemirror-commands';
import {wrapInList, liftListItem, sinkListItem, splitListItem} from 'prosemirror-schema-list';
import {goToNextCell, addRowAfter, isInTable} from 'prosemirror-tables';
import {Selection, TextSelection} from 'prosemirror-state';
import {closeHistory} from 'prosemirror-history';
import {schema, isShell} from './schema.js';

const {paragraph, heading, code_block, blockquote, horizontal_rule, bullet_list,
  ordered_list, list_item, expand, expand_title, table, table_row, table_cell, table_header} = schema.nodes;

// On a selection only partly bold (or code), the format comes off, as in
// Confluence.
export const toggleBold = toggleMark(schema.marks.strong);
export const toggleInlineCode = toggleMark(schema.marks.code);

// The nearest ancestor of the selection's start of a type, as {node, pos, depth}.
export function ancestor(state, type) {
  const $from = state.selection.$from;
  for (let d = $from.depth; d > 0; d--) {
    if ($from.node(d).type === type) return {node: $from.node(d), pos: $from.before(d), depth: d};
  }
  return null;
}

// Whether the selection is all in one expand's title: a line of text,
// which takes no blocks, so the block commands and inserts are off there
// (their buttons and / items too), as Confluence's title is plain text.
export function inTitle(state) {
  const {$from, $to} = state.selection;
  return $from.parent.type === expand_title && $from.sameParent($to);
}

// A selection from before an expand that ends at the very start of its
// title, as Shift+Down or a drag past the line above ends it, holds none of
// that expand: what is copied, cut, deleted, or typed over ends before it.
// Taken as it was, the title's text joined the line above, or an empty
// expand went along. Starting at another expand's title start, before the
// one it ends at, that expand goes whole (whole). Null for any other.
export function rangeBeforeTitle(state) {
  const {selection} = state;
  const {$from, $to} = selection;
  if (!(selection instanceof TextSelection) || $to.parentOffset || $to.parent.type !== expand_title
      || $from.pos >= $to.start()) return null;
  const to = $to.before(-1);
  const whole = !$from.parentOffset && $from.parent.type === expand_title && $from.after(-1) <= to;
  const from = whole ? $from.before(-1) : $from.pos;
  return from < to ? {from, to, whole} : null;
}

// A list of either kind.
export function isList(type) {
  return type === bullet_list || type === ordered_list;
}

export function headingActive(state) {
  return state.selection.$from.parent.type === heading;
}

export function toggleHeading(state, dispatch) {
  if (inTitle(state)) return false;
  if (headingActive(state)) return setBlockType(paragraph)(state, dispatch);
  // A list item or a line of code is never made a heading.
  if (ancestor(state, list_item) || state.selection.$from.parent.type === code_block) return false;
  return setBlockType(heading)(state, dispatch);
}

// A line as Markdown, with the marks of its text, as lines made code show
// them: **bold**, `code`.
function inlineMarkdown(block) {
  let out = '';
  block.forEach(child => {
    if (child.type === schema.nodes.hard_break) out += '\n';
    if (!child.isText) return;
    let text = child.text;
    if (child.marks.some(m => m.type === schema.marks.code)) text = '`' + text + '`';
    if (child.marks.some(m => m.type === schema.marks.strong)) text = '**' + text + '**';
    out += text;
  });
  return out;
}

// The lines of the blocks between from and to as Markdown: headings,
// list items at their levels, to-dos, quotes; code as it is.
function markdownLines(doc, from, to) {
  const lines = [];
  doc.nodesBetween(from, to, (node, pos) => {
    if (!node.isTextblock) return true;
    const $pos = doc.resolve(pos);
    if (node.type === code_block) { lines.push(...node.textContent.split('\n')); return false; }
    let prefix = '';
    let levels = 0;
    for (let d = $pos.depth; d > 0; d--) {
      const anc = $pos.node(d);
      if (isList(anc.type)) levels++;
      if (anc.type === blockquote) prefix = '> ' + prefix;
    }
    const item = $pos.depth > 0 && $pos.parent.type === list_item && $pos.index() === 0 ? $pos.parent : null;
    if (item) {
      const box = item.attrs.checked === null ? '' : item.attrs.checked ? '[x] ' : '[ ] ';
      const numbered = $pos.node(-1).type === ordered_list;
      prefix += '  '.repeat(Math.max(0, levels - 1)) + (numbered ? `${$pos.index(-1) + 1}. ` : '- ') + box;
    } else if (levels) {
      prefix += '  '.repeat(levels);
    }
    if (node.type === heading) prefix += '# ';
    lines.push(prefix + inlineMarkdown(node));
    return false;
  });
  return lines;
}

// The lines from..to selects, without one it only touches, as the next line
// when the selection ends at its very start, or the one before at its end.
function linesSelected(doc, from, to) {
  const $to = doc.resolve(to);
  if ($to.parent.isTextblock && !$to.parentOffset && !doc.resolve(from).sameParent($to)) {
    const before = Selection.findFrom(doc.resolve($to.before()), -1, true);
    if (before && before.to >= from) to = before.to;
  }
  const $from = doc.resolve(from);
  if ($from.parent.isTextblock && $from.parentOffset === $from.parent.content.size && !$from.sameParent(doc.resolve(to))) {
    const after = Selection.findFrom(doc.resolve($from.after()), 1, true);
    if (after && after.from <= to) from = after.from;
  }
  return {from, to};
}

export function toggleCodeBlock(state, dispatch) {
  if (inTitle(state)) return false;
  let {$from, $to, from, to} = state.selection;
  // From an expand's title on, the lines after it: the title stays.
  if ($from.parent.type === expand_title) {
    from = $from.after() + 1;
    if (from > to) return false;
  }
  ({from, to} = linesSelected(state.doc, from, to));
  $from = state.doc.resolve(from);
  $to = state.doc.resolve(to);
  // A block of code made plain again: a line for each of its lines, the
  // Markdown in them kept as text.
  if ($from.parent.type === code_block && $from.sameParent($to)) {
    if (!dispatch) return true;
    const block = $from.parent;
    const lines = block.textContent.split('\n').map(line =>
      paragraph.create(null, line ? schema.text(line) : null));
    const start = $from.before();
    const tr = state.tr.replaceWith(start, start + block.nodeSize, lines);
    tr.setSelection(TextSelection.near(tr.doc.resolve(start + 1)));
    dispatch(tr.scrollIntoView());
    return true;
  }
  // Within one line: that line becomes code.
  if ($from.parent.isTextblock && $from.sameParent($to)) {
    if (from === state.selection.from && to === state.selection.to) return setBlockType(code_block)(state, dispatch);
    if (dispatch) {
      const tr = state.tr.setBlockType(from, to, code_block);
      dispatch(tr.setSelection(TextSelection.near(tr.doc.resolve(tr.mapping.map(to)), -1)).scrollIntoView());
    }
    return true;
  }
  // Lines selected over several blocks become one block of code, a line
  // each, their formats as Markdown. Not over an image, which
  // code cannot hold: it would be lost.
  const range = $from.blockRange($to);
  if (!range) return false;
  let image = false;
  state.doc.nodesBetween(from, to, node => { if (node.type.name === 'image') image = true; return !image; });
  if (image) return false;
  if (!dispatch) return true;
  // Empty lines at either end, as Ctrl+A takes in, stay lines around it.
  let {start, end, startIndex, endIndex} = range;
  const blank = i => range.parent.child(i).type === paragraph && !range.parent.child(i).content.size;
  while (startIndex < endIndex - 1 && blank(startIndex)) start += range.parent.child(startIndex++).nodeSize;
  while (startIndex < endIndex - 1 && blank(endIndex - 1)) end -= range.parent.child(--endIndex).nodeSize;
  const text = markdownLines(state.doc, Math.max(from, start), Math.min(to, end)).join('\n');
  const tr = state.tr.replaceWith(start, end, code_block.create(null, text ? schema.text(text) : null));
  tr.setSelection(TextSelection.create(tr.doc, start + 1 + text.length));
  dispatch(tr.scrollIntoView());
  return true;
}

// The list items the selection is in, as {node, pos}: those at the depth of
// the innermost list holding the selection's start.
function selectedItems(state) {
  const item = ancestor(state, list_item);
  if (!item) return [];
  const {from, to} = state.selection;
  const list = state.doc.resolve(item.pos).parent;
  const listStart = state.doc.resolve(item.pos).start();
  const items = [];
  list.forEach((node, offset) => {
    const pos = listStart + offset;
    if (pos + node.nodeSize > from && pos <= Math.max(to, from)) items.push({node, pos});
  });
  return items;
}

function setChecked(state, dispatch, checked) {
  const items = selectedItems(state);
  if (!items.length) return false;
  if (dispatch) {
    const tr = state.tr;
    for (const {node, pos} of items) tr.setNodeMarkup(pos, null, {...node.attrs, checked});
    dispatch(tr);
  }
  return true;
}

// The list the selected items are in, as {node, pos}.
function listOf(state) {
  const item = ancestor(state, list_item);
  if (!item) return null;
  const $item = state.doc.resolve(item.pos);
  return {node: $item.parent, pos: $item.before()};
}

// A numbered list made a bullet list, or a bullet list numbered: the whole
// list, as in Confluence. A numbered list holds no to-dos.
// A code block made shell commands, which a Run button runs, or no longer.
export function toggleShell(state, dispatch) {
  const block = ancestor(state, code_block);
  if (!block) return false;
  if (dispatch) {
    const language = isShell(block.node) ? null : 'bash';
    dispatch(state.tr.setNodeMarkup(block.pos, null, {...block.node.attrs, language}).scrollIntoView());
  }
  return true;
}

// Run without a terminal, for the block, or with one again.
export function toggleTerminal(state, dispatch) {
  const block = ancestor(state, code_block);
  if (!block || !isShell(block.node)) return false;
  if (dispatch) {
    const terminal = !block.node.attrs.terminal;
    dispatch(state.tr.setNodeMarkup(block.pos, null, {...block.node.attrs, terminal}).scrollIntoView());
  }
  return true;
}

// What Run runs in a code block at pos: the selection, when it is in the
// block, as a line double-clicked; else the whole block.
export function commandsToRun(state, pos) {
  const block = state.doc.nodeAt(pos);
  const {from, to, empty} = state.selection;
  if (!empty && from > pos && to < pos + block.nodeSize) return state.doc.textBetween(from, to);
  return block.textContent;
}

export function setListType(tr, pos, type) {
  const list = tr.doc.nodeAt(pos);
  tr.setNodeMarkup(pos, type);
  if (type === ordered_list) {
    list.forEach((item, offset) => {
      if (item.attrs.checked !== null) tr.setNodeMarkup(pos + 1 + offset, null, {...item.attrs, checked: null});
    });
  }
  return tr;
}

// A bullet list, a checklist, a numbered list: turns the selected lines
// into items of that kind, items of another kind into this one, or items of
// this kind back into lines.
function toggleList(checked, type = bullet_list) {
  return (state, dispatch) => {
    if (inTitle(state)) return false;
    const items = selectedItems(state);
    if (items.length) {
      const list = listOf(state);
      if (list.node.type !== type) {
        if (!dispatch) return true;
        const tr = setListType(state.tr, list.pos, type);
        if (checked !== null) for (const {node, pos} of items) tr.setNodeMarkup(pos, null, {...node.attrs, checked});
        dispatch(tr.scrollIntoView());
        return true;
      }
      const allThis = items.every(({node}) => (node.attrs.checked === null) === (checked === null));
      if (allThis) return liftListItem(list_item)(state, dispatch);
      return setChecked(state, dispatch, checked);
    }
    if (!wrapInList(type)(state)) return false;
    if (!dispatch) return true;
    wrapInList(type)(state, tr => {
      if (checked !== null) {
        const {from, to} = tr.selection;
        tr.doc.nodesBetween(from, to, (node, pos) => {
          if (node.type === list_item) tr.setNodeMarkup(pos, null, {checked});
        });
      }
      dispatch(tr);
    });
    return true;
  };
}
export const toggleBullet = toggleList(null);
export const toggleChecklist = toggleList(false);
export const toggleNumbered = toggleList(null, ordered_list);

export function toggleQuote(state, dispatch) {
  if (inTitle(state)) return false;
  if (ancestor(state, blockquote)) return lift(state, dispatch);
  return wrapIn(blockquote)(state, dispatch);
}

// Check or uncheck the to-dos on the selected lines: all checked when any is
// open, else all unchecked.
export function toggleTodos(state, dispatch) {
  const todos = selectedItems(state).filter(({node}) => node.attrs.checked !== null);
  if (!todos.length) return false;
  const anyOpen = todos.some(({node}) => !node.attrs.checked);
  if (dispatch) {
    const tr = state.tr;
    for (const {node, pos} of todos) tr.setNodeMarkup(pos, null, {...node.attrs, checked: anyOpen});
    dispatch(tr);
  }
  return true;
}

export function setExpandOpen(tr, pos, open) {
  const node = tr.doc.nodeAt(pos);
  tr.setNodeMarkup(pos, null, {...node.attrs, open});
  // Folding is not an edit to undo: the content stays as it was.
  tr.setMeta('addToHistory', false);
  return tr;
}

// Enter, or Ctrl+Enter, on an expand's title folds or opens it, as its
// button does; the cursor stays in the title.
export function toggleExpandAtTitle(state, dispatch) {
  if (state.selection.$from.parent.type !== expand_title) return false;
  const found = ancestor(state, expand);
  if (dispatch) dispatch(setExpandOpen(state.tr, found.pos, !found.node.attrs.open));
  return true;
}

// A divider at the cursor: above the line when the cursor starts it or the
// line is empty, below it when the cursor ends it, else splitting the line
// there. The cursor goes on below it, on a line made when there is none.
export function insertDivider(state, dispatch) {
  if (state.selection.$from.parent.type === code_block || inTitle(state)) return false;
  if (dispatch) {
    const tr = state.tr.deleteSelection();
    const $pos = tr.selection.$from;
    let at;
    if (!$pos.parent.isTextblock) {
      at = $pos.pos;
    } else if ($pos.parentOffset === 0) {
      at = $pos.before();
    } else if ($pos.parentOffset === $pos.parent.content.size) {
      at = $pos.after();
    } else {
      tr.split($pos.pos);
      at = $pos.pos + 1;
    }
    tr.insert(at, horizontal_rule.create());
    const after = at + 1;
    const next = tr.doc.resolve(after).nodeAfter;
    if (!next || !next.isTextblock) tr.insert(after, paragraph.create());
    tr.setSelection(TextSelection.create(tr.doc, after + 1));
    dispatch(tr.scrollIntoView());
  }
  return true;
}

// An expand, holding the selected lines when there are some.
export function insertExpand(state, dispatch) {
  if (inTitle(state)) return false;
  const {$from, $to, empty} = state.selection;
  // Items of a list selected go in as a list of their own, the items before
  // and after them staying in lists around the expand: put in it as they
  // were, they were items outside any list, which showed no bullets.
  const items = !empty && $from.blockRange($to, node => node.type !== list_item);
  if (items && isList(items.parent.type)) {
    if (dispatch) {
      const list = items.parent;
      const parts = [[], [], []];
      list.forEach((item, _, i) => parts[i < items.startIndex ? 0 : i < items.endIndex ? 1 : 2].push(item));
      const make = nodes => list.type.create(list.attrs, nodes);
      const box = expand.create(null, [expand_title.create(), make(parts[1])]);
      const nodes = [...(parts[0].length ? [make(parts[0])] : []), box, ...(parts[2].length ? [make(parts[2])] : [])];
      const at = items.$from.before(items.depth);
      const tr = state.tr.replaceWith(at, at + list.nodeSize, nodes);
      const boxAt = at + (parts[0].length ? nodes[0].nodeSize : 0);
      dispatch(tr.setSelection(TextSelection.create(tr.doc, boxAt + 2)).scrollIntoView());
    }
    return true;
  }
  const range = $from.blockRange($to);
  if (!range) return false;
  if (dispatch) {
    let content;
    if (empty && $from.parent.content.size === 0) {
      content = [paragraph.create()];
    } else if (empty) {
      content = null;
    } else {
      content = [];
      for (let i = range.startIndex; i < range.endIndex; i++) content.push(range.parent.child(i));
    }
    const tr = state.tr;
    if (content) {
      const node = expand.create(null, [expand_title.create(), ...content]);
      tr.replaceWith(range.start, range.end, node);
      tr.setSelection(TextSelection.create(tr.doc, range.start + 2));
    } else {
      const after = $from.after(range.depth + 1);
      const node = expand.create(null, [expand_title.create(), paragraph.create()]);
      tr.insert(after, node);
      tr.setSelection(TextSelection.create(tr.doc, after + 2));
    }
    dispatch(tr.scrollIntoView());
  }
  return true;
}

// A table of cols columns and rows rows, its first row the header: the size
// the table picker offers, which opens on 3 × 3.
export const TABLE_PICK = {cols: 10, rows: 8, startCols: 3, startRows: 3};
export const insertTable = (cols = TABLE_PICK.startCols, rows = TABLE_PICK.startRows) => (state, dispatch) => {
  if (isInTable(state) || inTitle(state)) return false;
  if (dispatch) {
    const row = type => table_row.create(null,
      Array.from({length: cols}, () => type.createAndFill()));
    const node = table.create(null, [row(table_header),
      ...Array.from({length: rows - 1}, () => row(table_cell))]);
    const {$from} = state.selection;
    const tr = state.tr;
    let pos;
    if ($from.parent.content.size === 0 && $from.depth > 0) {
      pos = $from.before();
      tr.replaceWith(pos, $from.after(), node);
    } else {
      pos = $from.after(1);
      tr.insert(pos, node);
    }
    tr.setSelection(TextSelection.near(tr.doc.resolve(pos + 3)));
    dispatch(tr.scrollIntoView());
  }
  return true;
};

// Tab in a table goes to the next cell, adding a row after the last one.
export function nextCellOrRow(state, dispatch, view) {
  if (!isInTable(state)) return false;
  if (goToNextCell(1)(state, dispatch)) return true;
  if (!dispatch) return true;
  addRowAfter(state, dispatch);
  goToNextCell(1)(view.state, view.dispatch);
  return true;
}

// Esc in a table goes on to the line after it, making one at the end.
export function leaveTable(state, dispatch) {
  const found = ancestor(state, table);
  if (!found) return false;
  if (dispatch) {
    const after = found.pos + found.node.nodeSize;
    const tr = state.tr;
    const $after = tr.doc.resolve(after);
    if (!$after.nodeAfter || !$after.nodeAfter.isTextblock) tr.insert(after, paragraph.create());
    tr.setSelection(TextSelection.create(tr.doc, after + 1));
    dispatch(tr.scrollIntoView());
  }
  return true;
}

// An item that starts with a list, with no line of its own: what an item
// deeper than the line above it, as a list's first indented, goes in.
export function isHolder(node) {
  return node.type === list_item && !!node.firstChild && isList(node.firstChild.type);
}

// --- Indenting items one by one -------------------------------------------
// Tab and Shift+Tab move the items the selection is on a level, each by
// itself, as in Confluence: the items under one stay where they are, and
// are moved along only when selected too. A nest of lists is read as its
// items' lines, each with its level, and made again from them, an item
// with no line of its own standing in for one missing above a deeper line.

const MAX_LEVEL = 8;

// The outermost list of the nest the selection is in, when it is all in it.
function outerList(state) {
  const {$from, to} = state.selection;
  let d = -1;
  for (let k = $from.depth; k > 0; k--) if (isList($from.node(k).type)) { d = k; break; }
  if (d < 0) return null;
  while (d - 2 >= 1 && $from.node(d - 1).type === list_item && isList($from.node(d - 2).type)) d -= 2;
  const pos = $from.before(d), node = $from.node(d);
  return to <= pos + node.nodeSize - 1 ? {node, pos} : null;
}

// The lines of the nest at pos: each item's blocks before its lists, its
// level, its list's kind, and where its blocks are. Null for an item with a
// block after a list of its, which lines cannot hold.
function linesOf(list, pos, level = 0, out = []) {
  let p = pos + 1;
  for (let i = 0; i < list.childCount; i++) {
    const item = list.child(i);
    const blocks = [];
    let q = p + 1, inLists = false;
    const lists = [];
    for (let j = 0; j < item.childCount; j++) {
      const child = item.child(j);
      if (isList(child.type)) { inLists = true; lists.push([child, q]); }
      else if (inLists) return null;
      else blocks.push(child);
      q += child.nodeSize;
    }
    if (blocks.length) {
      const size = blocks.reduce((n, b) => n + b.nodeSize, 0);
      out.push({level, type: list.type, attrs: item.attrs, blocks, start: p + 1, end: p + 1 + size});
    }
    for (const [child, at] of lists) if (!linesOf(child, at, level + 1, out)) return null;
    p += item.nodeSize;
  }
  return out;
}

// Lists made from lines from i on at level and deeper: [lists, next i].
function listsOf(lines, i, level) {
  const lists = [];
  let cur = null;
  while (i < lines.length && lines[i].level >= level) {
    const line = lines[i];
    let item, type;
    if (line.level === level) {
      const [inner, next] = listsOf(lines, i + 1, level + 1);
      item = list_item.create(line.attrs, [...line.blocks, ...inner]);
      type = line.type;
      i = next;
    } else {
      const [inner, next] = listsOf(lines, i, level + 1);
      item = list_item.create(null, inner);
      type = cur ? cur.type : inner[0].type;
      i = next;
    }
    if (cur && cur.type === type) cur.items.push(item);
    else lists.push(cur = {type, items: [item]});
  }
  return [lists.map(l => l.type.create(null, l.items)), i];
}

// The blocks lines make, a line out of the list (level -1) as its blocks:
// the nodes, and where each line's first block starts, from base.
function blocksOf(lines, base) {
  const nodes = [];
  for (let i = 0; i < lines.length;) {
    if (lines[i].level < 0) { nodes.push(...lines[i].blocks); i++; continue; }
    let j = i;
    while (j < lines.length && lines[j].level >= 0) j++;
    nodes.push(...listsOf(lines.slice(i, j), 0, 0)[0]);
    i = j;
  }
  const starts = [];
  let p = base;
  const walk = (list, pos) => {
    let q = pos + 1;
    list.forEach(item => {
      let r = q + 1, own = true;
      item.forEach(child => {
        if (isList(child.type)) walk(child, r);
        else if (own) { starts.push(r); own = false; }
        r += child.nodeSize;
      });
      q += item.nodeSize;
    });
  };
  let left = 0;   // blocks still to pass of a line out of the list
  for (const node of nodes) {
    if (left) left--;
    else if (isList(node.type)) walk(node, p);
    else {
      starts.push(p);
      left = lines[starts.length - 1].blocks.length - 1;
    }
    p += node.nodeSize;
  }
  return {nodes, starts};
}

// The selected items a level in (by 1) or out (by -1). In: under the line
// above, or, for a list's first, which has none above to go under, under an
// item with no line of its own (deepFirst), up to MAX_LEVEL. Out: a top item
// leaves the list (leave).
function moveItems(by, {deepFirst = true, leave = true} = {}) {
  return (state, dispatch) => {
    const outer = outerList(state);
    if (!outer) return null;
    const lines = linesOf(outer.node, outer.pos);
    if (!lines) return null;
    const {from, to, anchor, head} = state.selection;
    let moved = false;
    lines.forEach((line, k) => {
      line.old = line.level;
      if (!(line.start <= to && line.end >= from)) return;
      const level = line.level + by;
      // The line above as it was: a line under a shallower one, or none, is
      // its list's first.
      const above = k ? lines[k - 1].old : null;
      const first = above === null || above < line.old;
      if (by > 0 && (level > MAX_LEVEL || (first ? !deepFirst : level > lines[k - 1].level + 1))) return;
      if (by < 0 && level < 0 && !leave) return;
      line.level = level;
      moved = true;
    });
    if (!moved) return false;
    if (dispatch) {
      const {nodes, starts} = blocksOf(lines, outer.pos);
      const tr = state.tr.replaceWith(outer.pos, outer.pos + outer.node.nodeSize, nodes);
      const map = pos => {
        const k = lines.findIndex(l => l.start <= pos && pos <= l.end);
        return k < 0 ? null : starts[k] + (pos - lines[k].start);
      };
      const a = map(anchor), h = map(head);
      try {
        tr.setSelection(a !== null && h !== null ? TextSelection.create(tr.doc, a, h)
          : Selection.near(tr.doc.resolve(Math.min(outer.pos + 1, tr.doc.content.size))));
      } catch (_e) { /* the selection as mapped */ }
      dispatch(tr.scrollIntoView());
    }
    return true;
  };
}

// Tab and Shift+Tab on items; where the items cannot be read as lines, as
// one with a block after a list of its, the items go with what is under
// them.
// Moving items is a step of its own for Ctrl+Z: right after typing, Ctrl+Z
// took the typing back with it.
const apart = dispatch => dispatch && (tr => dispatch(closeHistory(tr)));

export function indentItem(state, dispatch) {
  dispatch = apart(dispatch);
  const done = moveItems(1)(state, dispatch);
  return done === null ? sinkListItem(list_item)(state, dispatch) : done;
}

export function outdentItem(state, dispatch) {
  dispatch = apart(dispatch);
  const done = moveItems(-1)(state, dispatch);
  return done === null ? liftListItem(list_item)(state, dispatch) : done;
}

// In a table, Tab and Shift+Tab indent and outdent a list item in a cell;
// on a first item, which cannot go in, or a top one, which cannot go
// out, they go on to the next or the cell before.
function itemInCell(state) {
  const {$from} = state.selection;
  let item = -1;
  for (let d = $from.depth; d > 0; d--) {
    const type = $from.node(d).type;
    if (type === list_item && item < 0) item = d;
    if (type === table_cell || type === table_header) return item > 0 ? {depth: item, cell: d} : null;
  }
  return null;
}

export function indentItemInCell(state, dispatch) {
  dispatch = apart(dispatch);
  if (!itemInCell(state)) return false;
  const done = moveItems(1, {deepFirst: false})(state, dispatch);
  return done === null ? sinkListItem(list_item)(state, dispatch) : done;
}

export function outdentItemInCell(state, dispatch) {
  dispatch = apart(dispatch);
  const found = itemInCell(state);
  // Only a nested item: a top one's list is the cell's own.
  if (!found || found.depth - 2 <= found.cell) return false;
  const done = moveItems(-1, {leave: false})(state, dispatch);
  return done === null ? liftListItem(list_item)(state, dispatch) : done;
}

// --- Tab and Shift+Tab on lines of text and code ----------------------------
// Where no item is moved, Tab puts a tab at the cursor, and Shift+Tab takes
// one level of indent off the start of the line. A line is a text block, or
// a line of a code block. With a selection, each line it reaches is moved,
// and the selection stays on the same text, however many lines; the lines
// are not replaced by a tab. A selection that ends at the very start of a
// line, as Shift+Down ends one, holds none of that line. Tab leaves empty
// lines empty. Nothing happens, and Tab does not move on to another
// control, where there is no line to move: in an expand's title, on a
// divider, or over items.

const TAB_WIDTH = 4;

// How much of a line's start one Shift+Tab takes off: a tab, or spaces up to
// a tab's width, a tab after some of them ending it as a tab stop does.
function outdentWidth(text) {
  let n = 0;
  while (n < text.length && n < TAB_WIDTH) {
    if (text[n] === ' ') n++;
    else { if (text[n] === '\t') n++; break; }
  }
  return n;
}

// The lines of a text block, each with where its text starts: those of a
// code block's text, or one. An image counts as one character, as in the
// block's positions.
function linesIn(node, pos) {
  const text = node.textBetween(0, node.content.size, '', '\ufffc');
  const lines = [];
  let at = pos + 1;
  for (const line of node.type === code_block ? text.split('\n') : [text]) {
    lines.push({start: at, text: line});
    at += line.length + 1;
  }
  return lines;
}

function shiftLines(by, state, dispatch) {
  const {selection, doc} = state;
  if (selection.ranges.length > 1) return true;
  const {from, to, $from, anchor, head} = selection;
  const inCode = $from.parent.type === code_block && $from.sameParent(selection.$to);

  // The text blocks to move lines of. Over items, and in a title, there are
  // none; a table's cells are left alone by a selection over them.
  const blocks = [];
  let blocked = false;
  const holders = $pos => {
    const found = {item: false, cell: false};
    for (let d = $pos.depth; d > 0; d--) {
      const type = $pos.node(d).type;
      if (type === list_item) found.item = true;
      else if (type === table_cell || type === table_header) found.cell = true;
    }
    return found;
  };
  if (inCode) {
    blocks.push([$from.parent, $from.before()]);
  } else if (selection.empty) {
    const {item, cell} = holders($from);
    if ($from.parent.isTextblock && $from.parent.type !== expand_title && !item && !cell) {
      blocks.push([$from.parent, $from.before()]);
    }
  } else {
    doc.nodesBetween(from, to, (node, pos) => {
      if (!node.isTextblock) return true;
      const {item, cell} = holders(doc.resolve(pos));
      if (item) blocked = true;
      else if (!cell && node.type !== expand_title) blocks.push([node, pos]);
      return false;
    });
  }
  if (blocked || !blocks.length) return true;

  // A tab at the cursor, over no selection.
  if (by > 0 && selection.empty) {
    if (dispatch) dispatch(state.tr.insertText('\t').scrollIntoView());
    return true;
  }

  const ops = [];
  for (const [node, pos] of blocks) {
    for (const line of linesIn(node, pos)) {
      const end = line.start + line.text.length;
      if (end < from || line.start > to || (from < to && line.start === to)) continue;
      if (by > 0) {
        if (line.text) ops.push([line.start, line.start]);
      } else {
        const width = outdentWidth(line.text);
        if (width) ops.push([line.start, line.start + width]);
      }
    }
  }
  if (!ops.length || !dispatch) return true;

  // A step of its own for Ctrl+Z, apart from what was typed just before.
  const tr = closeHistory(state.tr);
  for (let i = ops.length - 1; i >= 0; i--) {
    const [a, b] = ops[i];
    if (by > 0) tr.insert(a, schema.text('\t'));
    else tr.delete(a, b);
  }
  if (selection instanceof TextSelection && !selection.empty) {
    // The first end of the selection stays before a tab put at its line's
    // start, so the tab is in what is selected.
    const low = anchor <= head;
    tr.setSelection(TextSelection.create(tr.doc, tr.mapping.map(anchor, low ? -1 : 1),
      tr.mapping.map(head, low ? 1 : -1)));
  }
  dispatch(tr.scrollIntoView());
  return true;
}

// In a code block, in a table cell too: Tab is indentation there, and
// leaves it only by what Esc and the arrows do.
export const indentCode = by => (state, dispatch) => {
  const {$from, $to} = state.selection;
  if ($from.parent.type !== code_block || !$from.sameParent($to)) return false;
  return shiftLines(by, state, dispatch);
};

// On the lines of anything else, after the commands on items and cells.
export const indentText = by => (state, dispatch) => shiftLines(by, state, dispatch);

// Backspace at the start of the line after a list joins the line to its
// last item's text, as in Confluence. ProseMirror's own made the line an
// item again, which the next Backspace took back out, and so on: an empty
// last item came and went while Backspace was held.
export function backspaceAfterList(state, dispatch) {
  const {$cursor} = state.selection;
  if (!$cursor || $cursor.parentOffset || $cursor.depth < 1 || $cursor.parent.type !== paragraph) return false;
  const start = $cursor.before();
  const before = state.doc.resolve(start).nodeBefore;
  if (!before || !isList(before.type)) return false;
  const target = Selection.findFrom(state.doc.resolve(start), -1, true);
  if (!target) return false;
  if (dispatch) {
    const at = target.from;
    const tr = state.tr.delete(start, $cursor.after());
    tr.insert(at, $cursor.parent.content);
    tr.setSelection(TextSelection.create(tr.doc, at));
    dispatch(tr.scrollIntoView());
  }
  return true;
}

// Backspace at the start of the line after a table goes into its last cell,
// taking the line away when it is empty; the default selected
// the whole table, and typing then emptied every cell.
export function backspaceAfterTable(state, dispatch) {
  const {$cursor} = state.selection;
  if (!$cursor || $cursor.parentOffset || $cursor.depth < 1) return false;
  const before = state.doc.resolve($cursor.before()).nodeBefore;
  if (!before || before.type !== table) return false;
  if (dispatch) {
    const tr = state.tr;
    const line = $cursor.before();
    if (!$cursor.parent.content.size) tr.delete(line, $cursor.after());
    tr.setSelection(Selection.findFrom(tr.doc.resolve(line - 1), -1, true) || tr.selection);
    dispatch(tr.scrollIntoView());
  }
  return true;
}


// Backspace at the start of an empty code block makes it an empty line;
// the default took it away and selected what was before it,
// a divider or an expand's title, which then had no text cursor and was
// replaced by what was typed.
export function backspaceInEmptyCode(state, dispatch) {
  const {$cursor} = state.selection;
  if (!$cursor || $cursor.parent.type !== code_block || $cursor.parent.content.size) return false;
  if (dispatch) dispatch(state.tr.setBlockType($cursor.pos, $cursor.pos, paragraph).scrollIntoView());
  return true;
}

// Backspace at the start of an expand's first line goes to the end of its
// title, taking the line away when it is empty and not the only one; the
// default selected the title, and on an empty expand Backspace then went
// back and forth between the title and the line.
export function backspaceAtExpandStart(state, dispatch) {
  const {$cursor} = state.selection;
  if (!$cursor || $cursor.parentOffset || $cursor.depth < 2) return false;
  const box = $cursor.node(-1);
  if (box.type !== expand || $cursor.index(-1) !== 1) return false;
  if (dispatch) {
    const tr = state.tr;
    if (!$cursor.parent.content.size && box.childCount > 2) tr.delete($cursor.before(), $cursor.after());
    const titleEnd = $cursor.start(-1) + box.child(0).nodeSize - 1;
    dispatch(tr.setSelection(TextSelection.create(tr.doc, titleEnd)).scrollIntoView());
  }
  return true;
}

// Delete code block and Delete expand, in the right-click menu as Delete
// table is: the block goes with all it holds, and the text cursor goes to
// the line after it, or before it at the end. Where a block must stay, as
// in a table's cell or an expand, an empty line takes its place.
export function deleteBlock(type) {
  return (state, dispatch) => {
    const found = ancestor(state, type);
    if (!found) return false;
    if (dispatch) {
      const $pos = state.doc.resolve(found.pos);
      const end = found.pos + found.node.nodeSize;
      const tr = state.tr;
      if ($pos.parent.canReplace($pos.index(), $pos.index() + 1)) {
        tr.delete(found.pos, end);
        const $at = tr.doc.resolve(found.pos);
        tr.setSelection(Selection.findFrom($at, 1, true) || Selection.findFrom($at, -1, true) || tr.selection);
      } else {
        tr.replaceWith(found.pos, end, paragraph.create());
        tr.setSelection(TextSelection.create(tr.doc, found.pos + 1));
      }
      dispatch(tr.scrollIntoView());
    }
    return true;
  };
}


// Shift+Enter: a line break inside the line, as in Confluence. In a list item
// what follows stays in the item, with no bullet, number, or box of its own.
// A heading, a title, and code keep the key as it was.
export function lineBreak(state, dispatch) {
  if (state.selection.$from.parent.type !== paragraph) return false;
  if (dispatch) dispatch(state.tr.replaceSelectionWith(schema.nodes.hard_break.create()).scrollIntoView());
  return true;
}

// Enter in a list: a new item of the same kind, an open to-do after a done
// one. An empty item ends the list (splitListItem lifts it).
export function splitItem(state, dispatch) {
  const item = ancestor(state, list_item);
  if (!item) return false;
  // An empty last item in an item with no line of its own goes out a level,
  // as an empty nested item does.
  const {$cursor} = state.selection;
  if ($cursor && !$cursor.parent.content.size && $cursor.parent === item.node.firstChild) {
    const $item = state.doc.resolve(item.pos);
    if ($item.index() === $item.parent.childCount - 1 && $item.depth >= 2
        && isHolder($item.node(-1)) && $item.index(-1) === 0) return outdentItem(state, dispatch);
  }
  return splitListItem(list_item, item.node.attrs.checked === null ? null : {checked: false})(state, dispatch);
}

// Backspace at the start of an item outdents it, or ends the list at its top.
// Delete at the end of an item's line joins the next item's line to it, as
// in Confluence, and what that item held after its line (a nested
// list) comes along; the default made it a second paragraph of the item.
export function deleteInItem(state, dispatch) {
  const {$cursor} = state.selection;
  if (!$cursor || $cursor.parentOffset !== $cursor.parent.content.size) return false;
  const d = $cursor.depth - 1;
  if (d < 1 || $cursor.node(d).type !== list_item || $cursor.index(d) !== $cursor.node(d).childCount - 1) return false;
  let itemEnd = $cursor.after(d);
  let next = state.doc.nodeAt(itemEnd);
  // The last item in an item with no line of its own: the item after that.
  if (!next && d >= 3 && $cursor.index(d - 1) === $cursor.node(d - 1).childCount - 1
      && isHolder($cursor.node(d - 2)) && $cursor.node(d - 2).childCount === 1) {
    itemEnd = $cursor.after(d - 2);
    next = state.doc.nodeAt(itemEnd);
  }
  if (!next || next.type !== list_item || next.firstChild.type !== paragraph) return false;
  if (dispatch) {
    const rest = next.content.cut(next.firstChild.nodeSize);
    const tr = state.tr.delete(itemEnd, itemEnd + next.nodeSize);
    tr.insert($cursor.pos, next.firstChild.content);
    if (rest.size) tr.insert(tr.mapping.map($cursor.after(d) - 1, -1), rest);
    tr.setSelection(TextSelection.create(tr.doc, $cursor.pos));
    dispatch(tr.scrollIntoView());
  }
  return true;
}

// Backspace at the start of an item: with an item above it, it joins the
// line above, as in Confluence, so a list stays one list and its numbers
// close up; the first item of a list loses its marker, or a nested one
// moves out a level.
export function backspaceInItem(state, dispatch) {
  const {$cursor} = state.selection;
  if (!$cursor || $cursor.parentOffset > 0) return false;
  const item = ancestor(state, list_item);
  if (!item || $cursor.index(item.depth) !== 0) return false;
  return joinItemUp(state, dispatch, item) || outdentItem(state, dispatch);
}

// The item's first line joined to the end of the line above, in the item
// before it, down its nested items; what else the item holds goes along.
function joinItemUp(state, dispatch, item) {
  const {$cursor} = state.selection;
  if ($cursor.depth !== item.depth + 1 || $cursor.parent.type !== paragraph) return false;
  if (state.doc.resolve(item.pos).index() === 0) return false;
  const above = Selection.findFrom(state.doc.resolve(item.pos), -1, true);
  if (!above || !above.empty || above.$from.parent.type !== paragraph) return false;
  if (dispatch) {
    const at = above.from;
    const end = item.pos + item.node.nodeSize;
    const rest = item.node.content.cut($cursor.parent.nodeSize);
    const tr = state.tr.delete(item.pos, end);
    tr.insert(at, $cursor.parent.content);
    if (rest.size) {
      // At the end of the item before; a nested list of the same kind as
      // one ending it goes on in it.
      const into = tr.mapping.map(item.pos - 1);
      tr.insert(into, rest);
      const $join = tr.doc.resolve(into);
      if ($join.nodeBefore && $join.nodeAfter && isList($join.nodeBefore.type)
          && $join.nodeBefore.type === $join.nodeAfter.type) tr.join(into);
    }
    tr.setSelection(TextSelection.create(tr.doc, at));
    dispatch(tr.scrollIntoView());
  }
  return true;
}

