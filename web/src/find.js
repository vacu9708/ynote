// Find in a note (Ctrl+F): every match lit, the current one brighter, as
// a browser or VS Code finds. Matches are found in each block's text, so a
// match may cross bold or code, but not a line. A match in a folded expand
// or a collapsed code block opens it while it is the current match, and it
// folds again after.
import {Plugin, PluginKey, TextSelection} from 'prosemirror-state';
import {Decoration, DecorationSet} from 'prosemirror-view';
import {setExpandOpen} from './commands.js';
import {setCollapsed} from './codefold.js';

export const findKey = new PluginKey('find');

function escapeRegExp(text) {
  return text.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}

// The pattern for a query, or null when it finds nothing or, as a regular
// expression, does not compile; error says why.
export function pattern(query, {caseSensitive, regex}) {
  if (!query) return {re: null};
  try {
    return {re: new RegExp(regex ? query : escapeRegExp(query), caseSensitive ? 'gu' : 'giu')};
  } catch (e) {
    return {re: null, error: e.message};
  }
}

export function findMatches(doc, re) {
  const matches = [];
  if (!re) return matches;
  doc.descendants((node, pos) => {
    if (!node.isTextblock) return true;
    let text = '';
    node.forEach(child => { text += child.isText ? child.text : '￼'; });
    re.lastIndex = 0;
    for (let m = re.exec(text); m; m = re.exec(text)) {
      if (m[0] === '') { re.lastIndex++; continue; }
      matches.push({from: pos + 1 + m.index, to: pos + 1 + m.index + m[0].length});
    }
    return false;
  });
  return matches;
}

const EMPTY = {query: '', caseSensitive: false, regex: false, matches: [], current: -1, error: null};

export const findPlugin = new Plugin({
  key: findKey,
  state: {
    init: () => EMPTY,
    apply(tr, value) {
      const meta = tr.getMeta(findKey);
      let next = meta ? {...value, ...meta} : value;
      if (!next.query) return {...EMPTY, caseSensitive: next.caseSensitive, regex: next.regex};
      if (meta || tr.docChanged) {
        const {re, error} = pattern(next.query, next);
        const matches = findMatches(tr.doc, re);
        let current = 'current' in (meta || {}) ? meta.current : next.current;
        if (!matches.length) current = -1;
        else if (current < 0 || current >= matches.length) current = 0;
        next = {...next, matches, current, error: error || null};
      }
      return next;
    },
  },
  props: {
    decorations(state) {
      const {matches, current} = findKey.getState(state);
      if (!matches.length) return null;
      return DecorationSet.create(state.doc, matches.map((m, i) =>
        Decoration.inline(m.from, m.to, {class: i === current ? 'find-hit current' : 'find-hit'})));
    },
  },
});

// The expands and code blocks opened to show a match, folded again when it
// moves on.
let opened = [];

// Whether a node folds, an expand or a code block, and whether it is shown.
const folds = node => node && (node.type.name === 'expand' || node.type.name === 'code_block');
const shown = node => (node.type.name === 'expand' ? node.attrs.open : !node.attrs.collapsed);

function setShown(tr, pos, show) {
  return tr.doc.nodeAt(pos).type.name === 'expand' ? setExpandOpen(tr, pos, show) : setCollapsed(tr, pos, !show);
}

function foldBack(view, keep = []) {
  if (!opened.length) return;
  const tr = view.state.tr;
  for (const pos of opened) {
    if (keep.includes(pos)) continue;
    const node = tr.doc.nodeAt(pos);
    if (folds(node) && shown(node)) setShown(tr, pos, false);
  }
  opened = opened.filter(pos => keep.includes(pos));
  if (tr.docChanged || tr.steps.length) view.dispatch(tr);
}

function foldsAround(doc, pos) {
  const $pos = doc.resolve(pos);
  const around = [];
  for (let d = $pos.depth; d > 0; d--) {
    if (folds($pos.node(d))) around.push($pos.before(d));
  }
  return around;
}

// The outermost fold around pos that is closed, hiding it, or null.
export function closedFoldAt(doc, pos) {
  const closed = foldsAround(doc, pos).filter(fold => !shown(doc.nodeAt(fold)));
  return closed.length ? closed[closed.length - 1] : null;
}

// Show the current match: open the folded expands and the collapsed code
// blocks around it, scroll to it.
export function reveal(view) {
  const {matches, current} = findKey.getState(view.state);
  const match = matches[current];
  if (!match) { foldBack(view); return; }
  const around = foldsAround(view.state.doc, match.from);
  foldBack(view, around);
  const tr = view.state.tr;
  for (const pos of around) {
    if (!shown(tr.doc.nodeAt(pos))) {
      setShown(tr, pos, true);
      opened.push(pos);
    }
  }
  if (tr.steps.length) view.dispatch(tr);
  const node = view.domAtPos(match.from).node;
  const el = node.nodeType === 1 ? node : node.parentElement;
  if (el) el.scrollIntoView({block: 'nearest'});
}

// Show a place for an agent: the folds around it opened, which stay open,
// and the place scrolled to the middle.
export function showAt(view, pos) {
  const tr = view.state.tr;
  for (const fold of foldsAround(view.state.doc, pos)) {
    if (!shown(tr.doc.nodeAt(fold))) setShown(tr, fold, true);
  }
  if (tr.steps.length) view.dispatch(tr);
  const node = view.domAtPos(pos).node;
  const el = node.nodeType === 1 ? node : node.parentElement;
  if (el) el.scrollIntoView({block: 'center'});
}

export function setFind(view, props) {
  view.dispatch(view.state.tr.setMeta(findKey, props));
  reveal(view);
}

export function step(view, delta) {
  const {matches, current} = findKey.getState(view.state);
  if (!matches.length) return;
  setFind(view, {current: (current + delta + matches.length) % matches.length});
}

// Ends finding: the matches unlit and the current match selected, as a
// browser leaves it. The blocks opened for other matches fold again; the
// current match's stay open, as it is where the cursor is.
export function endFind(view) {
  const {matches, current} = findKey.getState(view.state);
  const match = matches[current];
  foldBack(view, match ? foldsAround(view.state.doc, match.from) : []);
  opened = [];
  const tr = view.state.tr.setMeta(findKey, {query: ''});
  if (match) tr.setSelection(TextSelection.create(tr.doc, match.from, match.to));
  view.dispatch(tr);
}
