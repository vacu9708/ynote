// Links to other notes, [[Note Name]]: a link mark whose address is the
// note's id (schema.js noteHref()), and whose text is the note's title,
// which follows the title as the note is renamed (renameLinks()). [[ typed
// opens a list of the notes, which what is typed after it narrows, as the /
// menu does (slash.js): one chosen, or [[Title]] typed whole, becomes the
// link; a title no note has makes a note of it. A link to a note that was
// deleted is drawn as gone.
import {Plugin, PluginKey, TextSelection} from 'prosemirror-state';
import {Decoration, DecorationSet} from 'prosemirror-view';
import {InputRule} from 'prosemirror-inputrules';
import {schema, noteHref, noteId} from './schema.js';

// Every note's title by its id, as the app tells it; null until it does.
let titles = null;
// Asks the app for a note made for a link to it: (id, title).
let makeNote = () => {};
export function setMakeNote(fn) { makeNote = fn; }

export const noteLinksKey = new PluginKey('noteLinks');

export function setNoteTitles(view, map) {
  titles = map || {};
  view.dispatch(view.state.tr.setMeta(noteLinksKey, 'titles').setMeta('addToHistory', false));
}

// The note titled title: one in the same case before one that is not, as
// ynote/notelinks.py finds it. Its id, or null.
export function findNote(title) {
  if (!titles) return null;
  const t = title.trim(), folded = t.toLowerCase();
  const ids = Object.keys(titles);
  return ids.find(id => titles[id].trim() === t)
    || ids.find(id => titles[id].trim().toLowerCase() === folded) || null;
}

// A note id, a UUID as the app makes them.
function newId() {
  const b = crypto.getRandomValues(new Uint8Array(16));
  b[6] = (b[6] & 0x0f) | 0x40;
  b[8] = (b[8] & 0x3f) | 0x80;
  const h = Array.from(b, x => x.toString(16).padStart(2, '0')).join('');
  return `${h.slice(0, 8)}-${h.slice(8, 12)}-${h.slice(12, 16)}-${h.slice(16, 20)}-${h.slice(20)}`;
}

// The selected text made a link to the note id, its bold and code kept; for a
// note not there yet (id null), one titled title is made, as noteLinkTr() does.
export function noteLinkSelectionTr(state, id, title) {
  const {from, to} = state.selection;
  const make = id ? null : {id: newId(), title};
  const type = schema.marks.link;
  const tr = state.tr.removeMark(from, to, type).addMark(from, to, type.create({href: noteHref(id || make.id)}));
  return tr.setSelection(TextSelection.create(tr.doc, to)).removeStoredMark(type)
    .setMeta(noteLinksKey, {end: true, make});
}

// The link to the note id, with text, in place of from..to; for a note not
// there yet (id null), one is made, titled text, once the transaction is
// applied: a rule's handler is also run only to see if it applies.
export function noteLinkTr(state, from, to, id, text) {
  const make = id ? null : {id: newId(), title: text};
  const mark = schema.marks.link.create({href: noteHref(id || make.id)});
  return state.tr.replaceWith(from, to, schema.text(text, [mark])).removeStoredMark(schema.marks.link)
    .setMeta(noteLinksKey, {end: true, make});
}

// [[Note Name]] typed whole makes the link, to the note titled so or to one
// made for it.
export const noteLinkRule = new InputRule(/(?<![\\[])\[\[([^[\]]*[^\s[\]][^[\]]*)\]\]$/, (state, match, start, end) => {
  if (state.doc.resolve(start).parent.type.spec.code) return null;
  const name = match[1].trim();
  const id = findNote(name);
  return noteLinkTr(state, start, end, id, id ? titles[id] || name : name);
});

// The links of a note renamed: those with one of the texts in old take new.
export function renameLinks(view, href, old, text) {
  const {state} = view;
  const runs = [];
  state.doc.descendants((node, pos) => {
    if (!node.isTextblock) return true;
    let run = null;
    node.forEach((child, offset) => {
      const at = pos + 1 + offset;
      const mark = child.isText && child.marks.find(m => m.type === schema.marks.link);
      if (mark && mark.attrs.href === href) {
        if (run && run.to === at) { run.to = at + child.nodeSize; run.text += child.text; } else {
          if (run) runs.push(run);
          run = {from: at, to: at + child.nodeSize, text: child.text, marks: child.marks};
        }
      } else if (run) { runs.push(run); run = null; }
    });
    if (run) runs.push(run);
    return false;
  });
  const tr = state.tr;
  for (const run of runs.reverse()) {
    if (old.includes(run.text)) tr.replaceWith(run.from, run.to, schema.text(text, run.marks));
  }
  if (tr.docChanged) view.dispatch(tr.setMeta('addToHistory', false));
}

// The links to notes deleted, drawn as gone.
function goneLinks(doc) {
  if (!titles) return DecorationSet.empty;
  const decos = [];
  doc.descendants((node, pos) => {
    if (!node.isText) return true;
    const mark = node.marks.find(m => m.type === schema.marks.link);
    const id = mark && noteId(mark.attrs.href);
    if (id !== null && id !== undefined && !(id in titles)) {
      decos.push(Decoration.inline(pos, pos + node.nodeSize, {class: 'gone', title: 'The note was deleted'}));
    }
    return false;
  });
  return DecorationSet.create(doc, decos);
}

// The [[ list follows the text from [[ on: active while the cursor is after
// it in the same line, with no ] or line between. Up, Down, Enter, and Tab
// work the list; Esc, moving away, or ] ends it, leaving the text as typed.
const OFF = {active: false, from: 0, query: ''};

export function noteLinksPlugin(onKey) {
  return new Plugin({
    key: noteLinksKey,
    state: {
      init: (_config, state) => ({pick: OFF, gone: goneLinks(state.doc)}),
      apply(tr, value, _old, state) {
        const meta = tr.getMeta(noteLinksKey);
        const gone = tr.docChanged || meta === 'titles' ? goneLinks(state.doc) : value.gone;
        return {pick: meta === 'end' || (meta && meta.end) ? OFF : picking(tr, value.pick, state), gone};
      },
    },
    appendTransaction(trs) {
      for (const tr of trs) {
        const meta = tr.getMeta(noteLinksKey);
        if (meta && meta.make) makeNote(meta.make.id, meta.make.title);
      }
      return null;
    },
    props: {
      decorations(state) { return noteLinksKey.getState(state).gone; },
      handleKeyDown(view, event) {
        const s = noteLinksKey.getState(view.state).pick;
        if (!s.active) return false;
        if (event.key === 'Escape') {
          view.dispatch(view.state.tr.setMeta(noteLinksKey, 'end'));
          return true;
        }
        const key = {ArrowDown: 'down', ArrowUp: 'up', Enter: 'enter', Tab: 'enter'}[event.key];
        return key ? onKey(key) : false;
      },
    },
  });
}

function picking(tr, value, state) {
  const {$cursor} = state.selection;
  if (!$cursor) return OFF;
  let from = value.active ? tr.mapping.map(value.from) : -1;
  if (!value.active) {
    // [[ just typed, not after another [ or a backslash, and not in code.
    const typed = tr.getMeta('uiEvent') === undefined && tr.docChanged && $cursor.parentOffset >= 2
      && $cursor.parent.textBetween($cursor.parentOffset - 2, $cursor.parentOffset, null, '￼') === '[[';
    if (!typed || $cursor.parent.type.spec.code) return OFF;
    const before = $cursor.parent.textBetween(Math.max(0, $cursor.parentOffset - 3), $cursor.parentOffset - 2, null, '￼');
    if (before === '[' || before === '\\') return OFF;
    from = $cursor.pos - 2;
  }
  if ($cursor.pos < from + 2 || state.doc.resolve(from).parent !== $cursor.parent) return OFF;
  const text = state.doc.textBetween(from, $cursor.pos, null, '￼');
  if (!text.startsWith('[[') || /[\]\n￼]/.test(text.slice(2)) || text.length > 102) return OFF;
  return {active: true, from, query: text.slice(2)};
}

export function notePick(state) { return noteLinksKey.getState(state).pick; }

// The notes the list holds for a query: those whose name starts with it
// first, then those that have it.
export function noteMatches(notes, query) {
  const q = query.trim().toLowerCase();
  const starts = [], has = [];
  for (const note of notes) {
    const name = note.label.toLowerCase();
    if (name.startsWith(q)) starts.push(note);
    else if (name.includes(q)) has.push(note);
  }
  return starts.concat(has);
}
