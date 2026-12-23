// The note around the editor. The title bar is the note's: collapse, title,
// pin, the note's menu, hide. The bottom bar is the text's:
// the toolbar, ＋ for the rest, and find. The find bar opens below the title
// bar. Menus show in the app's popup window (ynote/web_popup.py); what only
// the window can do is asked of the app with post().
import {runBlock, stopBlock, showOutput} from './runs.js';
import {el, strokeIcon} from './icons.js';
import {PALETTE, DEFAULT_COLOR} from './palette.js';
import {ACTION, ACTIONS, TOOLBAR, SLASH, perform, enabled, menuRow} from './actions.js';
import * as menus from './menus.js';
import {findKey, setFind, step, endFind} from './find.js';
import {slashKey, slashMatches} from './slash.js';
import {notePick, noteMatches, noteLinkTr, noteLinkSelectionTr} from './notelinks.js';
import {schema} from './schema.js';
import {TextSelection} from 'prosemirror-state';
import {CellSelection, cellAround} from 'prosemirror-tables';
import * as cmd from './commands.js';

// A button of a bar: pressing it never takes the focus from the text, so the
// cursor and the selection stay.
function barButton(content, label, onClick, extraClass = '') {
  const button = el('button', {class: 'bar-btn ' + extraClass, 'aria-label': label, tabindex: '-1'},
    [].concat(content));
  button.addEventListener('mousedown', event => event.preventDefault());
  button.addEventListener('click', onClick);
  return button;
}

export function setupChrome(editor, post) {
  const root = document.documentElement;
  const note = document.getElementById('note');
  const titleText = document.getElementById('title');
  const titleBar = document.getElementById('titlebar');
  const bottomBar = document.getElementById('bottombar');
  const scrollBox = document.getElementById('scroll');
  let props = {title: '', pinned: false, collapsed: false, hiddenCount: 0, color: DEFAULT_COLOR,
    opacity: 1, solidInUse: true, fontSize: 14, maximized: false, autostart: null,
    toolbar: true};
  const ctx = () => ({state: editor.view.state, dispatch: editor.view.dispatch, view: editor.view, post, chrome});
  const run = id => {
    const action = ACTION[id];
    if (!action) return;
    perform(action, ctx());
    if (action.edits) editor.view.focus();
  };

  // --- Tooltips: an action's name, Markdown, and keys, after a moment.
  const tip = el('div', {class: 'tip', role: 'tooltip', hidden: true});
  document.body.append(tip);
  let tipTimer = null;
  function tipFor(button, action) {
    button.addEventListener('mouseenter', () => {
      clearTimeout(tipTimer);
      tipTimer = setTimeout(() => showTip(button, action), 450);
    });
    button.addEventListener('mouseleave', hideTip);
    button.addEventListener('mousedown', hideTip);
  }
  function showTip(button, action) {
    // replaceChildren() would write a null out as "null".
    tip.replaceChildren(...[el('span', {}, action.label),
      action.md && el('span', {class: 'md'}, action.md),
      action.keys && el('span', {class: 'keys'}, action.keys.map(k => el('kbd', {}, k)))].filter(Boolean));
    // Its text as its name, as WebKit gives a tooltip's plain text to no one.
    tip.setAttribute('aria-label', tip.textContent);
    tip.hidden = false;
    const b = button.getBoundingClientRect();
    const t = tip.getBoundingClientRect();
    const above = b.top - t.height - 6;
    tip.style.top = (above >= 0 ? above : b.bottom + 6) + 'px';
    tip.style.left = Math.max(4, Math.min(b.left + b.width / 2 - t.width / 2, innerWidth - t.width - 4)) + 'px';
  }
  function hideTip() { clearTimeout(tipTimer); tip.hidden = true; }

  // --- Title bar. Dragging it anywhere but a button moves the window, from
  // the press GTK saw, once the pointer moves: a double click still arrives
  // and maximizes.
  const collapseBtn = barButton(strokeIcon('down', 17), 'Collapse', () => run('collapse'));
  const pinBtn = barButton(strokeIcon('pin', 17), 'Always on top', () => run('pin'), 'pin');
  const moreBtn = barButton(strokeIcon('more', 17), 'Note menu', () => openNoteMenu(moreBtn), 'more');
  const hideBtn = barButton(strokeIcon('cross', 17), 'Hide note', () => run('hide'));
  titleBar.prepend(collapseBtn);
  titleBar.append(pinBtn, moreBtn, hideBtn);
  tipFor(collapseBtn, {label: 'Collapse'});
  tipFor(pinBtn, ACTION.pin);
  tipFor(moreBtn, {label: 'Note menu'});
  tipFor(hideBtn, ACTION.hide);
  let press = null;
  titleBar.addEventListener('mousedown', event => {
    if (event.button !== 0 || event.target.closest('button') || titleText.isContentEditable) return;
    event.preventDefault();
    press = event.detail > 1 ? null : {x: event.screenX, y: event.screenY};
  });
  document.addEventListener('mousemove', event => {
    if (!press || !(event.buttons & 1)) { press = null; return; }
    if (Math.abs(event.screenX - press.x) + Math.abs(event.screenY - press.y) < 4) return;
    press = null;
    post({type: 'move'});
  });
  document.addEventListener('mouseup', () => { press = null; });
  titleBar.addEventListener('dblclick', event => {
    if (event.target.closest('button') || titleText.isContentEditable) return;
    post({type: 'maximize'});
  });
  titleBar.addEventListener('contextmenu', event => {
    event.preventDefault();
    openNoteMenu(null, {x: event.clientX, y: event.clientY});
  });

  // --- Toolbar: the text's actions; those that do not fit go into ＋.
  const tools = TOOLBAR.map(id => {
    if (id === '|') return {id, node: el('span', {class: 'bar-sep'})};
    const action = ACTION[id];
    const content = id === 'bold' ? el('b', {class: 'glyph'}, 'B') : strokeIcon(action.icon, 19);
    const node = barButton(content, action.label, () => run(id), 'tool');
    tipFor(node, action);
    return {id, node};
  });
  const plusBtn = barButton(strokeIcon('plus', 19), 'More to insert', () => openMoreMenu());
  tipFor(plusBtn, {label: 'More to insert'});
  const findBtn = barButton(strokeIcon('search', 19), ACTION.find.label, () => openFind(), 'find-btn');
  tipFor(findBtn, ACTION.find);
  bottomBar.append(...tools.map(t => t.node), plusBtn, el('span', {class: 'bar-space'}), findBtn);
  let overflow = [];
  function layoutToolbar() {
    tools.forEach(t => { t.node.hidden = false; });
    overflow = [];
    // A pixel or two over is rounding, not too many buttons: at a scale like
    // 150% the widths are fractions, and scrollWidth rounds up.
    const room = () => bottomBar.scrollWidth <= bottomBar.clientWidth + 2;
    for (let i = tools.length - 1; i >= 0 && !room(); i--) {
      tools[i].node.hidden = true;
      if (tools[i].id !== '|') overflow.unshift(tools[i].id);
    }
    // No divider at the end.
    const shown = tools.filter(t => !t.node.hidden);
    if (shown.length && shown[shown.length - 1].id === '|') shown[shown.length - 1].node.hidden = true;
  }
  new ResizeObserver(layoutToolbar).observe(bottomBar);

  // The toolbar shows what is on at the cursor and what cannot be done.
  function refreshTools() {
    const c = ctx();
    for (const t of tools) {
      if (t.id === '|') continue;
      const action = ACTION[t.id];
      const on = !!(action.active && action.active(c));
      t.node.classList.toggle('on', on);
      // Said to the desktop too, as a toggle's state.
      if (action.active) t.node.setAttribute('aria-pressed', String(on));
      t.node.classList.toggle('off', !enabled(action, c));
    }
    refreshFindCount();
  }

  // --- Edges and corners resize the window.
  for (const edge of ['n', 's', 'e', 'w', 'ne', 'nw', 'se', 'sw']) {
    note.append(el('div', {class: 'grip grip-' + edge, onmousedown: event => {
      if (event.button !== 0) return;
      event.preventDefault();
      post({type: 'resize', edge});
    }}));
  }

  // --- Find bar.
  const findInput = el('input', {class: 'find-input', type: 'text', spellcheck: 'false', 'aria-label': 'Find',
    placeholder: 'Find'});
  const findCount = el('span', {class: 'find-count'});
  const caseBtn = el('button', {class: 'find-toggle', title: 'Match case (Alt+C)', tabindex: '-1'}, 'Aa');
  const regexBtn = el('button', {class: 'find-toggle', title: 'Regular expression (Alt+R)', tabindex: '-1'}, '.*');
  const allBtn = el('button', {class: 'find-toggle all', title: 'Find in every note, hidden ones too (Alt+A)',
    tabindex: '-1', 'aria-pressed': 'false'}, 'All notes');
  const prevBtn = barButton(strokeIcon('up', 16), 'Previous match (Shift+Enter)', () => step(editor.view, -1));
  const nextBtn = barButton(strokeIcon('down', 16), 'Next match (Enter)', () => step(editor.view, 1));
  const findBar = el('div', {class: 'find-bar', hidden: true},
    el('div', {class: 'find-box'}, strokeIcon('search', 14), findInput, findCount, caseBtn, regexBtn),
    // All notes beside Close; the arrows keep their room in All notes, so
    // nothing moves as it is turned on and off. Together, so a narrow note
    // puts them all below the box.
    el('div', {class: 'find-tools'}, prevBtn, nextBtn, allBtn,
      barButton(strokeIcon('cross', 16), 'Close (Esc)', () => closeFind())));
  titleBar.after(findBar);

  // All notes: the matches in every note, listed in place of the text; a
  // match chosen shows its note and finds the query there.
  const results = el('div', {class: 'all-results', role: 'listbox', hidden: true});
  scrollBox.before(results);
  let allMode = false, resultRows = [], resultIndex = -1, searchTimer = null;
  // The row to light when the list comes back, found again as it was.
  let keepIndex = -1;
  // Match case, regular expression, and All notes stay as last set, in
  // every note and the next time Ynote starts (the app keeps them).
  const options = () => props.findOptions || {};
  function saveOptions(change) {
    props.findOptions = {...options(), ...change};
    post({type: 'find-options', options: props.findOptions});
  }
  function setAllMode(on, save = true) {
    allMode = on;
    if (save) saveOptions({all: on});
    allBtn.classList.toggle('on', on);
    allBtn.setAttribute('aria-pressed', String(on));
    results.hidden = !on;
    scrollBox.hidden = on;
    prevBtn.classList.toggle('away', on);
    nextBtn.classList.toggle('away', on);
    if (on) {
      setFind(editor.view, {query: ''});
      searchAll();
    } else {
      setFind(editor.view, {query: findInput.value, current: 0});
    }
    refreshFindCount();
    findInput.focus();
  }
  allBtn.addEventListener('mousedown', event => event.preventDefault());
  allBtn.addEventListener('click', () => setAllMode(!allMode));
  function searchAll() {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(() => post({type: 'search-all', query: findInput.value,
      caseSensitive: !!options().caseSensitive, regex: !!options().regex}), 80);
  }
  // The list found again, as when a note in it is shown or hidden: its tags
  // follow, and the row lit stays.
  function refreshResults() {
    if (!allMode || findBar.hidden) return;
    keepIndex = resultIndex;
    searchAll();
  }
  function lightResult(i) {
    if (resultRows[resultIndex]) resultRows[resultIndex].classList.remove('sel');
    resultIndex = i;
    if (resultRows[i]) {
      resultRows[i].classList.add('sel');
      resultRows[i].scrollIntoView({block: 'nearest'});
    }
  }
  function showResults(query, list) {
    if (!allMode || findBar.hidden || query !== findInput.value) return;
    resultRows = list.map(m => {
      const row = el('div', {class: 'result', role: 'option'},
        el('b', {}, m.title || 'Untitled'), el('span', {class: 'snippet'}, mark(m.snippet, m.start, m.end)),
        m.tag ? el('span', {class: 'tag'}, m.tag) : null);
      row.addEventListener('mousedown', event => event.preventDefault());
      row.addEventListener('click', () => openMatch(m));
      return row;
    });
    results.replaceChildren(...(resultRows.length ? resultRows
      : [el('div', {class: 'no-results'}, query ? 'No note has this' : '')]));
    const keep = keepIndex;
    keepIndex = -1;
    resultIndex = -1;
    lightResult(keep >= 0 ? Math.min(keep, resultRows.length - 1) : 0);
    findCount.textContent = query ? String(list.length) : '';
  }
  // The match in a snippet, from where the app found it.
  function mark(text, start, end) {
    if (start === undefined || start < 0 || end <= start) return [text];
    return [text.slice(0, start), el('mark', {}, text.slice(start, end)), text.slice(end)];
  }
  // A match chosen shows its note, which finds the query in its own text,
  // at that match. A match in another note leaves this note's list as it is, to choose the
  // next; one in this note turns this find to it (ynote.find()).
  function openMatch(m) {
    post({type: 'open-match', id: m.id, query: findInput.value, nth: m.nth});
  }
  const findState = () => findKey.getState(editor.view.state);
  findInput.addEventListener('input', () => {
    keepIndex = -1;
    if (allMode) searchAll();
    else setFind(editor.view, {query: findInput.value, current: 0});
  });
  const toggle = (button, key) => {
    button.addEventListener('mousedown', event => event.preventDefault());
    button.addEventListener('click', () => {
      const on = !options()[key];
      saveOptions({[key]: on});
      button.classList.toggle('on', on);
      if (allMode) searchAll();
      else setFind(editor.view, {[key]: on});
    });
  };
  toggle(caseBtn, 'caseSensitive');
  toggle(regexBtn, 'regex');
  findInput.addEventListener('keydown', event => {
    if (allMode && event.key === 'ArrowDown') { event.preventDefault(); lightResult(Math.min(resultIndex + 1, resultRows.length - 1)); }
    else if (allMode && event.key === 'ArrowUp') { event.preventDefault(); lightResult(Math.max(resultIndex - 1, 0)); }
    else if (allMode && event.key === 'Enter') { event.preventDefault(); if (resultRows[resultIndex]) resultRows[resultIndex].click(); }
    else if (event.altKey && (event.key === 'a' || event.key === 'A')) { event.preventDefault(); allBtn.click(); }
    else if (event.key === 'Enter') { event.preventDefault(); step(editor.view, event.shiftKey ? -1 : 1); }
    else if (event.key === 'Escape') { event.preventDefault(); closeFind(); }
    else if (event.altKey && (event.key === 'c' || event.key === 'C')) { event.preventDefault(); caseBtn.click(); }
    else if (event.altKey && (event.key === 'r' || event.key === 'R')) { event.preventDefault(); regexBtn.click(); }
    event.stopPropagation();
  });
  // Whatever is pasted into the find bar is plain text: what a note copied
  // goes in without its Markdown (web_note_window.py sends it).
  findInput.addEventListener('paste', event => {
    event.preventDefault();
    post({type: 'find-paste'});
  });
  function pasteFind(text) {
    // The bar is one line.
    const line = text.replace(/\s*\n\s*/g, ' ');
    if (!line || findBar.hidden) return;
    findInput.focus();
    // As typed: the query is found again, and Ctrl+Z undoes it.
    if (!document.execCommand('insertText', false, line)) {
      findInput.setRangeText(line, findInput.selectionStart, findInput.selectionEnd, 'end');
      findInput.dispatchEvent(new Event('input'));
    }
  }
  // A query given, as for a match chosen in All notes, is found at its
  // nth match, the one chosen.
  function openFind(query, nth = 0) {
    if (props.collapsed) post({type: 'collapse'});
    const o = options();
    caseBtn.classList.toggle('on', !!o.caseSensitive);
    regexBtn.classList.toggle('on', !!o.regex);
    setFind(editor.view, {caseSensitive: !!o.caseSensitive, regex: !!o.regex});
    // A query given, as for a note chosen in All notes, is this note's.
    const all = typeof query === 'string' ? false : !!o.all;
    if (all !== allMode) setAllMode(all, false);
    findBar.hidden = false;
    findBtn.classList.add('open');
    const {from, to} = editor.view.state.selection;
    const selected = editor.view.state.doc.textBetween(from, to);
    if (typeof query === 'string') findInput.value = query;
    else if (selected && !selected.includes('\n')) findInput.value = selected;
    findInput.focus();
    findInput.select();
    if (allMode) searchAll();
    else setFind(editor.view, {query: findInput.value, current: typeof query === 'string' ? nth : 0});
  }
  function closeFind() {
    if (findBar.hidden) return;
    // Back to the note's text without finding in it again: that showed this
    // note's count, which the next open in All notes flashed.
    if (allMode) {
      allMode = false;
      results.hidden = true;
      scrollBox.hidden = false;
      allBtn.classList.remove('on');
      prevBtn.classList.remove('away');
      nextBtn.classList.remove('away');
    }
    findCount.textContent = '';
    findBar.hidden = true;
    findBtn.classList.remove('open');
    endFind(editor.view);
    editor.view.focus();
  }
  function refreshFindCount() {
    if (findBar.hidden || allMode) return;
    const {matches, current, error, query} = findState();
    findCount.textContent = error ? 'error' : query ? (matches.length ? `${current + 1}/${matches.length}` : '0/0') : '';
    findCount.title = error || '';
    findInput.classList.toggle('none', !!query && !matches.length);
  }

  // --- Menus. One is open at a time; the app shows it and sends back the
  // id of the item chosen, to the handler kept here.
  let openMenu = null;
  function popup(name, items, anchor, {side = 'below', button = null, byKeys = false, input = true, extra = {}} = {}) {
    closeMenu();
    hideTip();
    openMenu = {name, button};
    if (button) button.classList.add('open');
    post({type: 'popup', spec: {items, byKeys, ...extra}, anchor: rectOf(anchor), side, input});
    return openMenu;
  }

  // The emoji picker, at the cursor: typing in it finds emoji by name.
  // Link…: its text and address, at the selection, or for the link the
  // cursor or the selection is in, to change or take away: a link is one
  // whole, part of it selected changes all of it. A selection that is an
  // address takes it as the address too.
  // The whole run of text with one link around from..to, in one line, or
  // null.
  function linkRun(state, from, to = from) {
    const $from = state.doc.resolve(from);
    if (!$from.parent.isTextblock || !$from.sameParent(state.doc.resolve(to))) return null;
    const type = schema.marks.link;
    const mark = type.isInSet($from.marks()) || ($from.nodeBefore && type.isInSet($from.nodeBefore.marks))
      || ($from.nodeAfter && type.isInSet($from.nodeAfter.marks));
    if (!mark) return null;
    let pos = $from.start(), run = null, hit = null;
    $from.parent.forEach(child => {
      const end = pos + child.nodeSize;
      if (child.isText && mark.isInSet(child.marks)) {
        if (run) run.to = end; else run = {from: pos, to: end};
        if (run.from <= from && to <= run.to) hit = run;
      } else run = null;
      pos = end;
    });
    return hit && {...hit, text: state.doc.textBetween(hit.from, hit.to), href: mark.attrs.href, editing: true};
  }
  function linkRange(state) {
    const {from, to, empty} = state.selection;
    // The link the cursor, or all the selection, is in.
    const run = linkRun(state, from, to);
    if (run) return run;
    if (!empty) {
      const text = state.doc.textBetween(from, to, ' ');
      const typed = /^https?:\/\/\S+$/.test(text) ? text : '';
      return {from, to, text, href: typed, editing: false};
    }
    return {from, to, text: '', href: '', editing: false};
  }
  // range: what to make a link, as the link a right click was on; else the
  // selection's (linkRange()).
  function openLink(range = null) {
    setTimeout(() => {
      range = range || linkRange(editor.view.state);
      const at = editor.view.coordsAtPos(range.from);
      popup('link', [], {x: at.left, y: at.top, height: at.bottom - at.top},
        {extra: {link: {text: range.text, href: range.href, editing: range.editing}}}).range = range;
    }, 60);
  }
  function applyLink(range, value) {
    editor.run((state, dispatch) => {
      const type = schema.marks.link;
      const href = (value.href || '').trim();
      const tr = state.tr;
      if (!href) {
        if (range.editing) tr.removeMark(range.from, range.to, type);
      } else {
        const text = value.text || href;
        // The formats of the text it takes the place of, as bold, kept.
        const $at = state.doc.resolve(range.to > range.from ? range.from + 1 : range.from);
        const marks = type.create({href}).addToSet($at.marks().filter(m => m.type !== type));
        tr.replaceWith(range.from, range.to, schema.text(text, marks));
        tr.setSelection(TextSelection.create(tr.doc, range.from + text.length));
        tr.removeStoredMark(type);
      }
      dispatch(tr.scrollIntoView());
      return true;
    });
  }

  // Opened a moment later: chosen from a menu, it opens after that menu
  // has closed, which would otherwise close it too.
  function openEmoji() {
    setTimeout(() => {
      const at = editor.view.coordsAtPos(editor.view.state.selection.head);
      popup('emoji', [], {x: at.left, y: at.top, height: at.bottom - at.top},
        {extra: {emoji: {recent: props.emojiRecent || []}}});
    }, 60);
  }

  // The table picker, at the cursor: a grid to choose the table's size in,
  // opened on 3 × 3 so that Enter alone makes the usual table.
  function openTablePicker() {
    setTimeout(() => {
      const at = editor.view.coordsAtPos(editor.view.state.selection.head);
      popup('table', [], {x: at.left, y: at.top, height: at.bottom - at.top}, {extra: {table: cmd.TABLE_PICK}});
    }, 60);
  }

  // --- The / menu follows the text: shown again as the query changes,
  // closed when it ends. It takes no keys; the editor passes it these.
  let slashQuery = null;
  function refreshSlash() {
    const s = slashKey.getState(editor.view.state);
    const items = s.active
      ? slashMatches(SLASH.map(id => ACTION[id]), s.query).filter(a => enabled(a, ctx())) : [];
    if (!items.length) {
      slashQuery = null;
      if (openMenu && openMenu.name === 'slash') { closeMenu(); post({type: 'popup-close'}); }
      return;
    }
    if (openMenu && openMenu.name === 'slash' && slashQuery === s.query) return;
    slashQuery = s.query;
    const at = editor.view.coordsAtPos(s.from);
    const rows = items.map(a => menuRow(a, ctx()));
    popup('slash', rows, {x: at.left, y: at.top, height: at.bottom - at.top}, {byKeys: true, input: false});
  }
  function slashKeyPressed(key) {
    if (!openMenu || openMenu.name !== 'slash') return false;
    post({type: 'popup-key', key});
    return true;
  }

  // --- The [[ list of notes, which follows the text as the / menu does.
  // The notes are asked of the app as it opens, so it shows them as they
  // are now (noteList()).
  let notes = null, notesFrom = -1, notesShown = null;
  const NOTE_ROWS = 8;
  function refreshNotePick() {
    const s = notePick(editor.view.state);
    if (s.active && s.from !== notesFrom) {
      notesFrom = s.from;
      notes = null;
      post({type: 'note-list'});
    }
    if (!s.active) notesFrom = -1;
    const items = s.active && notes ? notePickRows(s.query) : [];
    if (!items.length) {
      notesShown = null;
      if (openMenu && openMenu.name === 'notes') { closeMenu(); post({type: 'popup-close'}); }
      return;
    }
    const key = JSON.stringify(items);
    if (openMenu && openMenu.name === 'notes' && notesShown === key) return;
    notesShown = key;
    const at = editor.view.coordsAtPos(s.from);
    popup('notes', items, {x: at.left, y: at.top, height: at.bottom - at.top}, {byKeys: true, input: false});
  }
  const noteCard = n => ({
    id: 'note:' + n.id, label: n.label, colorName: n.color,
    md: n.state === 'shown' ? null : n.state === 'archived' ? 'Archived' : 'Hidden'});
  function notePickRows(query) {
    const rows = noteMatches(notes, query).slice(0, NOTE_ROWS).map(noteCard);
    const name = query.trim();
    if (name && !notes.some(n => n.title.trim().toLowerCase() === name.toLowerCase())) {
      rows.push({id: 'new-note', icon: 'plus', label: `New note “${name}”`});
    }
    return rows;
  }
  function noteList(list) {
    notes = list || [];
    if (noteLinkAsked) { noteLinkAsked = false; showNoteLink(); return; }
    notesShown = null;
    refreshNotePick();
  }
  function notePickKeyPressed(key) {
    if (!openMenu || openMenu.name !== 'notes') return false;
    post({type: 'popup-key', key});
    return true;
  }
  // A note chosen in the list: [[ and what was typed after it become the
  // link to it, its text the note's name; New note makes one of the name.
  function pickNote(id) {
    editor.run((state, dispatch) => {
      const s = notePick(state);
      if (!s.active) return false;
      const to = state.selection.from;
      if (id === 'new-note') {
        dispatch(noteLinkTr(state, s.from, to, null, s.query.trim()).scrollIntoView());
      } else {
        const note = (notes || []).find(n => 'note:' + n.id === id);
        if (note) dispatch(noteLinkTr(state, s.from, to, note.id, note.label).scrollIntoView());
      }
      return true;
    });
  }

  // Link to note: the same notes in a menu with a field of its own, so
  // nothing is written into the text until one is chosen, and closing the
  // menu leaves the text as it was. Opened a moment later, as openEmoji().
  let noteLinkAsked = false;
  function openNoteLink() {
    setTimeout(() => { noteLinkAsked = true; post({type: 'note-list'}); }, 60);
  }
  function showNoteLink() {
    const at = editor.view.coordsAtPos(editor.view.state.selection.from);
    popup('note-link', [
      {search: {id: 'find-note', placeholder: notes.length ? 'Find a note, or name a new one' : 'Name a new note'}},
      ...notes.map(noteCard), {newNote: true},
    ], {x: at.left, y: at.top, height: at.bottom - at.top});
  }
  // The note chosen, or New note with the name typed, becomes a link at the
  // cursor; text selected becomes the link itself, as with Link….
  function linkNote(id, name) {
    const note = id === 'new-note' ? null : notes.find(n => 'note:' + n.id === id);
    if (!note && !name) return;
    editor.run((state, dispatch) => {
      const {from, to, empty} = state.selection;
      const target = note ? note.id : null, title = note ? note.label : name;
      dispatch((empty ? noteLinkTr(state, from, to, target, title)
        : noteLinkSelectionTr(state, target, title)).scrollIntoView());
      return true;
    });
  }
  function closeMenu() {
    if (!openMenu) return;
    if (openMenu.button) openMenu.button.classList.remove('open');
    openMenu = null;
  }
  function rectOf(anchor) {
    if (anchor instanceof Element) {
      const r = anchor.getBoundingClientRect();
      return {x: r.left, y: r.top, width: r.width, height: r.height};
    }
    return {x: anchor.x, y: anchor.y, width: anchor.width || 0, height: anchor.height || 0};
  }
  function toggleMenu(button, open) {
    if (button && openMenu && openMenu.button === button) { post({type: 'popup-close'}); return; }
    open();
  }

  function openHelp() {
    const r = note.getBoundingClientRect();
    post({type: 'popup', spec: {items: menus.helpPage(ACTIONS, props), columns: true},
      anchor: {x: r.left + 16, y: r.top + 40, width: 0, height: 0}, side: 'below', input: true});
    openMenu = {name: 'help', button: null};
  }

  function openMoreMenu() {
    toggleMenu(plusBtn, () => popup('more', menus.moreMenu(ctx(), overflow), plusBtn, {side: 'above', button: plusBtn}));
  }
  function openNoteMenu(button, point) {
    toggleMenu(button, () => popup('note', menus.noteMenu(ctx(), props), button || point, {button}));
  }
  function openContextMenu(point, byKeys = false) {
    const state = editor.view.state;
    const link = linkAt(point);
    const menu = popup('context', menus.contextMenu(state, {link, hasSelection: !state.selection.empty}), point, {byKeys});
    // What the menu was made for: the selection could change while it is
    // open, as cells selected became a cursor once the menu took the focus.
    // The link's whole run under the click, which Edit link… changes,
    // whatever is selected: a selection from another line into part of it
    // made a link of that selection, and left the rest of the old link.
    const at = link && point && editor.view.posAtCoords({left: point.x, top: point.y});
    const linkRunAt = at ? linkRun(state, at.pos) || linkRun(state, Math.max(0, at.pos - 1)) : null;
    Object.assign(menu, {link, linkRun: linkRunAt, doc: state.doc, selection: state.selection});
  }
  function linkAt(point) {
    const target = point && document.elementFromPoint(point.x, point.y);
    const link = target && target.closest && target.closest('.link');
    return link ? link.dataset.url : null;
  }
  // A right click does not select the word under it, as WebKit would: the
  // selection kept through a table's change from the menu broke the keys
  // after it. It only moves the cursor, below.
  // Nor does the editor see the press, which put the cursor where it was
  // and so took away cells selected.
  editor.view.dom.addEventListener('mousedown', event => {
    if (event.button !== 2) return;
    event.preventDefault();
    event.stopImmediatePropagation();
  }, true);
  editor.view.dom.addEventListener('contextmenu', event => {
    event.preventDefault();
    // A right click off the selection moves the cursor there first, so a
    // table's menu acts on the cell clicked.
    const pos = clickedPos(event);
    if (pos != null && !onSelection(editor.view.state, pos)) {
      editor.run((state, dispatch) => {
        dispatch(state.tr.setSelection(TextSelection.near(state.doc.resolve(pos))));
        return true;
      });
    }
    openContextMenu({x: event.clientX, y: event.clientY});
  });
  // Where a click is in the text; in a cell, also on its padding, where
  // the editor finds no text.
  function clickedPos(event) {
    const at = editor.view.posAtCoords({left: event.clientX, top: event.clientY});
    const target = document.elementFromPoint(event.clientX, event.clientY);
    const cell = target && target.closest && target.closest('td, th');
    if (cell && editor.view.dom.contains(cell)) {
      const start = editor.view.posAtDOM(cell, 0);
      const end = start + editor.view.state.doc.resolve(start).parent.content.size;
      if (!at || at.pos < start || at.pos > end) return start;
    }
    return at ? at.pos : null;
  }
  // Whether pos is in what is selected: in one of the cells selected, not
  // only between the first and the last.
  function onSelection(state, pos) {
    const {selection} = state;
    if (selection instanceof CellSelection) {
      const $cell = cellAround(state.doc.resolve(pos));
      let inside = false;
      if ($cell) selection.forEachCell((_cell, at) => { if (at === $cell.pos) inside = true; });
      return inside;
    }
    return pos >= selection.from && pos <= selection.to;
  }

  function pick(id, value) {
    const menu = openMenu;
    closeMenu();
    if (!menu) return;
    if (menu.name === 'link') {
      if (id === 'link' && value) applyLink(menu.range, value);
      else if (id === 'unlink') applyLink(menu.range, {href: ''});
      return;
    }
    if (menu.name === 'help') {
      if (id === 'project') post({type: 'open-link', url: menus.PROJECT_URL});
      else if (id === 'release') post({type: 'open-link', url: menus.PROJECT_URL + '/releases/latest'});
      return;
    }
    if (menu.name === 'emoji') {
      if (!value) return;
      editor.run((state, dispatch) => { dispatch(state.tr.insertText(value).scrollIntoView()); return true; });
      post({type: 'emoji-used', emoji: value});
      return;
    }
    if (menu.name === 'table') {
      if (value) editor.run(cmd.insertTable(value.cols, value.rows));
      return;
    }
    if (menu.name === 'notes') {
      pickNote(id);
      return;
    }
    if (menu.name === 'note-link') {
      linkNote(id, value);
      return;
    }
    if (menu.name === 'slash') {
      // The / and what was typed after it go; the action takes their place.
      editor.run((state, dispatch) => {
        const s = slashKey.getState(state);
        if (s.active) dispatch(state.tr.delete(s.from, state.selection.from).setMeta(slashKey, 'end'));
        return true;
      });
      run(id);
      return;
    }
    if (menu.name === 'context') {
      const {state} = editor.view;
      if (menu.doc === state.doc && !state.selection.eq(menu.selection)) {
        editor.view.dispatch(state.tr.setSelection(menu.selection));
      }
      if (['link', 'expand', 'undo', 'redo'].includes(id)) run(id);
      else if (id === 'shell') editor.run(cmd.toggleShell);
      else if (id === 'no-terminal') editor.run(cmd.toggleTerminal);
      else if (id === 'run' || id === 'run-stop' || id === 'run-output') {
        const block = cmd.ancestor(editor.view.state, schema.nodes.code_block);
        const act = {run: runBlock, 'run-stop': stopBlock, 'run-output': showOutput}[id];
        if (block) act(editor.view, post, block.pos);
      }
      else if (id === 'edit-link') openLink(menu.linkRun);
      else if (id === 'open-link') post({type: 'open-link', url: menu.link});
      else if (id === 'copy-link') post({type: 'copy-link', url: menu.link});
      else if (id === 'show-in-folder') post({type: 'show-in-folder', url: menu.link});
      else if (['cut', 'copy', 'copy-plain', 'paste', 'paste-plain'].includes(id)) window.ynote.clipboard(id);
      else if (menus.BLOCK_ACTIONS[id]) editor.run(menus.BLOCK_ACTIONS[id]);
      return;
    }
    run(id);
  }
  function change(id, value) {
    if (id === 'color') post({type: 'set-color', color: value});
    else if (id === 'opacity') { props.opacity = value; post({type: 'set-opacity', opacity: value}); }
    else if (id === 'solid-in-use') { props.solidInUse = value; post({type: 'set-solid-in-use', value}); }
    else if (id === 'toolbar') { set({toolbar: value}); post({type: 'set-toolbar', value}); }
    else if (id === 'font-size') { set({fontSize: value}); post({type: 'set-font-size', size: value}); }
  }

  // --- Keys of the note, beside the editor's.
  document.addEventListener('keydown', event => {
    const ctrl = event.ctrlKey && !event.altKey && !event.metaKey;
    const key = event.key.length === 1 ? event.key.toLowerCase() : event.key;
    let id = null;
    if (event.key === 'F2') id = 'rename';
    else if (event.key === 'F1') id = 'help';
    else if (ctrl && !event.shiftKey && key === 'n') id = 'new-note';
    else if (ctrl && !event.shiftKey && key === 'w') id = 'hide';
    else if (ctrl && !event.shiftKey && key === 'o') {
      // By keys, the list hangs below the title bar, wherever the pointer is.
      event.preventDefault();
      post({type: 'hidden-notes', keys: true});
      return;
    }
    else if (ctrl && !event.shiftKey && key === 'f') id = 'find';
    else if (ctrl && event.shiftKey && key === 'm') id = 'copy-markdown';
    else if (ctrl && !event.shiftKey && key === 'k') id = 'link';
    else if (event.key === 'Escape' && !findBar.hidden) { event.preventDefault(); closeFind(); return; }
    else if (event.key === 'ContextMenu' || (event.key === 'F10' && event.shiftKey)) {
      event.preventDefault();
      const coords = editor.view.coordsAtPos(editor.view.state.selection.head);
      openContextMenu({x: coords.left, y: coords.bottom}, true);
      return;
    }
    if (id) { event.preventDefault(); run(id); }
  });

  editor.view.setProps({dispatchTransaction(tr) {
    editor.view.updateState(editor.view.state.apply(tr));
    refreshTools();
    refreshSlash();
    refreshNotePick();
  }});

  // --- Rename in place: Enter keeps it, Esc puts the old one back.
  function editTitle() {
    if (props.collapsed) post({type: 'collapse'});
    titleText.textContent = props.title;
    titleText.contentEditable = 'plaintext-only';
    titleText.focus();
    const range = document.createRange();
    range.selectNodeContents(titleText);
    getSelection().removeAllRanges();
    getSelection().addRange(range);
  }
  function endTitleEdit(keep) {
    if (!titleText.isContentEditable) return;
    titleText.contentEditable = 'false';
    const title = titleText.textContent.trim();
    if (keep && title !== props.title) {
      props.title = title;
      post({type: 'title', title});
    }
    renderTitle();
    editor.view.focus();
  }
  titleText.addEventListener('keydown', event => {
    event.stopPropagation();
    if (event.key === 'Enter') { event.preventDefault(); endTitleEdit(true); }
    if (event.key === 'Escape') { event.preventDefault(); endTitleEdit(false); }
  });
  titleText.addEventListener('blur', () => endTitleEdit(true));
  function renderTitle() {
    titleText.textContent = props.title || 'Untitled';
    titleText.classList.toggle('untitled', !props.title);
    // A long title typed scrolled the field to its end, and it stayed so,
    // showing nothing: it shows from its start, ending in an ellipsis.
    titleText.scrollLeft = 0;
  }

  // --- Delete: asked on the note itself, with Hide offered to keep it. A
  // note with no title and nothing in it, as a new one, goes at once: there
  // is nothing to lose.
  function isEmpty() {
    const doc = editor.doc();
    let empty = !props.title;
    doc.forEach(block => { if (block.type.name !== 'paragraph' || block.content.size) empty = false; });
    return empty;
  }
  function confirmDelete() {
    if (isEmpty()) { post({type: 'delete'}); return; }
    if (props.collapsed) post({type: 'collapse'});
    const name = props.title ? `“${props.title}”` : 'this note';
    const close = () => { veil.remove(); editor.view.focus(); };
    const veil = el('div', {class: 'veil'},
      el('div', {class: 'sheet', role: 'alertdialog', 'aria-label': `Delete ${name}?`},
        el('b', {}, `Delete ${name}?`),
        el('span', {}, 'Its text and images go away. Hide it instead to keep it.'),
        el('div', {class: 'sheet-buttons'},
          el('button', {class: 'btn', onclick: close}, 'Cancel'),
          el('button', {class: 'btn', onclick: () => { veil.remove(); run('hide'); }}, 'Hide'),
          el('button', {class: 'btn danger', onclick: () => post({type: 'delete'})}, 'Delete'))));
    veil.addEventListener('keydown', event => {
      event.stopPropagation();
      if (event.key === 'Escape') { event.preventDefault(); close(); }
    });
    note.append(veil);
    veil.querySelector('.danger').focus();
  }

  function set(next) {
    props = {...props, ...next};
    if ('title' in next && !titleText.isContentEditable) renderTitle();
    if ('color' in next) {
      const c = PALETTE[next.color] || PALETTE[DEFAULT_COLOR];
      root.style.setProperty('--paper', c.paper);
      root.style.setProperty('--bar', c.bar);
      root.style.setProperty('--soft', c.soft);
    }
    if ('fontSize' in next) root.style.setProperty('--font-size', next.fontSize + 'px');
    if ('bodyOpacity' in next) root.style.setProperty('--body-opacity', next.bodyOpacity);
    if ('composited' in next) root.classList.toggle('square', !next.composited);
    if ('pinned' in next) pinBtn.classList.toggle('on', next.pinned);
    if ('collapsed' in next) {
      note.classList.toggle('collapsed', next.collapsed);
      collapseBtn.replaceChildren(strokeIcon(next.collapsed ? 'right' : 'down', 17));
      collapseBtn.setAttribute('aria-label', next.collapsed ? 'Expand' : 'Collapse');
      if (next.collapsed) closeFind();
    }
    if ('maximized' in next) root.classList.toggle('maximized', next.maximized);
    if ('toolbar' in next) note.classList.toggle('no-toolbar', !next.toolbar);
    // Sent whenever a note is shown, hidden, archived, or unarchived.
    if ('hiddenCount' in next) refreshResults();
  }

  renderTitle();
  const chrome = {set, editTitle, confirmDelete, openFind, closeFind, pasteFind, pick, change, closed: closeMenu,
    refresh: refreshTools, slashKey: slashKeyPressed, notePickKey: notePickKeyPressed, noteList, allResults: showResults, openHelp, openEmoji, openTablePicker, openLink, openNoteLink};
  return chrome;
}
