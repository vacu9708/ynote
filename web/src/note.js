// The note page: the editor and its bars, and window.ynote, through which
// the app (ynote/web_note_window.py) loads the note and changes how it
// looks. Messages go the other way through post(), as JSON. Bundled into
// ynote/web/note.js.
import {createEditor} from './editor.js';
import {setupChrome} from './chrome.js';
import {Slice, Fragment} from 'prosemirror-model';
import {CellSelection, TableMap, isInTable, selectionCell,
  __pastedCells as pastedCells, __clipCells as clipCells, __insertCells as insertCells} from 'prosemirror-tables';
import {setImagesUrl, schema} from './schema.js';
import {rangeBeforeTitle} from './commands.js';
import {runBlock, stopBlock, setRunState} from './runs.js';
import {TextSelection} from 'prosemirror-state';
import {closeHistory} from 'prosemirror-history';
import {Transform} from 'prosemirror-transform';
import {pointAt, pointNone, showEdit} from './point.js';
import {setupReply} from './reply.js';
import {setNoteTitles, setMakeNote, renameLinks} from './notelinks.js';

function post(message) {
  const handler = window.webkit && window.webkit.messageHandlers && window.webkit.messageHandlers.ynote;
  if (handler) handler.postMessage(JSON.stringify(message));
  else console.log('ynote:', JSON.stringify(message).slice(0, 200));
}

let loading = false;
const editor = createEditor(document.getElementById('editor'), {
  onChange: doc => {
    if (loading) return;
    post({type: 'changed', doc: doc.toJSON()});
  },
  onOpenLink: url => post({type: 'open-link', url}),
  onCopy: text => post({type: 'copy-text', text}),
  onRun: pos => runBlock(editor.view, post, pos),
  onStop: pos => stopBlock(editor.view, post, pos),
  onRunsGone: runs => post({type: 'run-gone', runs}),
  onSlashKey: key => chrome.slashKey(key),
  onNotePickKey: key => chrome.notePickKey(key),
  onClipboard: command => clipboard(command),
});
const chrome = setupChrome(editor, post);
setMakeNote((id, title) => post({type: 'new-linked-note', id, title}));
const reply = setupReply(editor, post);

// Whether the user is writing in the text: from a key typed there until they
// go to the reply box or to another window. The note then stays where they
// write while an agent edits it (agentEdit()).
let writing = false;
editor.view.dom.addEventListener('keydown', () => { writing = true; }, true);
editor.view.dom.addEventListener('blur', () => { writing = false; });
window.addEventListener('blur', () => { writing = false; });

// Drawn once, a frame later: the window, kept clear till then, shows. A
// note made ahead loads hidden, and is drawn when it is shown. Each time the
// window is kept clear it says so with a new number (paintWait), and takes
// only an answer with that number: one from before, as from the page drawn
// while hidden, could show it before it is drawn again.
let paintWait = 0;
function painted() {
  if (document.hidden) return;
  const wait = paintWait;
  requestAnimationFrame(() => requestAnimationFrame(() => post({type: 'painted', wait})));
}
document.addEventListener('visibilitychange', painted);

// doc without the bold its Markdown leaves out (markdown.py): on spaces,
// and in a table's header row, which is bold anyway.
function withoutLostBold(doc) {
  const tr = new Transform(doc);
  doc.descendants((node, pos) => {
    if (node.type === schema.nodes.table_header) {
      tr.removeMark(pos, pos + node.nodeSize, schema.marks.strong);
      return false;
    }
    if (!node.isText || !schema.marks.strong.isInSet(node.marks)) return;
    for (const m of node.text.matchAll(/\s+/g)) {
      tr.removeMark(pos + m.index, pos + m.index + m[0].length, schema.marks.strong);
    }
  });
  return tr.doc;
}

// A note this Ynote cannot read, or saved by a newer one, kept unchanged:
// read-only, under a notice of why.
const LOCKED = {
  newer: 'A newer Ynote saved this note. It is kept as it is: update Ynote to edit it.',
  unreadable: 'Ynote could not read this note. It is kept as it was saved, and nothing here changes it.',
};
function lock(reason) {
  editor.lock();
  document.body.classList.add('locked');
  if (document.getElementById('locked')) return;
  const notice = document.createElement('div');
  notice.id = 'locked';
  notice.setAttribute('role', 'status');
  notice.textContent = LOCKED[reason];
  const scroll = document.getElementById('scroll');
  scroll.insertBefore(notice, scroll.firstChild);
}

window.ynote = {
  load(note) {
    paintWait = note.paintWait;
    loading = true;
    setImagesUrl(note.imagesUrl || '');
    chrome.set(note);
    const error = editor.setDoc(note.doc);
    if (note.noteTitles) setNoteTitles(editor.view, note.noteTitles);
    if (error) post({type: 'unreadable', error});
    if (error || note.locked) lock(note.locked === 'newer' ? 'newer' : 'unreadable');
    loading = false;
    chrome.refresh();
    painted();
  },
  set(props) {
    chrome.set(props);
    if (props.noteTitles) setNoteTitles(editor.view, props.noteTitles);
  },
  // The notes a link can go to, for the [[ list; and a note renamed, whose
  // links follow its title.
  noteList(list) { chrome.noteList(list); },
  noteRenamed(href, old, text) { renameLinks(editor.view, href, old, text); },
  // A run without a terminal changed (runs.js).
  runState(id, state, failed) { setRunState(editor.view, id, state, failed); },
  // The window was shown while kept clear: say when the page is drawn.
  shown(wait) { paintWait = wait; painted(); },
  // The popup window's answers about the menu this note opened.
  popupPick(id, value) { chrome.pick(id, value); },
  popupChange(id, value) { chrome.change(id, value); },
  popupClosed() { chrome.closed(); },
  focus() { editor.view.focus(); },
  find(query, nth) { chrome.openFind(query, nth); },
  pasteFind(text) { chrome.pasteFind(text); },
  allResults(query, list) { chrome.allResults(query, list); },
  editTitle() { chrome.editTitle(); },
  insertImage(file, name) {
    editor.run((state, dispatch) => {
      dispatch(state.tr.replaceSelectionWith(schema.nodes.image.create({file, name})).scrollIntoView());
      return true;
    });
  },
  text() { return editor.doc().textBetween(0, editor.doc().content.size, '\n', '￼'); },
  // An edit `ynote` asked for (ynote/agent.py): the content made doc, as
  // one step to undo, by replacing only the part that differs, so the
  // caret and what is folded elsewhere stay. Nothing changes when the note
  // no longer holds seen, the content the edit was made from, as typed in
  // since, or when it does not hold kept, what its Markdown reads back as,
  // for an edit through Markdown, which would lose the rest. Bold it leaves
  // out, on spaces and in a header row, is no loss (withoutLostBold()).
  agentEdit(id, doc, seen, kept) {
    let error = null;
    try {
      const {state} = editor.view;
      const next = editor.normalized(doc);
      // What the edit was made from: the note, or its Markdown read back,
      // which differs from it only in bold on spaces, at the same places.
      const base = kept ? editor.normalized(kept) : state.doc;
      if (seen && !editor.normalized(seen).eq(state.doc)) {
        error = 'changed';
      } else if (kept && !withoutLostBold(base).eq(withoutLostBold(state.doc))) {
        error = 'not-kept';
      } else {
        const start = base.content.findDiffStart(next.content);
        if (start != null) {
          let {a: endA, b: endB} = base.content.findDiffEnd(next.content);
          const overlap = start - Math.min(endA, endB);
          if (overlap > 0) { endA += overlap; endB += overlap; }
          const tr = closeHistory(state.tr).replace(start, endA, next.slice(start, endB));
          // A slice that does not fit as it was cut goes in whole.
          if (!withoutLostBold(tr.doc).eq(withoutLostBold(next))) tr.replaceWith(0, tr.doc.content.size, next.content);
          reply.byAgent(() => editor.view.dispatch(tr));
          if (!writing) showEdit(editor.view, start, Math.min(endB, editor.view.state.doc.content.size));
        }
      }
    } catch (e) {
      error = String(e && e.message || e);
    }
    post({type: 'agent-done', id, error});
  },

  // What `ynote current` asks (ynote/agent.py): what is selected, or with
  // the caret alone, the line it is in, as nodes for the app to write as
  // Markdown.
  agentSelection(id) {
    let fragment = null;
    let caret = false;
    try {
      const {selection} = editor.view.state;
      caret = selection.empty;
      fragment = caret ? {content: [selection.$from.parent.toJSON()]} : selection.content().toJSON();
    } catch (e) {
      fragment = null;
    }
    post({type: 'agent-selection', id, fragment, caret});
  },

  // The reply box, for `ynote wait`, and a paste into it.
  agentWait(id, ask, choices) { reply.wait(id, ask, choices); },
  agentEndWait() { reply.end(); },
  pasteReply(text) { reply.paste(text); },

  // Point at a place in the note, or stop pointing, for `ynote select`.
  agentPoint(id, request) {
    let reply;
    try {
      if (request.clear) { pointNone(editor.view); reply = {ok: true}; } else reply = pointAt(editor.view, request);
    } catch (e) {
      reply = {error: 'failed'};
    }
    post({type: 'agent-point', id, ...reply});
  },

  // The clipboard, which the app keeps (web_note_window.py).
  cut() {
    editor.run((state, dispatch) => {
      const range = rangeBeforeTitle(state);
      dispatch((range ? state.tr.delete(range.from, range.to) : state.tr.deleteSelection()).scrollIntoView());
      return true;
    });
  },
  // Files dropped, pasted, or chosen (web_note_window.insert_files()): links
  // and images, put in as a paste is. at, (x, y) in the page, is where they
  // were dropped; there unless it is not in the text, as on a bar, where the
  // cursor is. A note whose text is not shown, collapsed or listing All
  // notes' matches, takes none: they would go where they are not seen.
  insertFiles(json, raw, at) {
    const scroll = editor.view.dom.closest('#scroll');
    if (!scroll || scroll.hidden || !scroll.getClientRects().length) return;
    const found = at && editor.view.posAtCoords({left: at[0], top: at[1]});
    if (found) {
      const {state} = editor.view;
      editor.view.dispatch(state.tr.setSelection(TextSelection.near(state.doc.resolve(found.pos))));
    }
    window.ynote.pasteSlice(json, raw);
    editor.view.focus();
  },
  // A fragment of a note, or Markdown read into blocks. Into code it goes as
  // its text alone, as code takes no formats.
  // raw, when given, is the text the fragment was read from, or the
  // Markdown other apps get for what a note copied, which code takes as it
  // is: a table goes in as a Markdown table.
  pasteSlice(json, raw) {
    editor.run((state, dispatch) => {
      const slice = Slice.fromJSON(schema, json);
      if (state.selection.$from.parent.type.spec.code) {
        const text = raw ?? slice.content.textBetween(0, slice.content.size, '\n', '');
        dispatch(state.tr.insertText(text).scrollIntoView());
        return true;
      }
      // An expand's title is one line of text, as in Confluence: blocks
      // pasted in it, as a table, its cells, or lines, go in as their text
      // on that line, a space between them. Fitted in as blocks, they split
      // the title, and the expand in two, or made a new expand around them.
      const {$from: $in, $to: $out} = state.selection;
      let blocks = slice.content.childCount > 1;
      slice.content.forEach(node => { if (!node.isTextblock) blocks = true; });
      if (blocks && $in.parent.type === schema.nodes.expand_title && $in.sameParent($out)) {
        const text = slice.content.textBetween(0, slice.content.size, ' ', '').replace(/\s+/g, ' ').trim();
        dispatch(state.tr.insertText(text).scrollIntoView().setMeta('uiEvent', 'paste'));
        return true;
      }
      // Cells copied from a table go into the cells from the cursor's on,
      // the table growing as they need, or fill the cells selected.
      const cells = slice.openStart > 0 && isInTable(state) ? pastedCells(slice) : null;
      if (cells) {
        pasteCells(state, tr => dispatch(tr.scrollIntoView().setMeta('uiEvent', 'paste')), cells);
        return true;
      }
      const {$from, empty} = state.selection;
      // A whole table pasted in a table's cell goes after that table: a cell holds
      // no table, and the table it is in would be split.
      let hasTable = false;
      slice.content.descendants(node => { if (node.type === schema.nodes.table) hasTable = true; return !hasTable; });
      if (hasTable) {
        for (let d = $from.depth; d > 0; d--) {
          if ($from.node(d).type !== schema.nodes.table) continue;
          const after = $from.after(d);
          dispatch(state.tr.replaceRange(after, after, slice).scrollIntoView().setMeta('uiEvent', 'paste'));
          return true;
        }
      }
      const first = slice.content.firstChild;
      // Blocks pasted on an empty line take its place, as in Confluence.
      if (empty && slice.openStart === 0 && first && first.type !== schema.nodes.paragraph
          && $from.parent.type === schema.nodes.paragraph && !$from.parent.content.size) {
        dispatch(state.tr.replaceRange($from.before(), $from.after(), slice).scrollIntoView().setMeta('uiEvent', 'paste'));
        return true;
      }
      dispatch(state.tr.replaceSelection(slice).scrollIntoView().setMeta('uiEvent', 'paste'));
      return true;
    });
  },
  // Text as it is, without reading Markdown: a line for each line.
  pasteText(text) {
    editor.run((state, dispatch) => {
      if (state.selection.$from.parent.type.spec.code || !text.includes('\n')) {
        dispatch(state.tr.insertText(text).scrollIntoView().setMeta('uiEvent', 'paste'));
        return true;
      }
      // An expand's title is one line: the lines go in on it, a space
      // between them, as Ctrl+V puts them there.
      const {$from, $to} = state.selection;
      if ($from.parent.type === schema.nodes.expand_title && $from.sameParent($to)) {
        dispatch(state.tr.insertText(text.replace(/\s+/g, ' ').trim()).scrollIntoView().setMeta('uiEvent', 'paste'));
        return true;
      }
      const lines = text.split('\n').map(line =>
        schema.nodes.paragraph.create(null, line ? schema.text(line) : null));
      dispatch(state.tr.replaceSelection(new Slice(Fragment.from(lines), 1, 1)).scrollIntoView().setMeta('uiEvent', 'paste'));
      return true;
    });
  },
};

// Cells pasted into a table, as prosemirror-tables pastes them, but each
// cell of the kind of the row it lands in: a header in the first row, else
// a plain cell, wherever it was copied from.
function pasteCells(state, dispatch, cells) {
  const {selection} = state;
  let start, rect;
  if (selection instanceof CellSelection) {
    start = selection.$anchorCell.start(-1);
    rect = TableMap.get(selection.$anchorCell.node(-1))
      .rectBetween(selection.$anchorCell.pos - start, selection.$headCell.pos - start);
    cells = clipCells(cells, rect.right - rect.left, rect.bottom - rect.top);
  } else {
    const $cell = selectionCell(state);
    start = $cell.start(-1);
    rect = TableMap.get($cell.node(-1)).findCell($cell.pos - start);
  }
  const rows = cells.rows.map((row, i) => {
    const type = rect.top + i === 0 ? schema.nodes.table_header : schema.nodes.table_cell;
    const out = [];
    row.forEach(cell => out.push(type.create(cell.attrs, cell.content, cell.marks)));
    return Fragment.from(out);
  });
  insertCells(state, dispatch, start, rect, {...cells, rows});
}

// The editor fills the note (note.css), so a click or a drag below the text
// is the editor's own, as on any line: the cursor goes to the end, and a
// drag selects up from there.

// What a copy takes: a selection that ends at an expand's title start ends
// before that expand (rangeBeforeTitle()); one from the end of an expand's
// title into its lines takes those lines alone, not an expand with no title.
function copied(state) {
  const {selection, doc} = state;
  const range = rangeBeforeTitle(state);
  if (range) return doc.slice(range.from, range.to);
  const {$from, $to} = selection;
  if (selection instanceof TextSelection && $from.parent.type === schema.nodes.expand_title
      && $from.parentOffset === $from.parent.content.size && $to.pos > $from.after()
      && $to.pos < $from.after(-1)) {
    return doc.slice($from.after(), $to.pos);
  }
  // Text within one line of a table's cell, or part of a line, goes out as
  // that text alone, not as a one-cell table, or an item, or a heading: the
  // clipboard of other apps got `| word |` and `- word`. A whole line keeps
  // what it is, as a list item copied to paste as one.
  if (selection instanceof TextSelection && $from.sameParent($to)
      && ($from.parent.type === schema.nodes.paragraph || $from.parent.type === schema.nodes.heading)) {
    const whole = $from.parentOffset === 0 && $to.parentOffset === $from.parent.content.size;
    let inCell = false;
    for (let d = $from.depth; d > 0; d--) {
      const name = $from.node(d).type.name;
      if (name === 'table_cell' || name === 'table_header') inCell = true;
    }
    if (!whole || inCell) {
      const line = schema.nodes.paragraph.create(null, doc.slice($from.pos, $to.pos).content);
      return new Slice(Fragment.from(line), 1, 1);
    }
  }
  // A selection from the very end of a block, as of code, as Shift+Up from
  // below a divider ends it, or to the very start of one holds none of that
  // block: an empty code block, or line, went along. Only a code block's
  // here, as an empty line between blocks is the user's own.
  if (selection instanceof TextSelection) {
    let from = $from.pos, to = $to.pos;
    if ($from.parent.type === schema.nodes.code_block && $from.parentOffset === $from.parent.content.size
        && to > $from.after()) from = $from.after();
    if ($to.parent.type === schema.nodes.code_block && !$to.parentOffset && from < $to.before()) to = $to.before();
    if (from !== $from.pos || to !== $to.pos) return doc.slice(from, to);
  }
  return selection.content();
}

// What is selected goes with a copy or a cut; a cut then deletes it.
function clipboard(command) {
  const {selection} = editor.view.state;
  if (command === 'copy' || command === 'copy-plain' || command === 'cut') {
    if (selection.empty) return;
    const slice = copied(editor.view.state);
    post({type: 'clipboard', command, slice: slice.toJSON()});
    if (command === 'cut') window.ynote.cut();
  } else {
    post({type: 'clipboard', command});
  }
}
window.ynote.clipboard = clipboard;

post({type: 'ready'});
