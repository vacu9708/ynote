// A code block collapsed: its title alone shows, with Run and Copy, as a
// build command that is run, not read. Its text, unseen, is never where
// the caret is nor changed by keys around it: the caret goes over it,
// a selection's end takes it whole, and Backspace after it or Delete
// before it select it first. Find opens it to show a match (find.js).
import {Plugin, Selection, TextSelection, NodeSelection} from 'prosemirror-state';
import {schema} from './schema.js';

export const isCollapsed = node => node.type === schema.nodes.code_block && node.attrs.collapsed;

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
  // The nearest place for the end on the way out, past the block: the
  // edge of the line next to it, as at the end of a line. Next to anything
  // else, another collapsed block, code, a divider, a table, an expand, or
  // the note's edge, the end stays at the block's edge: going on to the
  // nearest text took in what was between, as the next collapsed block
  // whole, and what was typed then joined code or a cell to a line.
  const line = node => node.type === schema.nodes.paragraph || node.type === schema.nodes.heading;
  const near = (pos, dir) => {
    const $pos = doc.resolve(pos);
    const next = dir > 0 ? $pos.nodeAfter : $pos.nodeBefore;
    if (next ? !line(next) : !$pos.depth) return pos;
    const found = Selection.findFrom($pos, dir, true);
    return found ? found.head : null;
  };
  const outAnchor = near(anchor, forward ? -1 : 1), outHead = near(head, forward ? 1 : -1);
  if (outAnchor === null || outHead === null) return state.tr.setSelection(NodeSelection.create(doc, (h || a).pos));
  return state.tr.setSelection(TextSelection.create(doc, outAnchor, outHead));
}

// The collapsed block right before the caret's line (dir -1) or right
// after it, as {pos, node}, or null.
export function collapsedBeside($cursor, dir) {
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
// the next takes it away: its text, unseen, never joins the line. An
// empty line, with nothing to join, goes too, as after a divider or an
// image: so a line made between two collapsed blocks is taken away as it
// was made, and a Backspace held goes on up the note.
export const selectCollapsed = dir => (state, dispatch) => {
  const {$cursor} = state.selection;
  if (!$cursor) return false;
  if (dir < 0 ? $cursor.parentOffset : $cursor.parentOffset < $cursor.parent.content.size) return false;
  const block = collapsedBeside($cursor, dir);
  if (!block) return false;
  const line = $cursor.parent, d = $cursor.depth;
  if (line.type === schema.nodes.paragraph && !line.content.size
      && $cursor.node(d - 1).canReplace($cursor.index(d - 1), $cursor.indexAfter(d - 1))) {
    if (dispatch) {
      const tr = state.tr.delete($cursor.before(d), $cursor.after(d));
      dispatch(tr.setSelection(NodeSelection.create(tr.doc, tr.mapping.map(block.pos, -1))).scrollIntoView());
    }
    return true;
  }
  if (dispatch) dispatch(state.tr.setSelection(NodeSelection.create(state.doc, block.pos)).scrollIntoView());
  return true;
};

// A code block's head, its chevron and title, is not text. A drag over it
// had the browser end the selection before the block, going down, or fold
// the whole selection into the head, going up, where the note lost the
// caret and what was typed went nowhere. Over the head the drag is the
// note's: it ends at the block's code, at its start, so an open block's
// code is selected from there and a collapsed block is taken whole
// (outOfCollapsed()), going down or up. A press on the head off its
// chevron and title leaves the caret where it was, for the same reason
// (CodeBlockView in views.js). A drag from the text is over the head
// on its title, its chevron, and a collapsed block's Run and Copy too,
// where it ends most: there it had stayed where it was before. A press
// that began on the chevron, or on Run or Copy, is no drag of text: it
// only presses a button, and moved a little it had selected from the
// caret, wherever that was, to the block's code.
function headAt(view, target, whole = false) {
  const part = target && target.closest && target.closest(whole ? '.code-head, .code-block.collapsed > .code-tools' : '.code-head');
  if (!part || !view.dom.contains(part) || (!whole && target.closest('input, .code-fold'))) return null;
  return part.parentElement.querySelector(':scope > .code-head');
}

function dragOverHead(view, event) {
  if (!(event.buttons & 1) || !view.hasFocus()) return;
  const head = headAt(view, event.target, true);
  if (!head) return;
  event.preventDefault();
  const code = head.parentElement.querySelector('pre');
  if (!code) return;
  const start = view.posAtDOM(code, 0);
  // Where the drag started, from the browser: the note may not have read
  // it yet, on a quick drag.
  const dom = view.dom.ownerDocument.getSelection();
  const from = dom.anchorNode && view.dom.contains(dom.anchorNode) && !headAt(view, dom.anchorNode.nodeType === 1
    ? dom.anchorNode : dom.anchorNode.parentElement) ? view.posAtDOM(dom.anchorNode, dom.anchorOffset) : null;
  const anchor = from === null ? view.state.selection.anchor : from;
  if (view.state.selection.anchor === anchor && view.state.selection.head === start) return;
  view.dispatch(view.state.tr.setSelection(TextSelection.create(view.state.doc, anchor, start)));
}

// A click on a line while a collapsed block is selected puts the caret
// there: the browser, its caret already where the click was, past the end of
// a line, as the block's selection drew it, kept the selection, so the next
// key replaced the block, and no caret blinked.
function clickAwayFromSelected(view, pos, event) {
  const sel = view.state.selection;
  if (!(sel instanceof NodeSelection) || !isCollapsed(sel.node)) return false;
  if (event.target.closest && event.target.closest('.code-block')) return false;
  if (!view.state.doc.resolve(pos).parent.inlineContent) return false;
  view.dispatch(view.state.tr.setSelection(TextSelection.create(view.state.doc, pos)));
  return true;
}

export const codeFoldPlugin = new Plugin({
  props: {handleClick: clickAwayFromSelected},
  appendTransaction(trs, old, state) { return outOfCollapsed(trs, old, state); },
  view(view) {
    // On the document, not the editor: the head stops the editor's own
    // events (CodeBlockView.stopEvent()).
    const doc = view.dom.ownerDocument;
    let pressedButton = false;
    const move = event => { if (!pressedButton) dragOverHead(view, event); };
    const down = event => {
      const target = event.target;
      pressedButton = event.button === 0 && !!target.closest && view.dom.contains(target)
        && !!target.closest('.code-fold, .code-tools');
    };
    const up = () => { pressedButton = false; };
    doc.addEventListener('mousemove', move, true);
    doc.addEventListener('mousedown', down, true);
    doc.addEventListener('mouseup', up, true);
    return {destroy: () => {
      doc.removeEventListener('mousemove', move, true);
      doc.removeEventListener('mousedown', down, true);
      doc.removeEventListener('mouseup', up, true);
    }};
  },
});
