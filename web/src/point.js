// What an agent points at (`ynote select`, ynote/agent.py): a stretch of the
// note lit in blue, and selected as far as a selection can be in a note
// that has not the focus. It goes when the user selects or edits something
// else.
import {Plugin, PluginKey, TextSelection} from 'prosemirror-state';
import {Decoration, DecorationSet} from 'prosemirror-view';
import {closedFoldAt, findMatches, pattern, showAt} from './find.js';

const pointKey = new PluginKey('agentPoint');

export const pointPlugin = new Plugin({
  key: pointKey,
  state: {
    init: () => null,
    apply(tr, value) {
      const meta = tr.getMeta(pointKey);
      if (meta !== undefined) return meta;
      return value && !tr.docChanged && !tr.selectionSet ? value : null;
    },
  },
  props: {
    decorations(state) {
      const range = pointKey.getState(state);
      return range ? DecorationSet.create(state.doc, [Decoration.inline(range.from, range.to, {class: 'agent-point'})]) : null;
    },
  },
});

// Point at `text`, up to the end of `to` when it is given, the nth of the
// places the text is in, 1 up; scroll there. Whether it did: {count} says in
// how many places the text is, when it is more than one and no nth chose one.
export function pointAt(view, {text, to, nth}) {
  const found = findMatches(view.state.doc, pattern(text, {caseSensitive: true}).re);
  if (!found.length) return {error: 'not-found'};
  if (found.length > 1 && !nth) return {error: 'many', count: found.length};
  const start = found[(nth || 1) - 1];
  if (!start) return {error: 'many', count: found.length};
  let end = start;
  if (to) {
    end = findMatches(view.state.doc, pattern(to, {caseSensitive: true}).re).find(m => m.from >= start.to);
    if (!end) return {error: 'no-end'};
  }
  showAt(view, start.from);
  const tr = view.state.tr;
  try {
    tr.setSelection(TextSelection.create(tr.doc, start.from, end.to));
  } catch (e) { /* across table cells: lit, not selected */ }
  view.dispatch(tr.setMeta(pointKey, {from: start.from, to: end.to}));
  return {ok: true};
}

export const pointRange = state => pointKey.getState(state);

export function pointNone(view) {
  view.dispatch(view.state.tr.setMeta(pointKey, null));
}

// What the user selected for a reply (`ynote wait`, reply.js): lit as what an
// agent points at is, while the user writes in the reply box, which takes
// the selection away from the text. It follows the text as it is edited, and
// goes once the reply is sent, or the user takes it away.
const quoteKey = new PluginKey('replyQuote');

export const quotePlugin = new Plugin({
  key: quoteKey,
  state: {
    init: () => null,
    apply(tr, value) {
      const meta = tr.getMeta(quoteKey);
      if (meta !== undefined) return meta;
      if (!value || !tr.docChanged) return value;
      const from = tr.mapping.map(value.from, 1), to = tr.mapping.map(value.to, -1);
      return from < to ? {from, to} : null;
    },
  },
  props: {
    decorations(state) {
      const range = quoteKey.getState(state);
      return range ? DecorationSet.create(state.doc, [Decoration.inline(range.from, range.to, {class: 'agent-point'})]) : null;
    },
  },
});

export const quoteRange = state => quoteKey.getState(state);

export function setQuote(view, range) {
  view.dispatch(view.state.tr.setMeta(quoteKey, range).setMeta('addToHistory', false));
}

// Scroll to what an agent just wrote, from..to: all of it, or its start at
// the top when it is taller than the note; nothing moves when it is in view.
// In a fold that is closed, the fold's head stands for it, and stays closed.
export function showEdit(view, from, to) {
  const box = document.getElementById('scroll');
  if (!box.clientHeight) return;            // collapsed to its title bar
  const {doc} = view.state;
  const rect = (pos, side) => {
    const fold = closedFoldAt(doc, pos);
    return fold === null ? view.coordsAtPos(pos, side) : view.nodeDOM(fold).getBoundingClientRect();
  };
  const top = rect(from, 1).top, bottom = Math.max(rect(to, from < to ? -1 : 1).bottom, top);
  const edge = box.getBoundingClientRect().top, room = 12;
  const above = top - room - edge, below = bottom + room - (edge + box.clientHeight);
  if (above < 0) box.scrollTop += above;
  else if (below > 0) box.scrollTop += Math.min(below, above);
}
