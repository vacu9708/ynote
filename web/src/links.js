// Links: one kind, a link mark with its address (schema.js). An http or
// https address typed, as a space or Enter after it ends it, or pasted
// becomes one, as in Confluence; Link… gives one text of its own. A click
// opens a link; its right-click menu changes it or takes it away, which
// leaves its text as text. Notes saved before links were marks have their
// addresses made links once as they open (convert.linkify()).
import {Plugin, TextSelection} from 'prosemirror-state';
import {Decoration, DecorationSet} from 'prosemirror-view';
import {schema, linkKind} from './schema.js';

// The same rules as ynote/links.py: a URL runs to a space or a character
// that rarely ends one, and leaves out punctuation that ends the sentence.
const URL_RE = /\bhttps?:\/\/[^\s<>"'`]+/gi;
const TRAILING = '.,;:!?\'"]}>';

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

// A file's or folder's link shows its icon before its name (FL3), drawn as
// a widget in the link, not before the link's text by CSS: at a line's
// start, the caret there was drawn after a CSS icon, while what is typed
// goes before it, out of the link. A widget is a node the caret can stand
// before, so it stands where the typing goes.

// The file's or folder's link that starts at child index of a text block.
function fileLinkAt(parent, index) {
  const child = index < parent.childCount ? parent.child(index) : null;
  const mark = child && child.isText
    && child.marks.find(m => m.type === schema.marks.link && linkKind(m.attrs.href));
  if (!mark) return null;
  return index && mark.isInSet(parent.child(index - 1).marks) ? null : mark;
}

function linkIcon(kind) {
  return () => {
    // An image, as the caret stands on either side of one; beside a
    // span that takes no text, Home stopped short of the line's start.
    const icon = document.createElement('img');
    icon.className = `link-icon ${kind}`;
    icon.alt = '';
    icon.draggable = false;
    return icon;
  };
}

// Side 1 puts the icon in the link, as the text after it, and ProseMirror
// puts the caret at the link's start before it.
function linkIcons(doc) {
  const decos = [];
  doc.descendants((node, pos) => {
    if (!node.isTextblock) return true;
    let at = pos + 1;
    node.forEach((child, _offset, i) => {
      const mark = fileLinkAt(node, i);
      if (mark) {
        const kind = linkKind(mark.attrs.href);
        decos.push(Decoration.widget(at, linkIcon(kind), {side: 1, key: `link-icon-${kind}`}));
      }
      at += child.nodeSize;
    });
    return false;
  });
  return DecorationSet.create(doc, decos);
}

// The caret the browser puts after an icon, as a click on a name's start or
// Up and Down put it, is at the link's start too, where typing goes before
// the icon: it is drawn before the icon.
function keepBeforeIcon(view) {
  if (view.composing || !view.hasFocus()) return;
  const sel = view.dom.ownerDocument.getSelection();
  if (!sel.isCollapsed || !sel.anchorNode) return;
  const {anchorNode: node, anchorOffset: offset} = sel;
  const before = node.nodeType === 3 ? (offset ? null : node.previousSibling)
    : (offset ? node.childNodes[offset - 1] : null);
  if (before && before.nodeType === 1 && before.classList.contains('link-icon')) {
    sel.collapse(before.parentNode, Array.prototype.indexOf.call(before.parentNode.childNodes, before));
  }
}

// Right at a file's or folder's link's start goes past its name's first
// letter: the browser's own step stops after the icon, which keepBeforeIcon
// takes back before it.
export function rightPastLinkIcon(state, dispatch) {
  const {$cursor} = state.selection;
  if (!$cursor || $cursor.textOffset || !fileLinkAt($cursor.parent, $cursor.index())) return false;
  if (dispatch) dispatch(state.tr.setSelection(TextSelection.create(state.doc, $cursor.pos + 1)).scrollIntoView());
  return true;
}

export function linksPlugin(open) {
  return new Plugin({
    appendTransaction(trs, _old, state) { return linkify(trs, state); },
    state: {
      init: (_config, state) => linkIcons(state.doc),
      apply: (tr, set) => tr.docChanged ? linkIcons(tr.doc) : set,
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
      const keep = () => keepBeforeIcon(view);
      document.addEventListener('selectionchange', keep);
      return {destroy: () => document.removeEventListener('selectionchange', keep)};
    },
  });
}
