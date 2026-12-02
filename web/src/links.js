// Links: one kind, a link mark with its address (schema.js). An http or
// https address typed, as a space or Enter after it ends it, or pasted
// becomes one, as in Confluence; Link… gives one text of its own. A click
// opens a link; its right-click menu changes it or takes it away, which
// leaves its text as text. Notes saved before links were marks have their
// addresses made links once as they open (convert.linkify()).
import {Plugin, Selection, TextSelection} from 'prosemirror-state';
import {Decoration, DecorationSet} from 'prosemirror-view';
import {schema, linkKind} from './schema.js';

// The same rules as ynote/links.py: a URL runs to a space or a character
// that rarely ends one, and leaves out punctuation that ends the sentence,
// not a ?, which an address can end in, as Confluence's edit addresses do.
const URL_RE = /\bhttps?:\/\/[^\s<>"'`]+/gi;
const TRAILING = '.,;:!\'"]}>';

export function trimUrl(url) {
  for (;;) {
    const last = url[url.length - 1];
    if (last && TRAILING.includes(last)) url = url.slice(0, -1);
    else if (last === ')' && url.split('(').length < url.split(')').length) url = url.slice(0, -1);
    else return url;
  }
}

export function findLinks(text) {
  const links = [];
  for (const m of text.matchAll(URL_RE)) {
    const url = trimUrl(m[0]);
    if (url.includes('://') && !url.endsWith('://')) links.push({from: m.index, to: m.index + url.length, url});
  }
  return links;
}

// The addresses a change made links: those pasted, and a typed one once a
// space or Enter typed right after it ends it, not while it is typed, as
// "https://e." is an address too. Text already a link, or code, stays.
function linkify(trs, state) {
  const ranges = [];
  for (const tr of trs) {
    if (!tr.docChanged || tr.getMeta('addToHistory') === false) continue;
    const pasted = tr.getMeta('uiEvent') === 'paste';
    tr.steps.forEach((step, i) => {
      const after = tr.mapping.slice(i + 1);
      step.getMap().forEach((_a, _b, from, to) => {
        ranges.push({from: after.map(from, -1), to: after.map(to, 1), pasted});
      });
    });
  }
  if (!ranges.length) return null;
  const link = schema.marks.link;
  const tr = state.tr;
  for (const {from, to, pasted} of ranges) {
    const typed = state.doc.textBetween(Math.min(from, to), Math.max(from, to), '\n', '\n');
    if (!pasted && !/^\s/.test(typed)) continue;
    const lo = Math.max(0, Math.min(from, to) - 1), hi = Math.min(state.doc.content.size, Math.max(from, to) + 1);
    state.doc.nodesBetween(lo, hi, (node, pos) => {
      if (node.type.spec.code) return false;
      if (!node.isTextblock) return true;
      let text = '';
      node.forEach(child => {
        const skip = !child.isText || child.marks.some(m => m.type === link || m.type === schema.marks.code);
        text += skip ? '\ufffc'.repeat(child.nodeSize) : child.text;
      });
      for (const url of findLinks(text)) {
        const a = pos + 1 + url.from, b = pos + 1 + url.to;
        if (pasted ? !(a < to && b > from) : b !== from) continue;
        tr.addMark(a, b, link.create({href: url.url}));
      }
      return false;
    });
  }
  return tr.steps.length ? tr : null;
}

// A file's or folder's link is one piece, a chip: its icon and its name on
// a ground of their own (note.css), which the caret goes around and never
// into, as its name is the file's and Edit link... changes it. Left and
// Right go over it whole, Shift with them selects it whole, Backspace after
// it and Delete before it take it whole, and a caret or a selection's end
// put in it, as Up and Down put it, goes to its nearer end, or the end it
// was going to. Its name could be typed into before, while the caret by its
// icon stood where the typing did not go.

// The link at pos, a file's or folder's only if chips: the one that ends
// there (side -1) or starts there (side 1), or holds it. {from, to}, or null.
function linkAt(doc, pos, side, chips = false) {
  const $pos = doc.resolve(pos);
  const parent = $pos.parent;
  if (!parent.isTextblock) return null;
  const i = $pos.textOffset ? $pos.index() : $pos.index() + (side < 0 ? -1 : 0);
  if (i < 0 || i >= parent.childCount) return null;
  const child = parent.child(i);
  const mark = child.isText && child.marks.find(m => m.type === schema.marks.link && (!chips || linkKind(m.attrs.href)));
  if (!mark) return null;
  let first = i, last = i;
  while (first > 0 && mark.isInSet(parent.child(first - 1).marks)) first--;
  while (last + 1 < parent.childCount && mark.isInSet(parent.child(last + 1).marks)) last++;
  let from = $pos.start();
  for (let k = 0; k < first; k++) from += parent.child(k).nodeSize;
  let to = from;
  for (let k = first; k <= last; k++) to += parent.child(k).nodeSize;
  return {from, to};
}

const chipAt = (doc, pos, side) => linkAt(doc, pos, side, true);

// Whether pos is at a link's start or end.
function atLinkEdge(doc, pos) {
  const before = linkAt(doc, pos, -1), after = linkAt(doc, pos, 1);
  return (before && before.to === pos) || (after && after.from === pos);
}

// The chip pos is strictly inside of, or null.
function chipAround(doc, pos) {
  for (const side of [-1, 1]) {
    const chip = chipAt(doc, pos, side);
    if (chip && chip.from < pos && pos < chip.to) return chip;
  }
  return null;
}

// Left (dir -1) or Right over a chip whole, Shift with them (extend) too.
export const overChip = (dir, extend = false) => (state, dispatch) => {
  const sel = state.selection;
  if (!(sel instanceof TextSelection) || (!extend && !sel.empty)) return false;
  const chip = chipAt(state.doc, sel.head, dir);
  if (!chip || (dir < 0 ? chip.to : chip.from) !== sel.head) return false;
  const to = dir < 0 ? chip.from : chip.to;
  if (dispatch) {
    dispatch(state.tr.setSelection(TextSelection.create(state.doc, extend ? sel.anchor : to, to)).scrollIntoView());
  }
  return true;
};

// Left (dir -1) or Right one step from a link's start or end, Shift with
// them (extend) too: the browser's own step there went over the image beside
// the link (caretPlaces()), where the caret stays, and seemed to do nothing.
export const besideLink = (dir, extend = false) => (state, dispatch) => {
  const sel = state.selection;
  if (!(sel instanceof TextSelection) || (!extend && !sel.empty)) return false;
  const {doc} = state;
  const {$head, head} = sel;
  if (!atLinkEdge(doc, head)) return false;
  let to = head + dir;
  if ($head.parentOffset + dir < 0 || $head.parentOffset + dir > $head.parent.content.size) {
    const next = Selection.findFrom(doc.resolve(dir < 0 ? $head.before() : $head.after()), dir, true);
    if (!next) return false;
    to = next.head;
  }
  if (dispatch) dispatch(state.tr.setSelection(TextSelection.create(doc, extend ? sel.anchor : to, to)).scrollIntoView());
  return true;
};

// Backspace after a chip (dir -1) or Delete before it takes it whole.
export const deleteChip = dir => (state, dispatch) => {
  const {$cursor} = state.selection;
  if (!$cursor) return false;
  const chip = chipAt(state.doc, $cursor.pos, dir);
  if (!chip || (dir < 0 ? chip.to : chip.from) !== $cursor.pos) return false;
  if (dispatch) dispatch(state.tr.delete(chip.from, chip.to).scrollIntoView());
  return true;
};

// A caret or a selection's end in a chip, out to its ends: a caret to the
// end it was going to, else the nearer; a selection's ends outward, so the
// chip is selected whole.
function outOfChips(trs, old, state) {
  const sel = state.selection;
  if (!(sel instanceof TextSelection) || !trs.some(tr => tr.selectionSet || tr.docChanged)) return null;
  const {doc} = state;
  const {anchor, head} = sel;
  const a = chipAround(doc, anchor), h = chipAround(doc, head);
  if (!a && !h) return null;
  let newAnchor = anchor, newHead = head;
  if (sel.empty) {
    const was = trs.some(tr => tr.docChanged) ? null : old.selection.head;
    const near = head - h.from <= h.to - head ? h.from : h.to;
    newAnchor = newHead = was === null || was === head ? near : was > head ? h.from : h.to;
  } else {
    if (a) newAnchor = anchor < head ? a.from : a.to;
    if (h) newHead = head > anchor ? h.to : h.from;
  }
  return state.tr.setSelection(TextSelection.create(doc, newAnchor, newHead));
}

// The caret's places beside a link, an empty image on each side, out of
// it: the browser can then draw the caret by the link, out of its frame,
// where what is typed goes, as a link does not grow by what is typed at its
// ends (outsideLink()).
function caretPlace() {
  const img = document.createElement('img');
  img.className = 'caret-place';
  // A real image, one transparent pixel: one with no picture is not taken
  // as a place by the caret.
  img.src = 'data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7';
  img.alt = '';
  return img;
}

function caretPlaces(doc) {
  const decos = [];
  doc.descendants((node, pos) => {
    if (!node.isTextblock) return true;
    let at = pos + 1;
    node.forEach(child => {
      const link = linkAt(doc, at, 1);
      if (link && link.from === at) {
        // Raw: an image ProseMirror leaves editable, as one in the text,
        // which the browser takes as a place for the caret beside. Side -1
        // for both, and no marks, out of the link: ProseMirror then puts
        // its caret at either end after the image, not in the link.
        decos.push(Decoration.widget(link.from, caretPlace, {side: -1, marks: [], raw: true, key: 'caret-before'}),
          Decoration.widget(link.to, caretPlace, {side: -1, marks: [], raw: true, key: 'caret-after'}));
      }
      at += child.nodeSize;
    });
    return false;
  });
  return DecorationSet.create(doc, decos);
}

// The browser puts a caret at a link's start or end in the link, as Up,
// Down, or a step in from its name put it, and draws it in the link's
// frame, by its icon or its text: it goes out of the link, before or after
// it. A caret within an address's text stays.
function outsideLink(view) {
  if (view.composing || !view.hasFocus()) return;
  const sel = view.dom.ownerDocument.getSelection();
  if (!sel.isCollapsed || !sel.anchorNode || !view.state.selection.empty) return;
  const node = sel.anchorNode.nodeType === 1 ? sel.anchorNode : sel.anchorNode.parentElement;
  const link = node && node.closest('.link');
  if (!link || !view.dom.contains(link)) return;
  const {head} = view.state.selection;
  const start = view.posAtDOM(link, 0), end = view.posAtDOM(link, link.childNodes.length);
  if (head !== start && head !== end) return;
  // Before: after the image before it. After: after the image after it.
  const nodes = link.parentNode.childNodes;
  const index = Array.prototype.indexOf.call(nodes, link);
  const after = nodes[index + 1] && nodes[index + 1].classList && nodes[index + 1].classList.contains('caret-place');
  sel.collapse(link.parentNode, head === start ? index : index + (after ? 2 : 1));
}

export function linksPlugin(open) {
  return new Plugin({
    appendTransaction(trs, old, state) { return linkify(trs, state) || outOfChips(trs, old, state); },
    state: {
      init: (_config, state) => caretPlaces(state.doc),
      apply: (tr, set) => tr.docChanged ? caretPlaces(tr.doc) : set,
    },
    props: {
      decorations(state) { return this.getState(state); },
      handleClick(view, pos, event) {
        const target = event.target.closest && event.target.closest('.link');
        if (!target || event.button !== 0 || event.shiftKey) return false;
        open(target.dataset.url);
        return true;
      },
    },
    view(view) {
      const keep = () => outsideLink(view);
      document.addEventListener('selectionchange', keep);
      return {update: keep, destroy: () => document.removeEventListener('selectionchange', keep)};
    },
  });
}
