// What the note's menus hold, as the popup window shows them (menu.js).
// Rows come from the actions (actions.js), so they show the same name,
// icon, Markdown, and keys as everywhere else.
import {runsAt, stopState} from './runs.js';
import {isInTable, addRowBefore, addRowAfter, addColumnBefore, addColumnAfter, selectedRect,
  deleteRow, deleteColumn, deleteTable} from 'prosemirror-tables';
import {ACTION, menuRow, MORE} from './actions.js';
import {ancestor, deleteBlock} from './commands.js';
import {schema, isShell, linkKind} from './schema.js';
import {PALETTE} from './palette.js';

// ＋: the toolbar's actions that did not fit, then the rest.
export function moreMenu(ctx, overflow) {
  const rows = overflow.map(id => menuRow(ACTION[id], ctx));
  MORE.forEach(group => {
    if (rows.length) rows.push({sep: true});
    rows.push(...group.map(id => menuRow(ACTION[id], ctx)));
  });
  return rows;
}

// The note's menu: how it looks, what to do with it, then Ynote's.
export function noteMenu(ctx, props) {
  const row = (id, extra) => menuRow(ACTION[id], ctx, extra);
  // The note actions used most first; how the note looks, then Ynote's,
  // and Delete last, away from a quick click.
  return [
    row('new-note'),
    row('hidden-notes', {md: String(props.hiddenCount || 0)}),
    row('rename'),
    row('copy-markdown'),
    {sep: true},
    {swatches: Object.entries(PALETTE).map(([name, c]) => ({
      id: 'color', value: name, color: c.paper, label: name[0].toUpperCase() + name.slice(1),
      on: name === props.color}))},
    {slider: {id: 'opacity', label: 'Opacity', value: props.opacity, min: 0, max: 1, step: 0.05}},
    {toggle: {id: 'solid-in-use', label: 'Solid while in use', value: props.solidInUse}},
    {stepper: {id: 'font-size', label: 'Font size', value: props.fontSize, min: 8, max: 32}},
    // The bottom bar, of every note: without it, the keys, Markdown, /, and
    // the right-click menu do all it does.
    {toggle: {id: 'toolbar', label: 'Toolbar', value: props.toolbar !== false}},
    {sep: true},
    row('help'),
    row('export-markdown'),
    ...(props.autostart && props.autostart.available
      ? [row('autostart', {check: !!props.autostart.enabled})] : []),
    row('quit'),
    {sep: true},
    row('delete'),
  ];
}

// Right-click in the text: what is under the click first, as a link, then
// what the selection can be made, then the blocks the click is in, the
// innermost first, as a code block in an expand; then undo, redo, and the
// clipboard, which keys do as well.
export function contextMenu(state, {link, hasSelection}) {
  const items = [];
  const kind = linkKind(link);
  if (kind === 'note') {
    items.push({id: 'open-link', icon: 'note', label: 'Open note', keys: ['Click']},
      {id: 'edit-link', icon: 'rename', label: 'Edit link…', keys: ['Ctrl', 'K']}, {sep: true});
  } else if (kind) {
    // A file's or a folder's: opened, shown where it is, or its path copied,
    // as a terminal takes it.
    items.push({id: 'open-link', icon: kind, label: kind === 'file' ? 'Open file' : 'Open folder', keys: ['Click']},
      {id: 'show-in-folder', icon: 'folder', label: 'Show in folder'},
      {id: 'edit-link', icon: 'rename', label: 'Edit link…', keys: ['Ctrl', 'K']},
      {id: 'copy-link', icon: 'copy', label: 'Copy path'}, {sep: true});
  } else if (link) {
    items.push({id: 'open-link', icon: 'open', label: 'Open link', keys: ['Click']},
      {id: 'edit-link', icon: 'rename', label: 'Edit link…', keys: ['Ctrl', 'K']},
      {id: 'copy-link', icon: 'link', label: 'Copy link address'}, {sep: true});
  }
  // A selection made a link, unless it is in one, or put in an expand.
  if (hasSelection) {
    const rows = (link ? ['expand'] : ['link', 'expand'])
      .map(id => menuRow(ACTION[id], {state})).filter(row => !row.disabled);
    if (rows.length) items.push(...rows, {sep: true});
  }
  const sections = blockSections(state).sort((a, b) => b.depth - a.depth);
  for (const {rows} of sections) items.push(...rows);
  if (sections.length) items.push({sep: true});
  items.push(menuRow(ACTION.undo, {state}), menuRow(ACTION.redo, {state}), {sep: true},
    {id: 'cut', icon: 'cut', label: 'Cut', keys: ['Ctrl', 'X'], disabled: !hasSelection},
    {id: 'copy', icon: 'copy', label: 'Copy', keys: ['Ctrl', 'C'], disabled: !hasSelection},
    // An image alone has no text to copy.
    {id: 'copy-plain', icon: 'text', label: 'Copy as plain text', keys: ['Ctrl', '⇧', 'C'],
      disabled: !hasSelection || !state.doc.textBetween(state.selection.from, state.selection.to).trim()},
    {id: 'paste', icon: 'paste', label: 'Paste', keys: ['Ctrl', 'V']},
    {id: 'paste-plain', icon: 'text', label: 'Paste as plain text', keys: ['Ctrl', '⇧', 'V']},
  );
  return items;
}

// The sections of the table, code block, and expand the cursor is in, each
// with how deep its block is.
function blockSections(state) {
  const sections = [];
  const table = ancestor(state, schema.nodes.table);
  if (table && isInTable(state)) {
    // Rows and columns are added after the cell, or the cells selected; the
    // deletes take every row or column of the cells selected.
    const rect = selectedRect(state);
    const rows = rect.bottom - rect.top > 1, columns = rect.right - rect.left > 1;
    sections.push({depth: table.depth, rows: [{section: 'Table'},
      // Not above the header: a table keeps its header first.
      rect.top > 0 && {id: 'row-above', icon: 'rowAbove', label: 'Add row above'},
      {id: 'row-below', icon: 'rowBelow', label: 'Add row below'},
      {id: 'col-left', icon: 'colLeft', label: 'Add column left'},
      {id: 'col-right', icon: 'colRight', label: 'Add column right'},
      {id: 'delete-row', icon: 'minus', label: rows ? 'Delete rows' : 'Delete row', danger: true},
      {id: 'delete-col', icon: 'minus', label: columns ? 'Delete columns' : 'Delete column', danger: true},
      {id: 'delete-table', icon: 'trash', label: 'Delete table', danger: true}].filter(Boolean)});
  }
  const block = ancestor(state, schema.nodes.code_block);
  if (block) {
    const shell = isShell(block.node);
    const rows = [{section: 'Code block'},
      {id: 'shell', icon: 'terminal', label: 'Shell commands', check: shell}];
    // Without a terminal, kept with the block, for commands that start an
    // app and leave it.
    if (shell) {
      rows.push({id: 'run', icon: 'run', label: 'Run'},
        {id: 'no-terminal', icon: 'run', label: 'Run without a terminal', check: !block.node.attrs.terminal});
    }
    // A run without a terminal: stop it, while it goes on, and follow its
    // output, also once it is done (runs.js).
    const runs = runsAt(state, block.pos);
    const stop = stopState(runs);
    if (stop) {
      rows.push({id: 'run-stop', icon: 'stop', label: stop === 'force' ? 'Force stop' : 'Stop', disabled: stop === 'wait'});
    }
    if (runs.length) rows.push({id: 'run-output', icon: 'output', label: 'Show output'});
    rows.push({id: 'delete-code-block', icon: 'trash', label: 'Delete code block', danger: true});
    sections.push({depth: block.depth, rows});
  }
  const expand = ancestor(state, schema.nodes.expand);
  if (expand) {
    sections.push({depth: expand.depth, rows: [{section: 'Expand'},
      {id: 'delete-expand', icon: 'trash', label: 'Delete expand', danger: true}]});
  }
  return sections;
}

// Where Ynote is made: newer versions, and where to tell of a bug.
export const PROJECT_URL = 'https://github.com/vacu9708/ynote';

// Help (F1): every action with keys or Markdown, by group, in two columns,
// Insert led by /, which inserts anything; then About: the version, who
// made Ynote, where the notes are, and its project, which a click opens.
// Help itself is left out, as it is open.
export function helpPage(actions, props) {
  const items = [];
  let group = null;
  for (const a of actions) {
    if (a.id === 'help' || (!a.keys && !(a.md && !a.md.startsWith('/')))) continue;
    if (a.group !== group) {
      group = a.group;
      items.push({section: group});
      if (group === 'Insert') items.push({static: true, label: 'Anything, typed after /', md: '/table'});
    }
    items.push({static: true, label: a.label.replace('…', ''), md: a.md, keys: a.keys});
  }
  items.push({about: {
    version: props.version || '', author: 'Youngsik Yang',
    notes: props.notesPath || '~/.config/ynote', project: PROJECT_URL.replace('https://', ''),
  }});
  return items;
}

// What the right-click menu does to the table, code block, or expand the
// cursor is in.
export const BLOCK_ACTIONS = {
  'row-above': (s, d) => selectedRect(s).top > 0 && addRowBefore(s, d), 'row-below': addRowAfter,
  'col-left': addColumnBefore, 'col-right': addColumnAfter,
  // Deleting the last row or column deletes the table.
  'delete-row': (s, d) => deleteRow(s, d) || deleteTable(s, d),
  'delete-col': (s, d) => deleteColumn(s, d) || deleteTable(s, d),
  'delete-table': deleteTable,
  'delete-code-block': deleteBlock(schema.nodes.code_block),
  'delete-expand': deleteBlock(schema.nodes.expand),
};
