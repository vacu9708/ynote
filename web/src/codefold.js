// A code block collapsed: its title alone shows, with Run and Copy, as a
// build command that is run, not read. Its text, unseen, is never where
// the caret is nor changed by keys around it: the caret goes over it,
// a selection's end takes it whole, and Backspace after it or Delete
// before it select it first. Find opens it to show a match (find.js).
import {Plugin, Selection, TextSelection, NodeSelection} from 'prosemirror-state';
import {schema} from './schema.js';

const isCollapsed = node => node.type === schema.nodes.code_block && node.attrs.collapsed;

// Collapsing or expanding is not an edit to undo, as folding an expand.
export function setCollapsed(tr, pos, collapsed) {
  return tr.setNodeAttribute(pos, 'collapsed', collapsed).setMeta('addToHistory', false);
}

// The collapsed code block pos is in, as {pos, node}, or null.
export function collapsedAround(doc, pos) {
  const $pos = doc.resolve(pos);
  for (let d = $pos.depth; d > 0; d--) {
    if (isCollapsed($pos.node(d))) return {pos: $pos.before(d), node: $pos.node(d)};
  }
  return null;
}

// A place for the caret outside a block, after it (dir 1) or before it,
// else on the other side.
function besideBlock(doc, block, dir) {
  const after = block.pos + block.node.nodeSize;
  const forward = Selection.findFrom(doc.resolve(after), 1, true);
  const back = Selection.findFrom(doc.resolve(block.pos), -1, true);
  return (dir > 0 ? forward || back : back || forward) || NodeSelection.create(doc, block.pos);
}

// A caret in a collapsed block goes on the way it was going, else after
// it; a selection's end in one goes outward, so the block is selected
// whole.
function outOfCollapsed(trs, old, state) {
  const sel = state.selection;
  if (!(sel instanceof TextSelection) || !trs.some(tr => tr.selectionSet || tr.docChanged)) return null;
  const {doc} = state;
  const a = collapsedAround(doc, sel.anchor), h = collapsedAround(doc, sel.head);
  if (!a && !h) return null;
  if (sel.empty) {
    const was = trs.some(tr => tr.docChanged) ? null : old.selection.head;
    const dir = was !== null && was > sel.head ? -1 : 1;
    return state.tr.setSelection(besideBlock(doc, h, dir));
  }
  const forward = sel.head > sel.anchor;
  const anchor = a ? (forward ? a.pos : a.pos + a.node.nodeSize) : sel.anchor;
  const head = h ? (forward ? h.pos + h.node.nodeSize : h.pos) : sel.head;
  const near = (pos, dir) => Selection.findFrom(doc.resolve(pos), dir, true);
  const $anchor = near(anchor, forward ? -1 : 1), $head = near(head, forward ? 1 : -1);
  if (!$anchor || !$head) return state.tr.setSelection(NodeSelection.create(doc, (h || a).pos));
  return state.tr.setSelection(TextSelection.create(doc, $anchor.anchor, $head.head));
}

// The collapsed block right before the caret's line (dir -1) or right
// after it, as {pos, node}, or null.
function collapsedBeside($cursor, dir) {
  let d = $cursor.depth;
  const outer = k => (dir < 0 ? $cursor.index(k) === 0 : $cursor.index(k) === $cursor.node(k).childCount - 1);
  while (d > 1 && outer(d - 1)) d--;
  const edge = dir < 0 ? $cursor.before(d) : $cursor.after(d);
  const $edge = $cursor.doc.resolve(edge);
  const node = dir < 0 ? $edge.nodeBefore : $edge.nodeAfter;
  if (!node || !isCollapsed(node)) return null;
  return {pos: dir < 0 ? edge - node.nodeSize : edge, node};
}

// Backspace at the start of the line right after a collapsed block (dir
// -1), or Delete at the end of the line right before one, selects it, so
// the next takes it away: its text, unseen, never joins the line.
export const selectCollapsed = dir => (state, dispatch) => {
  const {$cursor} = state.selection;
  if (!$cursor) return false;
  if (dir < 0 ? $cursor.parentOffset : $cursor.parentOffset < $cursor.parent.content.size) return false;
  const block = collapsedBeside($cursor, dir);
  if (!block) return false;
  if (dispatch) dispatch(state.tr.setSelection(NodeSelection.create(state.doc, block.pos)).scrollIntoView());
  return true;
};

// Left, Right, Up, or Down out of a line, next to a collapsed block: over
// it, to the line past it, as over one line.
export const overCollapsed = (dir, key) => (state, dispatch, view) => {
  const {$cursor} = state.selection;
  if (!$cursor || !view || !view.endOfTextblock(key)) return false;
  const block = collapsedBeside($cursor, dir);
  if (!block) return false;
  if (dispatch) dispatch(state.tr.setSelection(besideBlock(state.doc, block, dir)).scrollIntoView());
  return true;
};

export const codeFoldPlugin = new Plugin({
  appendTransaction(trs, old, state) { return outOfCollapsed(trs, old, state); },
});
