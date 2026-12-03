// Inline code's edges, as in Slack: at each end of it the caret has two
// places, in the code and out of it, and what is typed goes where the caret
// is drawn. Out of it at first, as text typed right after a command is
// usually words about it; Left at its end, or Right at its start, goes in,
// and the other way out again, the caret staying where it is in the text.
// Left or Right onto an end from in the code, typing on, or Backspace there,
// stays in it, and so does a click on the code's box at an end.
//
// What is typed takes the marks ProseMirror gives the caret, or those
// stored for it: out of the code they are stored without it, and in it at
// its start with it. Korean composed takes the marks of the letter it
// replaces after its first, which hold the code only as the mark is
// inclusive (schema.js).
import {Plugin, PluginKey, TextSelection} from 'prosemirror-state';
import {Decoration, DecorationSet} from 'prosemirror-view';
import {schema} from './schema.js';

const {code, link} = schema.marks;
const key = new PluginKey('codeEdges');

const hasCode = node => !!(node && code.isInSet(node.marks));

// The inline code the caret ($pos) is at an end of, as {node, end, chip}:
// end when the code is before it, chip when the code is a link's, which
// the caret is never in (links.js); or null.
function codeEdge($pos) {
  if (!$pos || $pos.textOffset || $pos.parent.type.spec.code) return null;
  const before = $pos.nodeBefore, after = $pos.nodeAfter;
  let node, end;
  if (hasCode(before) && !hasCode(after)) [node, end] = [before, true];
  else if (hasCode(after) && !hasCode(before)) [node, end] = [after, false];
  else return null;
  return {node, end, chip: !!link.isInSet(node.marks)};
}

const isInside = state => key.getState(state).inside;

// Whether the caret is in inline code: in its text, or at an end, in it.
function inCode(state) {
  const {$cursor} = state.selection;
  if (!$cursor) return false;
  if (codeEdge($cursor)) return isInside(state);
  return !!$cursor.textOffset && hasCode($cursor.nodeAfter);
}

// The view, to tell a composition: nothing here changes the marks under
// one, as a change redraws what is being composed.
let shown = null;

// Whether the caret is in the code at its end after tr.
function insideAfter(tr, inside, old, state) {
  const meta = tr.getMeta(key);
  if (typeof meta === 'boolean') return meta;
  if (meta !== undefined) return inside;
  // A composition, whose letters are selected as it goes, stays where it
  // started.
  if (shown && shown.composing) return inside;
  const edge = codeEdge(state.selection.$cursor);
  if (!edge || edge.chip) return false;
  // Typed at it, or taken from it, from in the code: in it still.
  if (tr.docChanged) return inCode(old);
  if (tr.selectionSet) return false;
  // Marks stored there, as by Ctrl+E: in it when they hold the code.
  if (tr.storedMarksSet) return !!code.isInSet(state.storedMarks || state.selection.$cursor.marks());
  return inside;
}

function arrow(view, dir) {
  const {state} = view;
  const {$cursor} = state.selection;
  if (!$cursor) return false;
  const edge = codeEdge($cursor);
  if (edge && !edge.chip) {
    const into = edge.end ? -1 : 1;
    const inside = isInside(state);
    if ((dir === into && !inside) || (dir === -into && inside)) {
      view.dispatch(state.tr.setMeta(key, !inside));
      return true;
    }
  }
  // Onto an end of the code from in it: in it still.
  const target = $cursor.pos + dir;
  if (!$cursor.textOffset || target < $cursor.start() || target > $cursor.end()) return false;
  if (!hasCode($cursor.nodeAfter)) return false;
  const to = codeEdge(state.doc.resolve(target));
  if (!to || to.chip || to.end !== dir > 0) return false;
  view.dispatch(state.tr.setSelection(TextSelection.create(state.doc, target)).setMeta(key, true).scrollIntoView());
  return true;
}

// The caret's place out of the code at each of its ends, an empty image, as
// beside a link (links.js): the browser draws a caret by the code's text in
// its box, and one by the image out of it.
function caretPlace() {
  const img = document.createElement('img');
  img.className = 'caret-place';
  img.src = 'data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7';
  img.alt = '';
  img.setAttribute('aria-hidden', 'true');
  return img;
}

const none = DecorationSet.empty;

// The place at the end of the code the caret is at: only there, as an image
// is a character to the accessibility tree's offsets.
function caretPlaceAt(state) {
  const {$cursor} = state.selection;
  const edge = codeEdge($cursor);
  if (!edge || edge.chip) return none;
  return DecorationSet.create(state.doc, [Decoration.widget($cursor.pos, caretPlace,
    {side: edge.end ? 1 : -1, marks: [], raw: true, key: 'code-place'})]);
}

// The inline code element a DOM point is in, or null.
function codeElement(view, node) {
  const element = node && (node.nodeType === 1 ? node : node.parentElement);
  const found = element && element.closest('code');
  return found && view.dom.contains(found) && !found.closest('pre') ? found : null;
}

// WebKit's End, on a line that ends with a caret's place, puts the caret
// after the line's closing break, where none is drawn: before the break.
function beforeBreak(view) {
  const sel = view.dom.ownerDocument.getSelection();
  if (!sel.isCollapsed || !sel.anchorNode || sel.anchorNode.nodeType !== 1 || !sel.anchorOffset) return;
  const before = sel.anchorNode.childNodes[sel.anchorOffset - 1];
  if (before && before.nodeName === 'BR' && before.classList.contains('ProseMirror-trailingBreak')
      && view.dom.contains(before)) {
    sel.collapse(sel.anchorNode, sel.anchorOffset - 1);
  }
}

// The browser's caret in the code or out of it, as what is typed goes.
function drawCaret(view) {
  if (view.composing || !view.hasFocus()) return;
  const {state} = view;
  const {$cursor} = state.selection;
  const edge = codeEdge($cursor);
  if (!edge || edge.chip) return;
  const sel = view.dom.ownerDocument.getSelection();
  if (!sel.isCollapsed || !sel.anchorNode) return;
  const inside = isInside(state);
  if (!!codeElement(view, sel.anchorNode) === inside) return;
  const {node} = view.domAtPos(edge.end ? $cursor.pos - 1 : $cursor.pos + 1, edge.end ? 1 : -1);
  const element = codeElement(view, node);
  if (!element) return;
  if (inside) {
    // At the end of the code's last text, or the start of its first.
    const walker = document.createTreeWalker(element, NodeFilter.SHOW_TEXT);
    let first = null, last = null;
    for (let text = walker.nextNode(); text; text = walker.nextNode()) {
      first = first || text;
      last = text;
    }
    if (!first) return;
    if (edge.end) sel.collapse(last, last.length);
    else sel.collapse(first, 0);
  } else {
    // Before the image before the code, or after the one after it.
    const nodes = element.parentNode.childNodes;
    const at = Array.prototype.indexOf.call(nodes, element);
    const place = nodes[edge.end ? at + 1 : at - 1];
    const by = place && place.classList && place.classList.contains('caret-place') ? 1 : 0;
    sel.collapse(element.parentNode, edge.end ? at + 1 + by : at - by);
  }
  // ProseMirror's own now: it puts back a caret it did not place.
  view.domObserver.setCurSelection();
}

export const codeEdgesPlugin = new Plugin({
  key,
  // Whether the caret, at an end of inline code, is in it; and the caret's
  // places out of it.
  state: {
    init: () => ({inside: false, places: none, off: false}),
    apply(tr, value, old, state) {
      const meta = tr.getMeta(key);
      const off = meta === 'off' ? true : meta === 'on' ? false : value.off;
      // None while a composition outside the code goes on: an image by it
      // takes what is composed from the browser. Moved with what is
      // composed in it, as a change redraws it.
      const places = off ? none
        : shown && shown.composing && typeof meta !== 'string' ? value.places.map(tr.mapping, tr.doc)
        : caretPlaceAt(state);
      const inside = insideAfter(tr, value.inside, old, state);
      return inside === value.inside && places === value.places && off === value.off ? value : {inside, places, off};
    },
  },
  // The marks stored for what is typed, as the caret is in the code or out.
  appendTransaction(_trs, _old, state) {
    if (shown && shown.composing) return null;
    const {$cursor} = state.selection;
    const edge = codeEdge($cursor);
    if (!edge) return null;
    const inside = isInside(state);
    const given = $cursor.marks(), marks = state.storedMarks || given;
    if (!!code.isInSet(marks) === inside) {
      // None stored that ProseMirror gives there by itself.
      const same = state.storedMarks && state.storedMarks.length === given.length
        && state.storedMarks.every(m => m.isInSet(given));
      return same ? state.tr.setStoredMarks(null).setMeta(key, inside) : null;
    }
    return state.tr.setStoredMarks(inside ? code.create().addToSet(marks) : code.removeFromSet(marks))
      .setMeta(key, inside);
  },
  props: {
    decorations(state) { return key.getState(state).places; },
    handleDOMEvents: {
      // Out of the code at an end of it, the caret's places go as a
      // composition starts, and come back once it ends.
      compositionstart(view) {
        const {state} = view;
        if (isInside(state) || key.getState(state).off || !codeEdge(state.selection.$cursor)) return false;
        view.dispatch(state.tr.setMeta(key, 'off'));
        return false;
      },
      compositionend(view) {
        setTimeout(() => {
          if (!view.composing && key.getState(view.state).off) view.dispatch(view.state.tr.setMeta(key, 'on'));
        }, 50);
        return false;
      },
    },
    handleKeyDown(view, event) {
      if (event.shiftKey || event.ctrlKey || event.altKey || event.metaKey || view.composing) return false;
      if (event.key === 'ArrowLeft') return arrow(view, -1);
      if (event.key === 'ArrowRight') return arrow(view, 1);
      return false;
    },
  },
  view(view) {
    shown = view;
    // A press on the code's box, until a key: at an end of it, the caret
    // it puts there is in it.
    let pressed = false;
    const down = event => { pressed = event.button === 0 && !event.shiftKey && !!codeElement(view, event.target); };
    const typed = () => { pressed = false; };
    const changed = () => {
      if (view.composing) return;
      // ProseMirror reads the browser's caret first: its listener may come
      // after this one.
      view.domObserver.flush();
      beforeBreak(view);
      if (pressed && codeEdge(view.state.selection.$cursor) && !isInside(view.state)) {
        pressed = false;
        view.dispatch(view.state.tr.setMeta(key, true));
        return;
      }
      drawCaret(view);
    };
    view.dom.addEventListener('mousedown', down);
    view.dom.addEventListener('keydown', typed);
    document.addEventListener('selectionchange', changed);
    return {
      update: () => drawCaret(view),
      destroy: () => {
        view.dom.removeEventListener('mousedown', down);
        view.dom.removeEventListener('keydown', typed);
        document.removeEventListener('selectionchange', changed);
        if (shown === view) shown = null;
      },
    };
  },
});
