// The menu page: one popup window of the app shows every menu of every
// note, so a menu may be larger than its note or reach past it. The app
// (ynote/web_popup.py) hands it a menu as JSON with window.menu.show(); the
// page answers with its size, and with what was chosen.
//
// A menu is a list of items:
//   {id, icon, label, md, keys: ['Ctrl', 'B'], on, check, disabled, danger}
//   a note's card has colorName, and may have action: {id, icon, title},
//   a button on the card; stay: chosen, the item leaves the menu open
//   {sep: true}, {section: 'Table'}
//   {header: 'Hidden notes', icon, count}: a menu's title, as the hidden
//   notes' list has, so it says what it is
//   {swatches: [{id, value, color, on}]}
//   {slider: {id, label, value, min, max, step, unit}}
//   {stepper: {id, label, value, min, max}}
//   {toggle: {id, label, value}}
//   {search: {id, placeholder, value}}: a field that keeps the note cards
//   whose label holds what is typed; typing sends {type: 'change', id,
//   value}, so the list, shown again, keeps it
//   {newNote: true}: with a search, a row that makes a note of the name
//   typed, off while it is empty or a card has it; choosing it sends
//   {type: 'pick', id: 'new-note', value: name}
// Choosing an item sends {type: 'pick', id}; a swatch, slider, or stepper,
// a card's button, or an item that stays sends {type: 'change', id, value}
// and leaves the menu open.
//
// {table: {cols, rows, startCols, startRows}} shows the table picker: a grid
// of cols × rows to choose a table's size in; choosing sends
// {type: 'pick', id: 'table', value: {cols, rows}}.
// {emoji: {recent}} shows the emoji picker instead: a field that finds them
// by name, the recent ones, and every group; choosing one sends
// {type: 'pick', id: 'emoji', value}.
import {el, strokeIcon} from './icons.js';
import {PALETTE} from './palette.js';
import {EMOJI} from './emoji-data.js';

function post(message) {
  const handler = window.webkit && window.webkit.messageHandlers && window.webkit.messageHandlers.ynote;
  if (handler) handler.postMessage(JSON.stringify(message));
  else console.log('menu:', JSON.stringify(message));
}

const root = document.getElementById('menu');
let rows = [];      // the choosable rows, in order
let current = -1;   // the row lit, by mouse or keys

function light(index) {
  if (rows[current]) rows[current].classList.remove('sel');
  current = index;
  if (rows[current]) {
    rows[current].classList.add('sel');
    rows[current].scrollIntoView({block: 'nearest'});
  }
}

const choosable = node => !node.classList.contains('off') && !node.hidden;

function step(delta) {
  if (!rows.length) return;
  let i = current;
  for (let n = 0; n < rows.length; n++) {
    i = (i + delta + rows.length) % rows.length;
    if (choosable(rows[i])) { light(i); return; }
  }
}

function keysOf(keys) {
  return el('span', {class: 'keys'}, (keys || []).map(k => el('kbd', {}, k)));
}

function row(item) {
  // A row of the shortcuts page only shows; it is not chosen.
  if (item.static) {
    return el('div', {class: 'row static'}, el('span', {class: 'label'}, item.label),
      item.md ? el('span', {class: 'md'}, item.md) : el('span'), keysOf(item.keys));
  }
  // A note, as in the hidden notes, is a little card of its own colors, as
  // Windows' Sticky Notes lists them: its paper, with its title bar's color
  // down the side. Clicked anywhere, it shows the note; its button, if it
  // has one, shows while it is pointed at.
  const colors = item.colorName && (PALETTE[item.colorName] || PALETTE.yellow);
  const mark = item.icon ? strokeIcon(item.icon, 16) : null;
  const node = el('div', {class: ['row', item.on && 'on', item.danger && 'danger', item.disabled && 'off',
    colors && 'card'].filter(Boolean).join(' '),
  role: 'menuitem', 'aria-disabled': item.disabled ? 'true' : null,
  style: colors ? `background:${colors.paper};border-left-color:${colors.bar}` : null,
  title: colors ? item.label : null},
  el('span', {class: 'ic'}, mark),
  el('span', {class: 'label'}, item.label),
  item.action ? cardButton(item.action) : item.md ? el('span', {class: 'md'}, item.md) : el('span'),
  colors ? null
    : item.check !== undefined
      ? el('span', {class: 'chk' + (item.check ? ' checked' : '')}, item.check ? strokeIcon('check', 12) : null)
      : keysOf(item.keys));
  const index = rows.length;
  rows.push(node);
  node.addEventListener('mousemove', () => { if (current !== index) light(index); });
  node.addEventListener('click', () => {
    if (!item.disabled) post({type: item.stay ? 'change' : 'pick', id: item.id});
  });
  return node;
}

// A button on a note's card, as Archive: it acts on the note, which the
// card's own click would show.
function cardButton(action) {
  const button = el('button', {class: 'card-act', title: action.title, 'aria-label': action.title},
    strokeIcon(action.icon, 16));
  button.addEventListener('click', event => {
    event.stopPropagation();
    post({type: 'change', id: action.id});
  });
  return button;
}

function swatches(list) {
  return el('div', {class: 'swatches'}, list.map(s => {
    const b = el('button', {class: 'swatch' + (s.on ? ' on' : ''), title: s.label || s.value, style: `background:${s.color}`});
    b.addEventListener('click', () => {
      root.querySelectorAll('.swatch.on').forEach(x => x.classList.remove('on'));
      b.classList.add('on');
      post({type: 'change', id: s.id, value: s.value});
    });
    return b;
  }));
}

function slider(spec) {
  const out = el('span', {class: 'value'}, `${Math.round(spec.value * 100)}%`);
  const input = el('input', {type: 'range', min: spec.min ?? 0, max: spec.max ?? 1, step: spec.step ?? 0.05, value: spec.value});
  input.addEventListener('input', () => {
    out.textContent = `${Math.round(input.value * 100)}%`;
    post({type: 'change', id: spec.id, value: Number(input.value)});
  });
  return el('div', {class: 'ctl'}, el('span', {}, spec.label), el('span', {class: 'ctl-right'}, input, out));
}

function toggle(spec) {
  let value = !!spec.value;
  const box = el('span', {class: 'chk' + (value ? ' checked' : '')}, value ? strokeIcon('check', 12) : null);
  const node = el('div', {class: 'ctl toggle', role: 'menuitemcheckbox', 'aria-checked': String(value)},
    el('span', {}, spec.label), box);
  node.addEventListener('click', () => {
    value = !value;
    box.className = 'chk' + (value ? ' checked' : '');
    box.replaceChildren(...(value ? [strokeIcon('check', 12)] : []));
    node.setAttribute('aria-checked', String(value));
    post({type: 'change', id: spec.id, value});
  });
  return node;
}

function stepper(spec) {
  let value = spec.value;
  const shown = el('span', {class: 'num'}, String(value));
  const change = delta => {
    const next = Math.min(spec.max ?? 99, Math.max(spec.min ?? 1, value + delta));
    if (next === value) return;
    value = next;
    shown.textContent = String(value);
    post({type: 'change', id: spec.id, value});
  };
  return el('div', {class: 'ctl'}, el('span', {}, spec.label),
    el('span', {class: 'stepper'},
      el('button', {title: 'Smaller', onclick: () => change(-1)}, 'A−'), shown,
      el('button', {title: 'Larger', onclick: () => change(1)}, 'A+')));
}

// Help's About, across both columns and lined up with them: a label and a
// value each, the pairs in turn left and right, a link chosen by a click.
// Help's end: Ynote, its icon, version, and maker on the left; where the
// notes are, the project, which a click opens, and the command that lets
// Claude Code read and edit the notes (ynote/cli.py), on the right.
function about({version, author, notes, project}) {
  const link = el('span', {class: 'about-link', role: 'link'}, project, strokeIcon('open', 12));
  link.addEventListener('click', () => post({type: 'pick', id: 'project'}));
  return el('div', {class: 'about'},
    el('div', {class: 'about-name'},
      el('img', {class: 'about-icon', src: '../../icon.png', alt: ''}),
      el('div', {},
        el('div', {class: 'about-head'}, el('span', {class: 'about-title'}, 'Ynote'),
          el('span', {class: 'about-version'}, version), updateState()),
        el('div', {class: 'about-author'}, `by ${author}`))),
    el('div', {class: 'about-places'},
      el('span', {class: 'about-label'}, strokeIcon('folder', 14), 'Notes'), el('span', {class: 'md'}, notes),
      el('span', {class: 'about-label'}, strokeIcon('link', 14), 'Project'), link),
    el('div', {class: 'about-releases', hidden: true}));
}

// --- Updates, in About ---------------------------------------------------

// Check for updates, asked only when clicked (ynote/updates.py): Checking…,
// then that this is the latest, that GitHub could not be reached, with Try
// again, or the newer versions, each with what it changed. A Ynote its .deb
// installed then downloads the newest one, and installs it in a terminal
// (web_popup.py); run otherwise, Get it opens the release page.
function updateState(state = {}) {
  const box = el('span', {class: 'about-update'});
  const act = (label, message, then) => {
    const button = el('span', {class: 'about-link', role: 'button'}, label);
    button.addEventListener('click', () => {
      if (then) root.querySelector('.about-update').replaceWith(updateState({state: then}));
      post({type: message});
    });
    return button;
  };
  const dim = text => el('span', {class: 'about-dim'}, text);
  const out = () => el('span', {class: 'about-new'}, `Ynote ${state.version} is out`);
  switch (state.state) {
    case 'checking': box.append(dim('Checking…')); break;
    case 'latest': box.append(el('span', {}, 'This is the latest version')); break;
    case 'error': box.append(dim('Could not reach GitHub'), act('Try again', 'check-updates', 'checking')); break;
    case 'new': {
      if (state.canInstall) { box.append(out(), act('Download', 'download-update')); break; }
      const open = el('span', {class: 'about-link', role: 'link'}, 'Get it', strokeIcon('open', 12));
      open.addEventListener('click', () => post({type: 'pick', id: 'release'}));
      box.append(out(), open);
      break;
    }
    case 'downloading': box.append(dim(`Downloading Ynote ${state.version}…`)); break;
    case 'download-failed': box.append(dim('The download failed'), act('Try again', 'download-update')); break;
    case 'downloaded':
      box.append(el('span', {title: state.file}, `${state.file} is in Downloads`), act('Install', 'install-update'));
      break;
    case 'installing': box.append(dim('Installing in a terminal…')); break;
    case 'no-terminal': box.append(dim(`No terminal to install in. Run ${state.command}`)); break;
    default: box.append(act('Check for updates', 'check-updates', 'checking'));
  }
  return box;
}

// A release's notes, Markdown as GitHub keeps them: lines starting - or *
// are bullets, # lines headings, and the rest paragraphs, with ** and `
// left out.
function releaseNotes(text) {
  const plain = line => line.replace(/\*\*|`/g, '');
  const parts = [];
  let list = null;
  for (const raw of text.split(/\r?\n/)) {
    const line = raw.trim();
    if (!line) { list = null; continue; }
    const bullet = /^[-*] +(.*)$/.exec(line);
    if (bullet) {
      if (!list) parts.push(list = el('ul', {}));
      list.append(el('li', {}, plain(bullet[1])));
      continue;
    }
    list = null;
    const heading = /^#+ +(.*)$/.exec(line);
    parts.push(heading ? el('div', {class: 'about-release-heading'}, plain(heading[1])) : el('p', {}, plain(line)));
  }
  return parts;
}

function showUpdates(state) {
  const now = root.querySelector('.about-update');
  if (!now) return;
  const list = state.releases || [];
  now.replaceWith(updateState({...state, version: list.length ? list[0].version : ''}));
  const releases = root.querySelector('.about-releases');
  releases.hidden = !list.length;
  releases.replaceChildren(...list.map(r => el('div', {class: 'about-release'},
    el('div', {class: 'about-release-version'}, r.version),
    ...releaseNotes(r.notes || ''))));
  sendSize();
}

// A field over the note cards: they are kept to those whose label holds
// what is typed, case aside, and the first of them is lit, so Enter shows
// it. The keys stay in the field: Up and Down light the cards, Enter shows
// the one lit.
function searchField(spec) {
  const field = el('input', {class: 'menu-find', type: 'text', placeholder: spec.placeholder || 'Find',
    spellcheck: 'false', 'aria-label': spec.placeholder || 'Find'});
  field.value = spec.value || '';
  const none = el('div', {class: 'row off find-none', hidden: true, role: 'menuitem', 'aria-disabled': 'true'},
    el('span', {class: 'ic'}),
    el('span', {class: 'label'}, 'No notes found'), el('span'));
  field.addEventListener('input', () => {
    filterCards(field.value, none);
    post({type: 'change', id: spec.id, value: field.value});
  });
  field.addEventListener('keydown', event => {
    if (event.isComposing) return;
    const move = {ArrowDown: 1, ArrowUp: -1}[event.key];
    if (move) { event.preventDefault(); step(move); }
    else if (event.key === 'Enter') {
      event.preventDefault();
      if (rows[current] && choosable(rows[current])) rows[current].click();
    }
  });
  return [field, none];
}

function newNoteRow() {
  const node = el('div', {class: 'row new-note', role: 'menuitem'},
    el('span', {class: 'ic'}, strokeIcon('plus', 16)), el('span', {class: 'label'}), el('span'));
  const index = rows.length;
  rows.push(node);
  node.addEventListener('mousemove', () => { if (current !== index) light(index); });
  node.addEventListener('click', () => {
    if (choosable(node)) post({type: 'pick', id: 'new-note', value: root.querySelector('.menu-find').value.trim()});
  });
  return node;
}

function filterCards(query, none) {
  const words = query.toLowerCase().split(/\s+/).filter(Boolean);
  let shown = 0;
  for (const node of rows) {
    if (!node.classList.contains('card')) continue;
    const label = node.querySelector('.label').textContent.toLowerCase();
    node.hidden = !words.every(w => label.includes(w));
    if (!node.hidden) shown++;
  }
  none.hidden = shown > 0 || !rows.some(node => node.classList.contains('card'));
  const newNote = rows.find(node => node.classList.contains('new-note'));
  if (newNote) {
    // Always there, so the menu keeps its size as a name is typed.
    const name = query.trim();
    const off = !name || rows.some(node => node.classList.contains('card')
      && node.querySelector('.label').textContent.trim().toLowerCase() === name.toLowerCase());
    newNote.querySelector('.label').textContent = name ? `New note “${name}”` : 'New note';
    newNote.classList.toggle('off', off);
    newNote.setAttribute('aria-disabled', String(off));
  }
  light(-1);
  const first = rows.findIndex(node => node.classList.contains('card') && !node.hidden);
  if (first >= 0) light(first);
  else if (newNote && choosable(newNote)) light(rows.indexOf(newNote));
}

function render(items) {
  rows = [];
  current = -1;
  root.replaceChildren(...items.map(item => {
    if (item.sep) return el('div', {class: 'sep'});
    if (item.section) return el('div', {class: 'section'}, item.section);
    if (item.header) {
      return el('div', {class: 'menu-header'}, item.icon ? strokeIcon(item.icon, 16) : null,
        el('span', {class: 'label'}, item.header),
        item.count !== undefined ? el('span', {class: 'count'}, String(item.count)) : null);
    }
    if (item.about) return about(item.about);
    if (item.swatches) return swatches(item.swatches);
    if (item.slider) return slider(item.slider);
    if (item.stepper) return stepper(item.stepper);
    if (item.toggle) return toggle(item.toggle);
    if (item.newNote) return newNoteRow();
    if (item.search) return searchField(item.search);
    return row(item);
  }).flat());
  const field = root.querySelector('.menu-find');
  if (field) {
    filterCards(field.value, root.querySelector('.find-none'));
    field.focus();
  }
}

function sendSize() {
  // Measured whole: the window may still be hidden, with no height to
  // limit the menu by, and is then made to fit it, within the monitor.
  root.style.maxHeight = 'none';
  const box = root.getBoundingClientRect();
  root.style.maxHeight = '';
  post({type: 'size', width: Math.ceil(box.width), height: Math.ceil(box.height)});
}

// --- The emoji picker --------------------------------------------------

const COLUMNS = 9;
const NAMES = new Map(EMOJI.flatMap(([, list]) => list));

function showEmoji(recent) {
  const field = el('input', {class: 'emoji-find', type: 'text', placeholder: 'Find emoji', spellcheck: 'false'});
  const grid = el('div', {class: 'emoji-grid'});
  const name = el('div', {class: 'emoji-name'});
  root.replaceChildren(field, grid, name);
  let cells = [];
  let at = 0;
  const choose = ch => post({type: 'pick', id: 'emoji', value: ch});
  function mark(i) {
    if (cells[at]) cells[at].classList.remove('sel');
    at = Math.max(0, Math.min(i, cells.length - 1));
    const cell = cells[at];
    if (!cell) { name.textContent = 'No emoji found'; return; }
    cell.classList.add('sel');
    cell.scrollIntoView({block: 'nearest'});
    name.textContent = cell.title;
  }
  function fill(query) {
    const words = query.toLowerCase().split(/\s+/).filter(Boolean);
    const groups = words.length
      ? [['', EMOJI.flatMap(([, list]) => list).filter(([, n]) => words.every(w => n.includes(w)))]]
      : [['Recent', recent.filter(ch => NAMES.has(ch)).map(ch => [ch, NAMES.get(ch)])], ...EMOJI];
    cells = [];
    at = 0;
    grid.replaceChildren(...groups.filter(([, list]) => list.length).flatMap(([title, list]) => [
      title ? el('div', {class: 'emoji-group'}, title) : null,
      el('div', {class: 'emoji-cells'}, list.map(([ch, n]) => {
        const cell = el('button', {class: 'emoji-cell', title: n, tabindex: '-1'}, ch);
        const i = cells.push(cell) - 1;
        cell.addEventListener('mousedown', event => event.preventDefault());
        cell.addEventListener('mouseenter', () => mark(i));
        cell.addEventListener('click', () => choose(ch));
        return cell;
      })),
    ].filter(Boolean)));
    grid.scrollTop = 0;
    mark(0);
  }
  field.addEventListener('input', () => fill(field.value));
  field.addEventListener('keydown', event => {
    const move = {ArrowLeft: -1, ArrowRight: 1, ArrowUp: -COLUMNS, ArrowDown: COLUMNS}[event.key];
    if (move) { event.preventDefault(); mark(at + move); }
    else if (event.key === 'Enter' || event.key === 'Tab') {
      event.preventDefault();
      if (cells[at]) choose(cells[at].textContent);
    }
  });
  fill('');
  field.focus();
}

// --- The table picker -------------------------------------------------

// A grid of cells: the ones from the first to the one under the pointer are
// the table, and clicking makes it. The arrows size it from the keys, Enter
// makes it. It opens on the usual size, so Enter alone is a 3 × 3 table.
function showTable(spec) {
  let cols = spec.startCols, rows = spec.startRows;
  const label = el('div', {class: 'table-size'});
  const cells = [];
  const choose = () => post({type: 'pick', id: 'table', value: {cols, rows}});
  function size(c, r) {
    cols = Math.max(1, Math.min(c, spec.cols));
    rows = Math.max(1, Math.min(r, spec.rows));
    for (const cell of cells) {
      cell.node.classList.toggle('on', cell.col <= cols && cell.row <= rows);
    }
    label.textContent = `${cols} × ${rows}`;
    label.setAttribute('aria-label', `${cols} columns, ${rows} rows`);
  }
  const grid = el('div', {class: 'table-cells', tabindex: '0', role: 'group', 'aria-label': 'Table size'});
  grid.style.gridTemplateColumns = `repeat(${spec.cols}, 22px)`;
  for (let row = 1; row <= spec.rows; row++) {
    for (let col = 1; col <= spec.cols; col++) {
      const node = el('button', {class: 'table-cell', tabindex: '-1', 'aria-label': `${col} × ${row}`});
      node.addEventListener('mousedown', event => event.preventDefault());
      node.addEventListener('mouseenter', () => size(col, row));
      node.addEventListener('click', () => { size(col, row); choose(); });
      cells.push({node, col, row});
      grid.append(node);
    }
  }
  grid.addEventListener('keydown', event => {
    const move = {ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1]}[event.key];
    if (move) { event.preventDefault(); size(cols + move[0], rows + move[1]); }
    else if (event.key === 'Enter' || event.key === 'Tab') { event.preventDefault(); choose(); }
  });
  root.replaceChildren(grid, label);
  size(spec.startCols, spec.startRows);
  grid.focus();
}

// --- The link form -----------------------------------------------------

// A link's text and address, to make one or change it: Enter keeps them,
// Esc leaves it as it was; Remove link takes the link away, keeping its text.
function showLink(spec) {
  const text = el('input', {class: 'link-field', type: 'text', placeholder: 'Text', spellcheck: 'false'});
  const href = el('input', {class: 'link-field', type: 'text', placeholder: 'https://', spellcheck: 'false'});
  text.value = spec.text || '';
  href.value = spec.href || '';
  const save = el('button', {class: 'link-save'}, spec.editing ? 'Save' : 'Insert');
  const remove = spec.editing ? el('button', {class: 'link-remove'}, 'Remove link') : null;
  const done = () => post({type: 'pick', id: 'link', value: {text: text.value, href: href.value}});
  save.addEventListener('click', done);
  if (remove) remove.addEventListener('click', () => post({type: 'pick', id: 'unlink'}));
  for (const field of [text, href]) {
    field.addEventListener('keydown', event => {
      if (event.key === 'Enter') { event.preventDefault(); done(); }
    });
  }
  root.replaceChildren(
    el('label', {class: 'link-label'}, 'Text', text),
    el('label', {class: 'link-label'}, 'Address', href),
    el('div', {class: 'link-buttons'}, remove, save));
  // The address first when there is text already, as after a selection.
  (text.value && !href.value ? href : text).focus();
}

window.menu = {
  // Shows a menu: lights its first row when opened by keys, and says how
  // large it is, as the window is made to fit it.
  show(spec) {
    document.documentElement.classList.toggle('flat', !!spec.flat);
    root.classList.toggle('columns', !!spec.columns);
    root.classList.toggle('emoji', !!spec.emoji);
    root.classList.toggle('link-form', !!spec.link);
    root.classList.toggle('table-picker', !!spec.table);
    if (spec.table) {
      rows = [];
      current = -1;
      showTable(spec.table);
      sendSize();
      return;
    }
    if (spec.link) {
      rows = [];
      current = -1;
      showLink(spec.link);
      sendSize();
      return;
    }
    if (spec.emoji) {
      rows = [];
      current = -1;
      showEmoji(spec.emoji.recent || []);
      sendSize();
      return;
    }
    render(spec.items || []);
    // In columns, a section stays whole in one column.
    if (spec.columns) {
      const groups = [];
      for (const node of [...root.children]) {
        if (node.classList.contains('section') || !groups.length || node.classList.contains('note-line')) {
          groups.push(el('div', {class: node.classList.contains('note-line') ? '' : 'group'}));
        }
        groups[groups.length - 1].append(node);
      }
      root.replaceChildren(...groups.map(g => g.className ? g : g.firstChild));
    }
    if (spec.light !== undefined && spec.light >= 0) light(spec.light);
    else if (spec.byKeys && !root.querySelector('.menu-find')) step(1);
    sendSize();
  },
  // What Check for updates found, from the app.
  updates(state) { showUpdates(state || {}); },
  // Keys from the app, which has them while the menu is open, or from the
  // note while it types into a menu that follows the text, like /.
  key(name) {
    if (name === 'down') step(1);
    else if (name === 'up') step(-1);
    else if (name === 'home') { light(-1); step(1); }
    else if (name === 'end') { light(rows.length); step(-1); }
    else if (name === 'enter') {
      if (rows[current] && choosable(rows[current])) rows[current].click();
    } else if (name.length === 1) {
      // A letter goes to the next item that starts with it.
      const lower = name.toLowerCase();
      for (let n = 1; n <= rows.length; n++) {
        const i = (current + n) % rows.length;
        const label = rows[i].querySelector('.label').textContent.toLowerCase();
        if (label.startsWith(lower) && !rows[i].classList.contains('off')) { light(i); break; }
      }
    }
  },
};

post({type: 'ready'});
