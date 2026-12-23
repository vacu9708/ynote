// Every action of a note, in one list: the toolbar, the menus, the / menu,
// and Help's keyboard shortcuts are all made from it, so a
// new action shows everywhere with the same name, icon, Markdown, and keys.
//
// An action: {id, label, icon, md, keys, run(ctx), enabled(ctx), active(ctx)}
//   md     the Markdown typed for it, shown beside its name
//   keys   its shortcut as shown, ['Ctrl', 'B']; the editor's keymap
//          (editor.js) and chrome.js bind them
//   run    does it; ctx is {state, dispatch, view, post, chrome}
//   active whether it is on at the cursor, as bold is
// Actions that only the window can do post a message to the app.
import * as cmd from './commands.js';
import {schema} from './schema.js';
import {isInTable} from 'prosemirror-tables';
import {undo, redo} from 'prosemirror-history';
import {TextSelection} from 'prosemirror-state';

export function markActive(state, mark) {
  const {from, $from, to, empty} = state.selection;
  if (empty) return !!mark.isInSet(state.storedMarks || $from.marks());
  return state.doc.rangeHasMark(from, to, mark);
}

// An editor command as an action's run and enabled. An action that edits
// leaves the keys with the text; others, such as Find, take them.
const edit = command => ({
  run: ({state, dispatch, view}) => command(state, dispatch, view),
  enabled: ({state}) => !!command(state),
  edits: true,
});

const pad = n => String(n).padStart(2, '0');
export function today(now = new Date()) {
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
}
const insertText = text => ({
  run: ({state, dispatch}) => {
    dispatch(state.tr.insertText(text()).scrollIntoView());
    return true;
  },
  enabled: () => true,
  edits: true,
});

export const ACTIONS = [
  // Text
  {id: 'heading', group: 'Text', label: 'Heading', icon: 'heading', md: '# text', keys: ['Ctrl', 'H'],
    ...edit(cmd.toggleHeading), active: ({state}) => cmd.headingActive(state)},
  {id: 'bold', group: 'Text', label: 'Bold', icon: 'bold', md: '**text**', keys: ['Ctrl', 'B'],
    ...edit(cmd.toggleBold), active: ({state}) => markActive(state, schema.marks.strong)},
  {id: 'code', group: 'Text', label: 'Inline code', icon: 'code', md: '`text`', keys: ['Ctrl', 'E'],
    ...edit(cmd.toggleInlineCode), active: ({state}) => markActive(state, schema.marks.code)},

  // Blocks
  {id: 'bullet', group: 'Insert', label: 'Bullet list', icon: 'bullet', md: '- item', keys: ['Ctrl', '8'],
    ...edit(cmd.toggleBullet)},
  {id: 'numbered', group: 'Insert', label: 'Numbered list', icon: 'numbered', md: '1. item', keys: ['Ctrl', '7'],
    ...edit(cmd.toggleNumbered)},
  {id: 'checklist', group: 'Insert', label: 'Checklist', icon: 'checklist', md: '[ ] item', keys: ['Ctrl', '9'],
    ...edit(cmd.toggleChecklist)},
  {id: 'codeblock', group: 'Insert', label: 'Code block', icon: 'codeblock', md: '```', keys: ['Ctrl', '⇧', 'E'],
    ...edit(cmd.toggleCodeBlock)},
  // Opens the table picker, which makes the table of the size chosen in it.
  {id: 'table', group: 'Insert', label: 'Table', icon: 'table', md: '/table',
    run: ({state, chrome}) => { if (!cmd.insertTable()(state)) return false; chrome.openTablePicker(); return true; },
    enabled: ({state}) => !!cmd.insertTable()(state)},
  {id: 'quote', group: 'Insert', label: 'Quote', icon: 'quote', md: '> text', ...edit(cmd.toggleQuote)},
  {id: 'divider', group: 'Insert', label: 'Divider', icon: 'divider', md: '---', ...edit(cmd.insertDivider)},
  {id: 'expand', group: 'Insert', label: 'Expand', icon: 'expand', md: '/expand', ...edit(cmd.insertExpand)},
  {id: 'image', group: 'Insert', label: 'Image…', icon: 'image', md: '/image',
    run: ({post}) => { post({type: 'choose-image'}); return true; }, enabled: () => true},
  // Links to files and folders on this computer, which a click opens. Files
  // dropped on a note, or pasted from a file manager, are links too.
  {id: 'file', group: 'Insert', label: 'File…', icon: 'file', md: '/file',
    run: ({post}) => { post({type: 'choose-file'}); return true; }, enabled: () => true},
  {id: 'folder', group: 'Insert', label: 'Folder…', icon: 'folder', md: '/folder',
    run: ({post}) => { post({type: 'choose-folder'}); return true; }, enabled: () => true},
  // No keys: Ctrl+. is the input method's own emoji, as ibus's.
  {id: 'emoji', group: 'Insert', label: 'Emoji…', icon: 'emoji', md: '/emoji',
    run: ({chrome}) => { chrome.openEmoji(); return true; }, enabled: () => true},
  // Typed as // where a word starts, as in Confluence (editor.js).
  {id: 'link', group: 'Insert', label: 'Link…', icon: 'link', md: '[text](url)', keys: ['Ctrl', 'K'],
    run: ({chrome, state}) => { if (!linkable(state)) return false; chrome.openLink(); return true; },
    enabled: ({state}) => linkable(state)},
  {id: 'date', group: 'Insert', label: 'Date', icon: 'calendar', md: '//', ...insertText(today)},
  // A list of the notes, with a field: nothing goes into the text until one is
  // chosen. [[ typed opens a list that follows the text (notelinks.js).
  {id: 'note-link', group: 'Insert', label: 'Link to note', icon: 'note', md: '[[',
    run: ({chrome, state}) => { if (!noteLinkable(state)) return false; chrome.openNoteLink(); return true; },
    enabled: ({state}) => noteLinkable(state)},

  // Keys of the editor, for the shortcuts page
  {id: 'todos', group: 'Lists and expands', label: 'Check or uncheck the to-dos', keys: ['Ctrl', 'Enter'], page: true},
  {id: 'indent', group: 'Lists and expands', label: 'Indent or outdent list items, lines, and code', keys: ['Tab', '⇧ Tab'], page: true},
  {id: 'line-break', group: 'Lists and expands', label: 'Break the line inside a list item, or any line', keys: ['⇧', 'Enter'], page: true},
  {id: 'fold', group: 'Lists and expands', label: 'Fold or open an expand, on its title', keys: ['Enter'], page: true},
  {id: 'next-cell', group: 'Tables', label: 'Next cell, a new row after the last', keys: ['Tab'], page: true},
  {id: 'leave-table', group: 'Tables', label: 'Out of the table', keys: ['Esc'], page: true},
  {id: 'undo', group: 'Edit', label: 'Undo', icon: 'undo', keys: ['Ctrl', 'Z'], ...edit(undo)},
  {id: 'redo', group: 'Edit', label: 'Redo', icon: 'redo', keys: ['Ctrl', '⇧', 'Z'], ...edit(redo)},
  {id: 'copy-plain', group: 'Edit', label: 'Copy as plain text', keys: ['Ctrl', '⇧', 'C'], page: true},
  // Ctrl+V takes what the clipboard holds: text, an image, or files and
  // folders copied in a file manager (as links).
  {id: 'paste', group: 'Edit', label: 'Paste text, an image, files, or folders', keys: ['Ctrl', 'V'], page: true},
  {id: 'paste-plain', group: 'Edit', label: 'Paste as plain text', keys: ['Ctrl', '⇧', 'V'],
    run: ({post}) => { post({type: 'edit', command: 'paste-plain'}); return true; }, enabled: () => true},

  // The note
  {id: 'new-note', group: 'Notes', label: 'New note', icon: 'plus', keys: ['Ctrl', 'N'], window: true},
  {id: 'rename', group: 'Notes', label: 'Rename', icon: 'rename', keys: ['F2'],
    run: ({chrome}) => { chrome.editTitle(); return true; }, enabled: () => true},
  // The whole note, for a pull request, a ticket, or a chat.
  {id: 'copy-markdown', group: 'Notes', label: 'Copy as Markdown', icon: 'markdown', keys: ['Ctrl', '⇧', 'M'],
    run: ({state, post}) => {
      post({type: 'clipboard', command: 'copy', slice: state.doc.slice(0, state.doc.content.size).toJSON()});
      return true;
    },
    enabled: () => true},
  {id: 'find', group: 'Notes', label: 'Find', icon: 'search', keys: ['Ctrl', 'F'],
    run: ({chrome}) => { chrome.openFind(); return true; }, enabled: () => true},
  {id: 'collapse', group: 'Notes', label: 'Collapse', icon: 'down', window: true},
  {id: 'pin', group: 'Notes', label: 'Always on top', icon: 'pin', window: true},
  {id: 'hide', group: 'Notes', label: 'Hide note', icon: 'cross', keys: ['Ctrl', 'W'], window: true},
  {id: 'delete', group: 'Notes', label: 'Delete note…', icon: 'trash', danger: true,
    run: ({chrome}) => { chrome.confirmDelete(); return true; }, enabled: () => true},
  // Ctrl+O, as Open: with Ctrl+W, which hides, a note goes and comes back
  // from the keys, its title typed in the list's field.
  {id: 'hidden-notes', group: 'Notes', label: 'Hidden notes', icon: 'hidden', keys: ['Ctrl', 'O'], window: true},
  {id: 'help', group: 'Notes', label: 'Help', icon: 'help', keys: ['F1'],
    run: ({chrome}) => { chrome.openHelp(); return true; }, enabled: () => true},
  // Every note, hidden ones too, as a Markdown file each (export.py).
  {id: 'export-markdown', group: 'Notes', label: 'Export all as Markdown…', icon: 'export', window: true},
  {id: 'autostart', group: 'Notes', label: 'Start at login', icon: 'power', window: true},
  {id: 'quit', group: 'Notes', label: 'Quit Ynote', icon: 'quit', window: true},
  {id: 'snap', group: 'Arranging notes', label: 'Snap to a half of the screen', keys: ['Alt', '← →'], page: true},
  {id: 'zoom', group: 'Arranging notes', label: 'Larger or smaller text', keys: ['Ctrl', 'Scroll'], page: true},
  {id: 'step', group: 'Arranging notes', label: 'Step through notes', keys: ['Alt', 'Scroll'], page: true},
  {id: 'maximize', group: 'Arranging notes', label: 'Maximize, on the title bar', keys: ['Double-click'], page: true},
];

export const ACTION = Object.fromEntries(ACTIONS.map(a => [a.id, a]));

// Whether Link… can take the selection: text within one line. An image in
// it would be replaced by the link's text, and lines would be joined.
export function linkable(state) {
  const {$from, $to, empty, from, to} = state.selection;
  if (empty) return true;
  if ($from.parent !== $to.parent || !$from.parent.isTextblock) return false;
  let text = true;
  state.doc.nodesBetween(from, to, node => { if (node.isInline && !node.isText) text = false; });
  return text;
}

// Whether Link to note can: as Link…, and not in code, which holds no links.
function noteLinkable(state) {
  return linkable(state) && !state.selection.$from.parent.type.spec.code;
}

export function enabled(action, ctx) {
  if (action.window) return true;
  return action.enabled ? action.enabled(ctx) : false;
}

export function perform(action, ctx) {
  if (action.window) { ctx.post({type: action.id}); return true; }
  return action.run ? action.run(ctx) : false;
}

// An action as a row of a menu (menu.js).
export function menuRow(action, ctx, extra = {}) {
  return {
    id: action.id, icon: action.icon, label: action.label,
    md: action.md, keys: action.keys, danger: action.danger,
    on: action.active ? action.active(ctx) : false,
    disabled: !enabled(action, ctx),
    ...extra,
  };
}

// The toolbar, in order; when the note is too narrow for all of them, those
// last before ＋ go into ＋'s menu first.
export const TOOLBAR = ['heading', 'bold', 'code', '|', 'bullet', 'numbered', 'checklist', 'codeblock', 'table'];
// ＋'s menu, after any of the toolbar's that did not fit, in groups with a
// line between them: blocks, links, then what else goes into a line.
export const MORE = [
  ['quote', 'divider', 'expand'],
  ['link', 'note-link', 'file', 'folder'],
  ['image', 'emoji', 'date'],
];

// The / menu: every insertable thing and the text formats that make a block.
export const SLASH = ['heading', 'bullet', 'numbered', 'checklist', 'codeblock', 'table', 'quote', 'divider', 'expand',
  'link', 'note-link', 'file', 'folder', 'image', 'emoji', 'date'];

export function inTable(state) { return isInTable(state); }
export {TextSelection};
