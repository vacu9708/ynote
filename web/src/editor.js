// A note's editor: ProseMirror with Ynote's content, keys, and typed
// Markdown. The app talks to it through window.ynote (see bridge.js).
import {EditorState, NodeSelection, Plugin, PluginKey, Selection, TextSelection} from 'prosemirror-state';
import {EditorView, Decoration, DecorationSet} from 'prosemirror-view';
import {Node} from 'prosemirror-model';
import {keymap} from 'prosemirror-keymap';
import {baseKeymap, chainCommands, splitBlock} from 'prosemirror-commands';
import {history, undo, redo, closeHistory} from 'prosemirror-history';
import {inputRules, InputRule, wrappingInputRule, textblockTypeInputRule} from 'prosemirror-inputrules';
import {findWrapping} from 'prosemirror-transform';
import {tableEditing, goToNextCell} from 'prosemirror-tables';
import {dropCursor} from 'prosemirror-dropcursor';
import {schema} from './schema.js';
import {noteLinkRule, noteLinksPlugin} from './notelinks.js';
import * as cmd from './commands.js';
import {CodeBlockView, ExpandView, ListItemView, numbersPlugin} from './views.js';
import {linksPlugin, overChip, deleteChip} from './links.js';
import {codeEdgesPlugin} from './codeedges.js';
import {codeFoldPlugin, collapsedAround, collapsedBeside, isCollapsed, selectCollapsed} from './codefold.js';
import {today} from './actions.js';
import {findPlugin} from './find.js';
import {pointPlugin, quotePlugin} from './point.js';
import {structurePlugin, headerBoldPlugin, codeClicksPlugin, dragAcrossTablesPlugin, shortCodePlugin,
  emojiPlugin, normalize} from './structure.js';
import {slashPlugin} from './slash.js';
import {runsPlugin} from './runs.js';
import {shellPlugin} from './shell.js';

const {paragraph, heading, code_block, blockquote, horizontal_rule, bullet_list,
  ordered_list, list_item, expand, expand_title} = schema.nodes;

// --- Typed Markdown, each its own undo step, as the menus show it ---------

// The text between the markers keeps the formats it has, as bold around
// inline code; the last marker is being typed and not in the text yet.
function markRule(regexp, mark) {
  return new InputRule(regexp, (state, match, start, end) => {
    const marker = (match[0].length - match[1].length) / 2;
    const from = start + marker, to = from + match[1].length;
    const tr = state.tr.delete(to, end).addMark(from, to, mark.create()).delete(start, from);
    tr.removeStoredMark(mark);
    return tr;
  });
}

// [text](address) typed makes a link, as it pastes.
const linkRule = new InputRule(/(?<![!\\])\[([^\]]+)\]\((\S+)\)$/, (state, match, start, end) => {
  if (state.doc.resolve(start).parent.type.spec.code) return null;
  const mark = schema.marks.link.create({href: match[2]});
  return state.tr.replaceWith(start, end, schema.text(match[1], [mark])).removeStoredMark(schema.marks.link);
});

// The opening marker typed before text that ends with the closing one, as
// ` before hello` or ** before hello**, makes that text code or bold, as
// the closing one typed after it does.
const openingMarks = new Plugin({props: {handleTextInput(view, from, to, text) {
  const {state} = view;
  if (from !== to || (text !== '`' && text !== '*')) return false;
  const $from = state.doc.resolve(from);
  if ($from.parent.type.spec.code || schema.marks.code.isInSet($from.marks())) return false;
  const before = $from.parent.textBetween(0, $from.parentOffset, null, '\ufffc');
  const after = $from.parent.textBetween($from.parentOffset, $from.parent.content.size, null, '\ufffc');
  let mark, open = 0, close, m;
  if (text === '`' && !before.endsWith('`') && (m = after.match(/^([^`\s][^`]*?)`(?!`)/))) {
    mark = schema.marks.code; close = 1;
  } else if (text === '*' && before.endsWith('*') && !before.endsWith('**')
      && (m = after.match(/^([^*\s](?:[^*]*[^*\s])?)\*\*(?!\*)/))) {
    mark = schema.marks.strong; open = 1; close = 2;
  } else return false;
  const end = from + m[1].length;
  const tr = state.tr.delete(end, end + close).addMark(from, end, mark.create());
  if (open) tr.delete(from - open, from);
  view.dispatch(tr.scrollIntoView());
  return true;
}}});

// "[ ] " or "[x] " makes a to-do, also at the start of a bullet item.
const todoRule = new InputRule(/^\s*\[([ xX]?)\]\s$/, (state, match, start, end) => {
  const checked = match[1].toLowerCase() === 'x';
  const tr = state.tr.delete(start, end);
  const $start = tr.doc.resolve(start);
  const item = $start.depth >= 2 && $start.node(-1).type === list_item && $start.index(-1) === 0;
  if (item) {
    // A numbered list holds no to-dos: it becomes a bullet list.
    if ($start.node(-2).type === ordered_list) cmd.setListType(tr, $start.before(-2), bullet_list);
    return tr.setNodeMarkup($start.before(-1), null, {checked});
  }
  const range = $start.blockRange();
  const wrapping = range && findWrapping(range, bullet_list);
  if (!wrapping) return null;
  tr.wrap(range, wrapping);
  const $in = tr.doc.resolve(tr.mapping.map(start));
  for (let d = $in.depth; d > 0; d--) {
    if ($in.node(d).type === list_item) return tr.setNodeMarkup($in.before(d), null, {checked});
  }
  return tr;
});

// // where a word starts types today's date, as in Confluence; a // after
// other text, as in https://, stays.
const dateRule = new InputRule(/(?:^|\s)(\/\/)$/, (state, match, start, end) => {
  if (state.doc.resolve(start).parent.type.spec.code) return null;
  return state.tr.insertText(today(), end - 2, end);
});

const dividerRule = new InputRule(/^---$/, (state, match, start, end) => {
  const $start = state.doc.resolve(start);
  if ($start.parent.type !== paragraph || $start.parent.content.size !== 3) return null;
  const tr = state.tr.replaceWith($start.before(), $start.after(),
    [horizontal_rule.create(), paragraph.create()]);
  return tr.setSelection(TextSelection.create(tr.doc, $start.before() + 2));
});

// Typed Markdown is two steps in the history, as in Confluence: what was
// typed goes in as typed, and then the rule makes something of it. Ctrl+Z
// takes the rule back and leaves the text as typed, `//` or `**bold**`, and
// Redo makes it of it again. A rule's handler sees the text as typed in the
// note, the last character too: it is the range from start to end that it
// makes something of. A rule is a step of its own, and what is typed next
// another.
const ruleMade = new PluginKey('ruleMade');
const ownStep = rule => new InputRule(rule.match, (state, match, start, end) => {
  const tr = rule.handler(state, match, start, end);
  return tr && closeHistory(tr).setMeta(ruleMade, true);
}, {inCode: rule.inCode, inCodeMark: rule.inCodeMark});

const ruleList = [
  wrappingInputRule(/^\s*[-*]\s$/, bullet_list),
  // A new numbered list, not joined to one right before it.
  wrappingInputRule(/^1\.\s$/, ordered_list, null, () => false),
  todoRule,
  wrappingInputRule(/^>\s$/, blockquote),
  textblockTypeInputRule(/^#{1,6}\s$/, heading),
  textblockTypeInputRule(/^```$/, code_block),
  dividerRule,
  dateRule,
  markRule(/(?<![*\\])\*\*([^*\s](?:[^*]*[^*\s])?)\*\*$/, schema.marks.strong),
  markRule(/(?<![`\\])`([^`]+)`$/, schema.marks.code),
  linkRule,
  noteLinkRule,
].map(ownStep);

// The library's plugin stays for what is typed in a composing (Korean) input:
// it makes something of it once the composition ends, when the text is in
// the note already. The plugin after it does the rest, as the library does
// but with the text typed in first.
const rules = inputRules({rules: ruleList});

const typedRules = new Plugin({
  props: {handleTextInput(view, from, to, text) {
    if (view.composing) return false;
    const {state} = view;
    const $from = state.doc.resolve(from);
    const before = $from.parent.textBetween(Math.max(0, $from.parentOffset - 500), $from.parentOffset, null, '\ufffc');
    const typed = state.tr.insertText(text, from, to);
    typed.setSelection(TextSelection.create(typed.doc, from + text.length));
    const made = state.apply(typed);
    for (const rule of ruleList) {
      if (!rule.inCodeMark && $from.marks().some(m => m.type.spec.code)) continue;
      if ($from.parent.type.spec.code) {
        if (!rule.inCode) continue;
      } else if (rule.inCode === 'only') continue;
      const match = rule.match.exec(before + text);
      if (!match || match[0].length < text.length) continue;
      const start = from - (match[0].length - text.length);
      if (!rule.handler(made, match, start, from + text.length)) continue;
      view.dispatch(typed);
      const tr = rule.handler(view.state, match, start, from + text.length);
      if (tr) view.dispatch(tr);
      return true;
    }
    return false;
  }},
  // What is typed next is a step of its own, not part of the rule's.
  appendTransaction: (trs, _old, state) => trs.some(tr => tr.getMeta(ruleMade)) ? closeHistory(state.tr) : null,
});

// --- Keys ------------------------------------------------------------------

// Enter on an empty line of an expand makes another line in it, as in
// Confluence; the default would take the line out of the expand.
function enterInExpand(state, dispatch) {
  const {$cursor} = state.selection;
  if (!$cursor || $cursor.parent.type !== paragraph || $cursor.parent.content.size) return false;
  if ($cursor.depth < 2 || $cursor.node(-1).type !== expand) return false;
  return splitBlock(state, dispatch);
}

// Up and Down out of a code block's first or last line go to the line
// above or below it, which WebKit does not do by itself; onto a divider
// there, they select it, as from any other line or a table.
function outOfCode(dir) {
  return (state, dispatch) => {
    const {$cursor} = state.selection;
    if (!$cursor || $cursor.parent.type !== code_block) return false;
    const text = $cursor.parent.textContent;
    const rest = dir === 'down' ? text.slice($cursor.parentOffset) : text.slice(0, $cursor.parentOffset);
    if (rest.includes('\n')) return false;
    const pos = dir === 'down' ? $cursor.after() : $cursor.before();
    const $pos = state.doc.resolve(pos);
    const beside = dir === 'down' ? $pos.nodeAfter : $pos.nodeBefore;
    const sel = beside && beside.type === horizontal_rule
      ? NodeSelection.create(state.doc, dir === 'down' ? pos : pos - beside.nodeSize)
      : Selection.findFrom($pos, dir === 'down' ? 1 : -1, true);
    if (!sel) return false;
    if (dispatch) dispatch(state.tr.setSelection(sel).scrollIntoView());
    return true;
  };
}

// Shift+Down on a code block's last line takes the selection to the end of
// that line, and Shift+Up on its first line to its start, as on any line
// with no line past it in the block; only the next press goes on out of the
// block. WebKit took it on past a divider below, into the line after it.
// The code block holding pos, as its pre in the page.
function codeAt(view, pos) {
  const {node} = view.domAtPos(pos);
  const el = node.nodeType === 1 ? node : node.parentElement;
  return el && el.closest('pre');
}

// What a vertical move of the selection does, run with the code blocks it
// starts and ends in kept scrolled sideways where they were: taking whole
// lines, the view stays on them, not on the end of the longest.
function keepingScrollX(view, run) {
  if (!view) return run();
  const {from, to} = view.state.selection;
  const pres = [...new Set([codeAt(view, from), codeAt(view, to)].filter(Boolean))];
  const kept = pres.map(pre => [pre, pre.scrollLeft]);
  const done = run();
  const restore = () => kept.forEach(([pre, x]) => { pre.scrollLeft = x; });
  restore();
  requestAnimationFrame(restore);
  return done;
}

function extendInCode(dir) {
  return (state, dispatch, view) => keepingScrollX(view, () => extendCode(dir, state, dispatch));
}

function extendCode(dir, state, dispatch) {
  const sel = state.selection;
  if (!(sel instanceof TextSelection)) return false;
  const $head = sel.$head;
  if ($head.parent.type !== code_block) return false;
  const text = $head.parent.textContent;
  const rest = dir === 'down' ? text.slice($head.parentOffset) : text.slice(0, $head.parentOffset);
  if (rest.includes('\n')) return false;
  const edge = dir === 'down' ? $head.end() : $head.start();
  if ($head.pos === edge) return false;
  if (dispatch) dispatch(state.tr.setSelection(TextSelection.create(state.doc, sel.anchor, edge)).scrollIntoView());
  return true;
}

// Shift+Down on the last line before a divider takes the divider in and
// stops at the start of the line after it; Shift+Up, the same upward, at the
// end of the line before it: a divider is a line of its own, as Down
// selects it. WebKit went on past it into that line, as far as the line it
// came from was wide.
function extendPastDivider(dir) {
  return (state, dispatch, view) => keepingScrollX(view, () => extendDivider(dir, state, dispatch, view));
}

function extendDivider(dir, state, dispatch, view) {
  const sel = state.selection;
  if (!(sel instanceof TextSelection) || !view || !view.endOfTextblock(dir)) return false;
  const $head = sel.$head;
  let $edge = state.doc.resolve(dir === 'down' ? $head.after() : $head.before());
  // Out of the blocks the line ends, as an item, to what is beside them.
  while ($edge.depth > 0 && !(dir === 'down' ? $edge.nodeAfter : $edge.nodeBefore)) {
    $edge = state.doc.resolve(dir === 'down' ? $edge.after() : $edge.before());
  }
  const beside = dir === 'down' ? $edge.nodeAfter : $edge.nodeBefore;
  if (!beside || beside.type !== horizontal_rule) return false;
  const past = dir === 'down' ? $edge.pos + beside.nodeSize : $edge.pos - beside.nodeSize;
  // A collapsed code block past it is a line of its own too: the end stops
  // at its edge, not taking it in (extendOverCollapsed()).
  const $past = state.doc.resolve(past);
  const then = dir === 'down' ? $past.nodeAfter : $past.nodeBefore;
  const next = then && isCollapsed(then) ? $past : Selection.findFrom($past, dir === 'down' ? 1 : -1, true);
  if (!next) return false;
  const head = next instanceof Selection ? next.head : next.pos;
  if (dispatch) dispatch(state.tr.setSelection(TextSelection.create(state.doc, sel.anchor, head)).scrollIntoView());
  return true;
}

// The cursor right after a block, at pos: on the line there, or, with no
// line there, as before a divider, another block, or an expand's end, on an
// empty line made there, the plain text cursor on it. The line stays once
// anything is typed or done on it; left as it is, it goes (tempLinePlugin).
// A gap cursor, Confluence's way, drew a line where the text cursor should
// be, beside it, or nowhere.
const tempKey = new PluginKey('tempLine');

function cursorAfter(state, dispatch, pos) {
  const next = state.doc.resolve(pos).nodeAfter;
  if (next && (next.type === paragraph || next.type === heading)) {
    if (dispatch) dispatch(state.tr.setSelection(TextSelection.create(state.doc, pos + 1)).scrollIntoView());
    return true;
  }
  if (dispatch) dispatch(tempLineAt(state, pos));
  return true;
}

// An empty line made at pos, with the cursor on it, that goes again if
// left as it is. One made before it, still empty, goes now: it was left
// for this one, as Left twice from between two collapsed blocks first in a
// note, and was left behind.
function tempLineAt(state, pos) {
  const tr = state.tr;
  const old = tempKey.getState(state);
  const oldLine = old == null ? null : state.doc.nodeAt(old);
  if (oldLine && oldLine.type === paragraph && !oldLine.content.size) tr.delete(old, old + oldLine.nodeSize);
  const at = tr.mapping.map(pos);
  tr.insert(at, paragraph.create());
  tr.setSelection(TextSelection.create(tr.doc, at + 1));
  return tr.setMeta(tempKey, at).setMeta('addToHistory', false).scrollIntoView();
}

const tempLinePlugin = new Plugin({
  key: tempKey,
  state: {
    init: () => null,
    apply(tr, pos) {
      const meta = tr.getMeta(tempKey);
      if (meta !== undefined) return meta;
      // Anything done to the note keeps the line: it is the user's now.
      return pos == null || tr.docChanged ? null : pos;
    },
  },
  appendTransaction(_trs, _old, state) {
    const pos = tempKey.getState(state);
    if (pos == null) return null;
    const node = state.doc.nodeAt(pos);
    if (!node || node.type !== paragraph || node.content.size) return state.tr.setMeta(tempKey, null);
    const {from, to} = state.selection;
    if (from > pos && to < pos + node.nodeSize) return null;
    return state.tr.delete(pos, pos + node.nodeSize).setMeta(tempKey, null).setMeta('addToHistory', false);
  },
});

// The cursor right before a block, at pos, the way cursorAfter() puts it
// after one: with a line before it, Left goes there by itself; with none, as
// after another block, an expand's title, or at the note's start, an empty
// line is made there, which goes again if left as it is.
function cursorBefore(state, dispatch, pos) {
  const prev = state.doc.resolve(pos).nodeBefore;
  if (prev && (prev.type === paragraph || prev.type === heading)) return false;
  if (dispatch) dispatch(tempLineAt(state, pos));
  return true;
}

// Over collapsed code blocks beside the caret's line (codefold.js), whose
// code is never where the caret is. Left and Right go over one, to the line
// past it; Up and Down over all that follow one another, as one row each,
// to the next line there. Where no line is, one is made, empty, that goes
// again if left as it is, as at a code block's edge: so a line can be
// written between two collapsed blocks, or above one first in a note.
function overCollapsed(dir, key) {
  return (state, dispatch, view) => {
    const {$cursor} = state.selection;
    if (!$cursor || !view || !view.endOfTextblock(key)) return false;
    const block = collapsedBeside($cursor, dir);
    if (!block) return false;
    const vertical = key === 'up' || key === 'down';
    return pastCollapsed(state, dispatch, dir > 0 ? block.pos + block.node.nodeSize : block.pos, dir, vertical);
  };
}

// From edge, with collapsed code blocks beyond it in dir: past all that
// follow one another (vertical), to the line there, onto a divider as from
// any line, into a block of another kind, or else on an empty line made.
function pastCollapsed(state, dispatch, edge, dir, vertical) {
  const beyond = pos => { const $p = state.doc.resolve(pos); return dir > 0 ? $p.nodeAfter : $p.nodeBefore; };
  while (vertical && beyond(edge) && isCollapsed(beyond(edge))) edge += dir * beyond(edge).nodeSize;
  const next = beyond(edge);
  if (next && (next.type === paragraph || next.type === heading)) {
    if (dispatch) dispatch(state.tr.setSelection(TextSelection.create(state.doc, edge + dir)).scrollIntoView());
    return true;
  }
  const into = vertical && next && (next.type === horizontal_rule
    ? NodeSelection.create(state.doc, dir > 0 ? edge : edge - next.nodeSize)
    : Selection.findFrom(state.doc.resolve(edge), dir, true));
  if (into) {
    if (dispatch) dispatch(state.tr.setSelection(into).scrollIntoView());
    return true;
  }
  return dir > 0 ? cursorAfter(state, dispatch, edge) : cursorBefore(state, dispatch, edge);
}

// Up or Down on a divider selected, with collapsed code blocks past it, or
// the last or first of an expand's, beyond its edge: the browser went into
// the code of the nearest, unseen, where the caret was lost and what was
// typed went nowhere. It goes as from a line there.
function pastSelectedDivider(dir) {
  return (state, dispatch) => {
    const sel = state.selection;
    if (!(sel instanceof NodeSelection) || sel.node.type !== horizontal_rule) return false;
    const edge = dir > 0 ? sel.to : sel.from;
    const $edge = state.doc.resolve(edge);
    const next = dir > 0 ? $edge.nodeAfter : $edge.nodeBefore;
    if (next && isCollapsed(next)) return pastCollapsed(state, dispatch, edge, dir, true);
    // Else where the browser would go: into a collapsed block's code, in
    // an expand, say, it is the block past which the caret goes.
    const found = Selection.findFrom($edge, dir, true);
    const block = found instanceof TextSelection && collapsedAround(state.doc, found.head);
    if (!block) return false;
    return pastCollapsed(state, dispatch, dir > 0 ? block.pos : block.pos + block.node.nodeSize, dir, true);
  };
}

// Out of a code block's title by the keys, to the line above (dir -1) or
// below it, as from the block selected, collapsed (overSelectedCollapsed());
// an open block's Down, or Right at the end, goes into its code.
function leaveTitle(view, pos, dir) {
  view.focus();
  const {state} = view;
  const node = state.doc.nodeAt(pos);
  if (!node || node.type !== code_block) return;
  const dispatch = tr => view.dispatch(tr);
  if (isCollapsed(node)) {
    view.dispatch(state.tr.setSelection(NodeSelection.create(state.doc, pos)));
    overSelectedCollapsed(dir)(view.state, dispatch, view);
  } else if (dir > 0) {
    view.dispatch(state.tr.setSelection(TextSelection.create(state.doc, pos + 1)).scrollIntoView());
  } else {
    const prev = state.doc.resolve(pos).nodeBefore;
    if (prev && (prev.type === paragraph || prev.type === heading)) {
      view.dispatch(state.tr.setSelection(TextSelection.create(state.doc, pos - 1)).scrollIntoView());
    } else {
      cursorBefore(state, dispatch, pos);
    }
  }
}

// Shift+Up or Down from a line beside collapsed code blocks, or from
// between two: the selection's end goes over all that follow one another,
// as Up and Down go, to the edge of the line past them, or to their own
// edge when no line is there. The browser, seeing no text in them, went on
// into what came after, and took a code block's first line with them. An
// end at such an edge, beside a block that is not collapsed, goes on into
// the text of the block, where the browser loses its way.
function extendOverCollapsed(dir, key) {
  return (state, dispatch, view) => {
    const sel = state.selection;
    if (!(sel instanceof TextSelection) || !view) return false;
    const $head = sel.$head;
    let block;
    if ($head.parent.inlineContent) {
      if (!view.endOfTextblock(key)) return false;
      block = collapsedBeside($head, dir);
    } else {
      const node = dir > 0 ? $head.nodeAfter : $head.nodeBefore;
      if (!node) return true;
      if (!isCollapsed(node)) {
        // A table is taken whole, as a line, to the edge past it: its
        // cells took a selection from outside as only those it reached.
        const past = dir > 0 ? $head.pos + node.nodeSize : $head.pos - node.nodeSize;
        const into = node.type.name === 'table' ? edgeOrLine(state.doc, past, dir) : Selection.findFrom($head, dir, true)?.head;
        if (into != null && dispatch) {
          dispatch(state.tr.setSelection(TextSelection.create(state.doc, sel.anchor, into)).scrollIntoView());
        }
        return true;
      }
      block = {pos: dir > 0 ? $head.pos : $head.pos - node.nodeSize, node};
    }
    if (!block) return false;
    const beyond = pos => { const $p = state.doc.resolve(pos); return dir > 0 ? $p.nodeAfter : $p.nodeBefore; };
    let edge = dir > 0 ? block.pos + block.node.nodeSize : block.pos;
    while (beyond(edge) && isCollapsed(beyond(edge))) edge += dir * beyond(edge).nodeSize;
    const head = edgeOrLine(state.doc, edge, dir);
    if (dispatch) dispatch(state.tr.setSelection(TextSelection.create(state.doc, sel.anchor, head)).scrollIntoView());
    return true;
  };
}

// Past a block, at edge: into the line there, at its near edge, or the
// edge itself when no line is there.
function edgeOrLine(doc, edge, dir) {
  const $edge = doc.resolve(edge);
  const next = dir > 0 ? $edge.nodeAfter : $edge.nodeBefore;
  return next && (next.type === paragraph || next.type === heading) ? edge + dir : edge;
}

// Ctrl+Home in a note that starts with a collapsed code block: the cursor
// goes above it, on an empty line made there, as Up from below puts it; with
// Shift, the selection takes it in, to the note's start. The browser,
// finding no text in it, left the cursor where it was.
function toNoteStart(extend) {
  return (state, dispatch) => {
    const first = state.doc.firstChild;
    if (!first || !isCollapsed(first)) return false;
    if (dispatch) {
      dispatch(extend ? state.tr.setSelection(TextSelection.create(state.doc, state.selection.anchor, 0)).scrollIntoView()
        : tempLineAt(state, 0));
    }
    return true;
  };
}

// An arrow on a collapsed code block selected, by Backspace or Delete
// beside it: over it, as the caret goes over it from a line: after it
// (Right, Down), onto the line there or an empty one made between it and the
// next block; before it (Left, Up) likewise. The browser took the selection
// on into the next collapsed block, and the caret went on past it too.
function overSelectedCollapsed(dir) {
  return (state, dispatch) => {
    const sel = state.selection;
    if (!(sel instanceof NodeSelection) || !isCollapsed(sel.node)) return false;
    if (dir > 0) return cursorAfter(state, dispatch, sel.to);
    const prev = state.doc.resolve(sel.from).nodeBefore;
    if (prev && (prev.type === paragraph || prev.type === heading)) {
      if (dispatch) dispatch(state.tr.setSelection(TextSelection.create(state.doc, sel.from - 1)).scrollIntoView());
      return true;
    }
    return cursorBefore(state, dispatch, sel.from);
  };
}

// Left or Right on a selection whose end is at a block's edge, with no line
// there, as beside a collapsed code block: the cursor goes to that end on
// an empty line made there, as Left and Right over the block put it. The
// browser put it back at the selection's other end, or into a line near.
function collapseToEdge(dir) {
  return (state, dispatch) => {
    const sel = state.selection;
    if (sel.empty || !(sel instanceof TextSelection)) return false;
    const $end = dir > 0 ? sel.$to : sel.$from;
    if ($end.parent.inlineContent) return false;
    if (dispatch) dispatch(tempLineAt(state, $end.pos));
    return true;
  };
}

// Left at the very start of a code block, a table, or an expand: the way to
// write above it where no line comes before, as between two expands.
function leftOutOfBlock(state, dispatch) {
  const {$cursor} = state.selection;
  if (!$cursor || $cursor.parentOffset) return false;
  for (let d = $cursor.depth; d > 0; d--) {
    const type = $cursor.node(d).type;
    if (type !== code_block && type !== expand && type.name !== 'table') continue;
    const first = Selection.findFrom(state.doc.resolve($cursor.start(d)), 1, true);
    if (!first || first.head !== $cursor.pos) return false;
    return cursorBefore(state, dispatch, $cursor.before(d));
  }
  return false;
}

// Right at the very end of an expand's last line goes after the expand, as
// at the end of a folded expand's title, which is all it shows. At the end
// of an open one's title, it goes onto its first line, made when a block, as
// a code block or a divider, comes first.
function rightOutOfExpand(state, dispatch, view) {
  const {$cursor} = state.selection;
  if (!$cursor || !view || !view.endOfTextblock('right')) return false;
  for (let d = $cursor.depth; d > 0; d--) {
    if ($cursor.node(d).type !== expand) continue;
    if (d === $cursor.depth - 1 && $cursor.parent.type === expand_title) {
      return cursorAfter(state, dispatch, $cursor.node(d).attrs.open ? $cursor.after() : $cursor.after(d));
    }
    const last = Selection.findFrom(state.doc.resolve($cursor.end(d)), -1, true);
    if (!last || last.head !== $cursor.pos) return false;
    return cursorAfter(state, dispatch, $cursor.after(d));
  }
  return false;
}

// Right at the very end of a code block: the way to write below it where
// no line follows.
function rightOutOfCode(state, dispatch) {
  const {$cursor} = state.selection;
  if (!$cursor || $cursor.parent.type !== code_block
      || $cursor.parentOffset !== $cursor.parent.content.size) return false;
  return cursorAfter(state, dispatch, $cursor.after());
}

// Right at the very end of a table, in its last cell, puts the cursor after
// the table: the way to write below a table where no line follows, as at
// the end of an expand, which Down leaves.
function rightOutOfTable(state, dispatch, view) {
  const {$cursor} = state.selection;
  if (!$cursor || !view || !view.endOfTextblock('right')) return false;
  for (let d = $cursor.depth; d > 0; d--) {
    if ($cursor.node(d).type.name !== 'table') continue;
    // Only at the end of the table's last cell's last line.
    const last = Selection.findFrom(state.doc.resolve($cursor.end(d)), -1, true);
    if (!last || last.head !== $cursor.pos) return false;
    return cursorAfter(state, dispatch, $cursor.after(d));
  }
  return false;
}

// Backspace at the start of an expand's title takes the expand away and
// keeps what it holds.
function unwrapExpand(state, dispatch) {
  const {$cursor} = state.selection;
  if (!$cursor || $cursor.parent.type !== expand_title || $cursor.parentOffset) return false;
  if (dispatch) {
    const found = cmd.ancestor(state, expand);
    const title = $cursor.parent;
    const blocks = [];
    if (title.content.size) blocks.push(paragraph.create(null, title.content));
    found.node.forEach((child, _, i) => { if (i > 0) blocks.push(child); });
    const tr = state.tr.replaceWith(found.pos, found.pos + found.node.nodeSize, blocks);
    tr.setSelection(TextSelection.near(tr.doc.resolve(found.pos + 1)));
    dispatch(tr.scrollIntoView());
  }
  return true;
}

// Backspace or Delete over a selection that ends at an expand's title
// start deletes what comes before the expand (rangeBeforeTitle()).
function deleteBeforeTitle(state, dispatch) {
  const range = cmd.rangeBeforeTitle(state);
  if (!range) return false;
  if (dispatch) {
    const tr = state.tr.delete(range.from, range.to);
    tr.setSelection(TextSelection.near(tr.doc.resolve(tr.mapping.map(range.from, -1)), -1));
    dispatch(tr.scrollIntoView());
  }
  return true;
}

// Typing over such a selection puts the text before the expand. Korean,
// composed by the input method, goes past handleTextInput: the selection is
// taken away as composing starts, so it is composed where the cursor is
// left, rather than over the title, which it pulled out of the expand.
function clearBeforeTitle(view) {
  const {state} = view;
  const range = cmd.rangeBeforeTitle(state);
  if (!range) return;
  const tr = state.tr;
  if (range.whole) {
    tr.replaceWith(range.from, range.to, paragraph.create());
    tr.setSelection(TextSelection.create(tr.doc, range.from + 1));
  } else {
    tr.delete(range.from, range.to);
    tr.setSelection(TextSelection.create(tr.doc, range.from));
  }
  view.dispatch(tr);
}

const typingBeforeTitle = new Plugin({props: {
  handleDOMEvents: {
    keydown(view, event) {
      if (event.keyCode === 229 || event.key === 'Process') clearBeforeTitle(view);
      return false;
    },
    compositionstart(view) { clearBeforeTitle(view); return false; },
    beforeinput(view, event) {
      if (event.inputType === 'insertCompositionText') clearBeforeTitle(view);
      return false;
    },
  },
  handleTextInput(view, from, to, text) {
  const {state} = view;
  const range = cmd.rangeBeforeTitle(state);
  if (!range || from !== state.selection.from || to !== state.selection.to) return false;
  const tr = state.tr;
  if (range.whole) {
    tr.replaceWith(range.from, range.to, paragraph.create(null, schema.text(text)));
    tr.setSelection(TextSelection.create(tr.doc, range.from + 1 + text.length));
  } else {
    tr.insertText(text, range.from, range.to);
    tr.setSelection(TextSelection.create(tr.doc, range.from + text.length));
  }
  view.dispatch(tr.scrollIntoView());
  return true;
}}});

// Delete at the end of an expand's title takes away an empty first line
// below it, as Backspace there does (backspaceAtExpandStart()); else it
// does nothing: it selected the first line, which typing then replaced,
// unseen when the expand is folded.
function deleteAtTitleEnd(state, dispatch) {
  const {$cursor} = state.selection;
  if (!$cursor || $cursor.parent.type !== expand_title
      || $cursor.parentOffset !== $cursor.parent.content.size) return false;
  const box = $cursor.node(-1);
  const first = box.child(1);
  if (box.attrs.open && box.childCount > 2 && first.type === paragraph && !first.content.size && dispatch) {
    const at = $cursor.after();
    dispatch(state.tr.delete(at, at + first.nodeSize).scrollIntoView());
  }
  return true;
}

// An expand's edge is a wall for Backspace and Delete: what is outside
// never goes into it, nor its lines out, as a heading, a line, a quote, or
// code after an expand went in (and Confluence takes a line in). They move
// the cursor over the edge instead, taking an empty line there away; an
// expand's folded lines, unseen, are never changed.

// The end of the last line an expand shows: its last line's, or its
// title's when folded.
function shownEnd(doc, pos) {
  const box = doc.nodeAt(pos);
  if (!box.attrs.open) return pos + 2 + box.child(0).content.size;
  const last = Selection.findFrom(doc.resolve(pos + box.nodeSize - 1), -1, true);
  return last ? last.head : pos + 2 + box.child(0).content.size;
}

// Backspace at the very start of what comes right after an expand goes to
// the end of the expand's last line shown, taking an empty line away; a
// collapsed code block last in it is selected, as Backspace right after one
// selects it (selectCollapsed()), where the cursor went on to the title. A
// list item leaves its list first, and empty code becomes a line, as
// anywhere (backspaceInItem(), backspaceInEmptyCode()).
function backspaceAfterExpand(state, dispatch) {
  const {$cursor} = state.selection;
  if (!$cursor || $cursor.parentOffset || $cursor.depth < 1) return false;
  let d = $cursor.depth;
  while (d > 1 && $cursor.index(d - 1) === 0) d--;
  const start = $cursor.before(d);
  const before = state.doc.resolve(start).nodeBefore;
  if (!before || before.type !== expand) return false;
  if (dispatch) {
    const tr = state.tr;
    const line = $cursor.parent;
    if (d === $cursor.depth && line.type === paragraph && !line.content.size) tr.delete(start, $cursor.after());
    const last = before.attrs.open && before.lastChild;
    tr.setSelection(last && isCollapsed(last) ? NodeSelection.create(tr.doc, start - 1 - last.nodeSize)
      : TextSelection.create(tr.doc, shownEnd(tr.doc, start - before.nodeSize)));
    dispatch(tr.scrollIntoView());
  }
  return true;
}

// Delete at the very end of a line: right above an expand, it goes to the
// start of the expand's title (it selected the whole expand, unseen, which
// typing replaced; Confluence does so for English, while Korean went into
// it); at the end of an expand's last line, to the start of what follows
// the expand, or a divider there is selected, as arrows select one.
function deleteAtExpandEdge(state, dispatch) {
  const {$cursor} = state.selection;
  if (!$cursor || $cursor.parentOffset !== $cursor.parent.content.size || $cursor.depth < 1) return false;
  let $after = state.doc.resolve($cursor.after());
  let left = false;
  while (!$after.nodeAfter && $after.depth > 0) {
    if ($after.parent.type === expand) left = true;
    $after = state.doc.resolve($after.after());
  }
  const next = $after.nodeAfter;
  if (!next || (next.type !== expand && !left)) return false;
  if (dispatch) {
    const tr = state.tr;
    const at = $after.pos;
    if (next.type === expand) {
      const empty = $cursor.parent.type === paragraph && !$cursor.parent.content.size
        && $cursor.node(-1).childCount > 1 && at === $cursor.after();
      if (empty) tr.delete($cursor.before(), $cursor.after());
      tr.setSelection(TextSelection.create(tr.doc, tr.mapping.map(at) + 2));
    } else if (next.type === paragraph && !next.content.size) {
      tr.delete(at, at + next.nodeSize);
    } else if (next.type === horizontal_rule) {
      tr.setSelection(NodeSelection.create(tr.doc, at));
    } else {
      tr.setSelection(Selection.findFrom(tr.doc.resolve(at), 1, true) || tr.selection);
    }
    dispatch(tr.scrollIntoView());
  }
  return true;
}

const keys = keymap({
  'Mod-z': undo, 'Mod-y': redo, 'Shift-Mod-z': redo,
  'Mod-b': cmd.toggleBold,
  'Mod-h': cmd.toggleHeading,
  'Mod-e': cmd.toggleInlineCode,
  'Mod-7': cmd.toggleNumbered,
  'Mod-8': cmd.toggleBullet,
  'Mod-9': cmd.toggleChecklist,
  'Shift-Mod-e': cmd.toggleCodeBlock,
  'Mod-Enter': chainCommands(cmd.toggleTodos, cmd.toggleExpandAtTitle),
  'Tab': chainCommands(cmd.indentCode(1), cmd.indentItemInCell, cmd.nextCellOrRow, cmd.indentItem, cmd.indentText(1)),
  'Shift-Tab': chainCommands(cmd.indentCode(-1), cmd.outdentItemInCell, goToNextCell(-1), cmd.outdentItem, cmd.indentText(-1)),
  'Escape': cmd.leaveTable,
  'Enter': chainCommands(cmd.toggleExpandAtTitle, cmd.splitItem, enterInExpand),
  'Shift-Enter': cmd.lineBreak,
  'ArrowDown': chainCommands(overSelectedCollapsed(1), pastSelectedDivider(1), outOfCode('down'), overCollapsed(1, 'down')),
  'Shift-ArrowDown': chainCommands(extendInCode('down'), extendOverCollapsed(1, 'down'), extendPastDivider('down')),
  'Shift-ArrowUp': chainCommands(extendInCode('up'), extendOverCollapsed(-1, 'up'), extendPastDivider('up')),
  'Mod-Home': toNoteStart(false),
  'Shift-Mod-Home': toNoteStart(true),
  'ArrowRight': chainCommands(overSelectedCollapsed(1), collapseToEdge(1), rightOutOfCode, rightOutOfTable, rightOutOfExpand, overChip(1), overCollapsed(1, 'right')),
  'ArrowLeft': chainCommands(overSelectedCollapsed(-1), collapseToEdge(-1), leftOutOfBlock, overChip(-1), overCollapsed(-1, 'left')),
  'Shift-ArrowLeft': overChip(-1, true),
  'Shift-ArrowRight': overChip(1, true),
  'ArrowUp': chainCommands(overSelectedCollapsed(-1), pastSelectedDivider(-1), outOfCode('up'), overCollapsed(-1, 'up')),
  'Backspace': chainCommands(deleteChip(-1), selectCollapsed(-1), deleteBeforeTitle, cmd.backspaceInItem, unwrapExpand, cmd.backspaceInEmptyCode,
    cmd.backspaceAtExpandStart, backspaceAfterExpand, cmd.backspaceAfterList, cmd.backspaceAfterTable),
  'Delete': chainCommands(deleteChip(1), selectCollapsed(1), deleteBeforeTitle, cmd.deleteInItem, deleteAtTitleEnd, deleteAtExpandEdge),
});

// --- The view --------------------------------------------------------------

// A divider or a collapsed code block in a selection is drawn as selected,
// as it has no text shown for the selection's color to show on: a
// collapsed block selected by Backspace or Delete beside it, or taken
// whole by a selection, was not seen to be.
//
// A selection with an end between blocks, as one whose end stays at a
// collapsed block's edge, has its text drawn selected here too: WebKit,
// given an end there, drew the color on none of it, and a line taken in
// looked left out. Only once the button is up: drawn while a drag went on,
// it changed the text under the browser's own selection, which then lost
// where the drag started.
const betweenBlocks = sel => sel instanceof TextSelection && !sel.empty
  && (!sel.$from.parent.inlineContent || !sel.$to.parent.inlineContent);
const pressedKey = new PluginKey('pressed');

const dividersSelected = new Plugin({
  key: pressedKey,
  state: {
    init: () => false,
    apply: (tr, pressed) => { const meta = tr.getMeta(pressedKey); return meta === undefined ? pressed : meta; },
  },
  view(view) {
    const doc = view.dom.ownerDocument;
    const set = pressed => () => {
      if (pressedKey.getState(view.state) !== pressed) view.dispatch(view.state.tr.setMeta(pressedKey, pressed));
    };
    const down = set(true), up = set(false);
    doc.addEventListener('mousedown', down, true);
    doc.addEventListener('mouseup', up, true);
    return {destroy: () => { doc.removeEventListener('mousedown', down, true); doc.removeEventListener('mouseup', up, true); }};
  },
  props: {
    decorations(state) {
      const {from, to, empty} = state.selection;
      if (empty) return null;
      const drawText = betweenBlocks(state.selection) && !pressedKey.getState(state);
      const decos = [];
      state.doc.nodesBetween(from, to, (node, pos) => {
        if ((node.type === horizontal_rule || isCollapsed(node)) && pos >= from && pos + node.nodeSize <= to) {
          decos.push(Decoration.node(pos, pos + node.nodeSize, {class: 'in-selection'}));
        }
        if (isCollapsed(node)) return false;
        if (drawText && node.isTextblock) {
          const start = Math.max(from, pos + 1), end = Math.min(to, pos + node.nodeSize - 1);
          if (end > start) decos.push(Decoration.inline(start, end, {class: 'drawn-selected'}));
          return false;
        }
        return true;
      });
      return decos.length ? DecorationSet.create(state.doc, decos) : null;
    },
    attributes: state => (betweenBlocks(state.selection) && !pressedKey.getState(state) ? {class: 'selection-drawn'} : {}),
  },
});

// A new note says what it takes: shown while the note is one empty line.
const PLACEHOLDER = 'Type, or / for commands';
const placeholder = new Plugin({props: {decorations(state) {
  const doc = state.doc;
  if (doc.childCount !== 1 || doc.firstChild.type !== paragraph || doc.firstChild.content.size) return null;
  return DecorationSet.create(doc, [Decoration.node(0, doc.firstChild.nodeSize, {class: 'empty', 'data-placeholder': PLACEHOLDER})]);
}}});

// A click into a note that did not have the focus puts the cursor where it
// was clicked, which the editor hears of from selectionchange. On a busy
// computer that came later than the 20 ms after which ProseMirror, focused,
// puts the cursor back where it last knew it, and typing went there. The
// clicked place is read before that, as soon as the click has placed it.
function keepClickedCaret(view) {
  let pressing = false;
  view.dom.addEventListener('mousedown', () => {
    pressing = true;
    setTimeout(() => { pressing = false; }, 0);
  }, true);
  view.dom.addEventListener('focus', () => {
    if (pressing) setTimeout(() => { if (view.docView && view.hasFocus()) view.domObserver.flush(); }, 0);
  });
}

// When a click or the focus ends a syllable still being composed, WebKit
// puts it in as it ends the composition, and ibus, answering each key in
// turn (main.py), then commits the same syllable again, outside any
// composition: 하 clicked became 하하. That second one is dropped.
function dropRecommit(dom) {
  let ended = null;
  dom.addEventListener('compositionstart', () => { ended = null; }, true);
  dom.addEventListener('compositionend', event => {
    ended = event.data ? {data: event.data, time: event.timeStamp} : null;
  }, true);
  dom.addEventListener('beforeinput', event => {
    if (event.inputType !== 'insertFromComposition' || !ended) return;
    const again = event.data === ended.data && event.timeStamp - ended.time < 300;
    ended = null;
    if (again) event.preventDefault();
  }, true);
}

// Whether the note is locked (lock()): no change to its content goes in.
let locked = false;
const lockPlugin = new Plugin({filterTransaction: tr => !(locked && tr.docChanged)});

export function createEditor(place, {onChange, onOpenLink, onFocus, onCopy, onRun, onStop, onRunsGone, onSlashKey, onNotePickKey, onClipboard}) {
  // Copy, cut, and paste go to the app, which puts Markdown on the
  // clipboard; handled here, in turn with the keys before them, so a copy
  // right after Ctrl+A copies what it selected.
  const clipboardKeys = keymap({
    'Mod-c': () => { onClipboard('copy'); return true; },
    'Shift-Mod-c': () => { onClipboard('copy-plain'); return true; },
    'Mod-x': () => { onClipboard('cut'); return true; },
    'Mod-v': () => { onClipboard('paste'); return true; },
    'Shift-Mod-v': () => { onClipboard('paste-plain'); return true; },
  });
  const changes = new Plugin({
    view: () => ({
      update(view, prev) {
        if (!view.state.doc.eq(prev.doc)) onChange(view.state.doc);
      },
    }),
  });
  const plugins = [
    lockPlugin, slashPlugin(key => onSlashKey(key)), noteLinksPlugin(key => onNotePickKey(key)), clipboardKeys, typingBeforeTitle, openingMarks, typedRules, rules, codeEdgesPlugin, keys, keymap(baseKeymap),
    history(), tableEditing({allowTableNodeSelection: true}), tempLinePlugin, dropCursor({color: '#2D6BE0', width: 2}),
    linksPlugin(onOpenLink), codeFoldPlugin, placeholder, dividersSelected, findPlugin, structurePlugin, headerBoldPlugin, codeClicksPlugin, dragAcrossTablesPlugin,
    shortCodePlugin, emojiPlugin, numbersPlugin, runsPlugin(onRunsGone), shellPlugin,
    pointPlugin, quotePlugin, changes,
  ];
  const view = new EditorView(place, {
    state: EditorState.create({schema, plugins}),
    // Room kept below the cursor as it follows typing, so the end of a
    // block, as a code block's border, shows above the bar.
    scrollMargin: {top: 12, bottom: 40, left: 5, right: 5},
    scrollThreshold: {top: 12, bottom: 40, left: 5, right: 5},
    nodeViews: {
      expand: (node, v, getPos) => new ExpandView(node, v, getPos),
      list_item: (node, v, getPos, decorations) => new ListItemView(node, v, getPos, decorations),
      code_block: (node, v, getPos, decorations) => new CodeBlockView(node, v, getPos, onCopy, onRun, onStop, decorations, leaveTitle),
    },
    handleDOMEvents: {focus: () => { onFocus && onFocus(); return false; }},
  });
  dropRecommit(view.dom);
  keepClickedCaret(view);
  return {
    view,
    // Replaces the content, as a new start: no undo back to before it.
    // Returns the error when the document cannot be read, which then shows
    // as an empty note.
    setDoc(json) {
      let doc, error = null;
      try {
        doc = Node.fromJSON(schema, json);
        doc.check();
      } catch (e) {
        console.error('ynote: the note could not be read', e);
        error = String(e && e.message || e);
        doc = schema.node('doc', null, [paragraph.create()]);
      }
      view.updateState(EditorState.create({doc, plugins}));
      // A note saved before a rule keeps it from the start.
      const tr = normalize(view.state);
      if (tr && !error) view.updateState(view.state.apply(tr));
      return error;
    },
    // The document json is, as a note holding it would load it: the
    // rules a note keeps applied (normalize()). Throws when it is not one.
    normalized(json) {
      const doc = Node.fromJSON(schema, json);
      doc.check();
      const tr = normalize(EditorState.create({doc, plugins}));
      return tr ? tr.doc : doc;
    },
    // A note kept as it was saved, which could not be read here: nothing
    // changes its content, by keys or otherwise (lockPlugin).
    lock() {
      locked = true;
      view.setProps({editable: () => false});
    },
    doc: () => view.state.doc,
    run(command) {
      const done = command(view.state, view.dispatch, view);
      view.focus();
      return done;
    },
  };
}

