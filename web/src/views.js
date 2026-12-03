// How an expand and a to-do are drawn: each has a button that is not text,
// beside the text it belongs to.
import {Plugin} from 'prosemirror-state';
import {Decoration, DecorationSet} from 'prosemirror-view';
import {setExpandOpen} from './commands.js';
import {setCollapsed} from './codefold.js';
import {stopState, failedStatus} from './runs.js';
import {isShell} from './schema.js';
import {strokeIcon} from './icons.js';

// The number of each item of a numbered list: 1. 2. 3., in a nested one
// a. b. c., then i. ii. iii., as in Confluence. It is text of the item's
// own, set as the list changes, not a CSS counter. (It was made so when
// WebKit 2.50, drawing by the GPU, left a counter as it was when an item
// before it went; nothing is drawn by the GPU now.)
const ROMAN = [[1000, 'm'], [900, 'cm'], [500, 'd'], [400, 'cd'], [100, 'c'], [90, 'xc'],
  [50, 'l'], [40, 'xl'], [10, 'x'], [9, 'ix'], [5, 'v'], [4, 'iv'], [1, 'i']];
function roman(n) {
  let out = '';
  for (const [value, letters] of ROMAN) for (; n >= value; n -= value) out += letters;
  return out;
}
function letters(n) {
  let out = '';
  for (; n > 0; n = Math.floor((n - 1) / 26)) out = String.fromCharCode(97 + (n - 1) % 26) + out;
  return out;
}
export function itemNumber(n, level) {
  return [String(n), letters(n), roman(n)][level % 3] + '.';
}

function numberDecorations(doc) {
  const decos = [];
  const walk = (node, start, level) => node.forEach((child, offset) => {
    const at = start + offset;
    if (child.type.name === 'ordered_list') {
      // An item with no line of its own has no number, and counts none.
      let n = 0;
      child.forEach((item, itemOffset) => {
        const from = at + 1 + itemOffset;
        const holder = item.firstChild && /_list$/.test(item.firstChild.type.name);
        decos.push(Decoration.node(from, from + item.nodeSize, {}, {number: holder ? '' : itemNumber(++n, level)}));
      });
    }
    if (!child.isTextblock && !child.isLeaf) {
      walk(child, at + 1, child.type.name === 'ordered_list' ? level + 1 : level);
    }
  });
  walk(doc, 0, 0);
  return DecorationSet.create(doc, decos);
}

export const numbersPlugin = new Plugin({
  state: {
    init: (_config, {doc}) => numberDecorations(doc),
    apply: (tr, set) => (tr.docChanged ? numberDecorations(tr.doc) : set),
  },
  props: {decorations(state) { return numbersPlugin.getState(state); }},
});

// A button that stays pressed once it acted, darker, until the pointer
// leaves it, and does nothing meanwhile: it shows it acted, which Run
// without a terminal shows nowhere else, and a click again is meant.
function doneButton(className, act) {
  const button = inertButton(className, () => {
    if (button.classList.contains('done')) return;
    act();
    button.classList.add('done');
    button.setAttribute('aria-disabled', 'true');
  });
  button.addEventListener('mouseleave', () => {
    button.classList.remove('done');
    button.removeAttribute('aria-disabled');
  });
  return button;
}

// A button inside the editor that acts on click without moving the cursor
// or taking focus from the text.
function inertButton(className, onClick) {
  const button = document.createElement('span');
  button.className = className;
  button.contentEditable = 'false';
  button.setAttribute('role', 'button');
  button.addEventListener('mousedown', event => {
    if (event.button !== 0) return;
    event.preventDefault();
    onClick();
  });
  return button;
}

export class ExpandView {
  constructor(node, view, getPos) {
    this.node = node;
    this.dom = document.createElement('div');
    this.dom.className = 'expand';
    this.toggle = inertButton('expand-toggle', () => {
      view.dispatch(setExpandOpen(view.state.tr, getPos(), !this.node.attrs.open));
    });
    this.toggle.appendChild(strokeIcon('down', 16));
    this.contentDOM = document.createElement('div');
    this.contentDOM.className = 'expand-content';
    this.dom.append(this.toggle, this.contentDOM);
    this.render();
  }
  render() {
    this.dom.classList.toggle('open', this.node.attrs.open);
    this.toggle.title = this.node.attrs.open ? 'Fold' : 'Open';
  }
  update(node) {
    if (node.type !== this.node.type) return false;
    this.node = node;
    this.render();
    return true;
  }
  ignoreMutation(mutation) {
    return !this.contentDOM.contains(mutation.target) || mutation.type === 'attributes' && mutation.target === this.dom;
  }
  stopEvent(event) { return this.toggle.contains(event.target); }
}

export class ListItemView {
  constructor(node, view, getPos, decorations) {
    this.node = node;
    this.dom = document.createElement('li');
    this.number = document.createElement('span');
    this.number.className = 'item-number';
    this.number.contentEditable = 'false';
    this.number.setAttribute('aria-hidden', 'true');
    this.setNumber(decorations);
    this.box = inertButton('todo-box', () => {
      const pos = getPos();
      view.dispatch(view.state.tr.setNodeMarkup(pos, null,
        {...this.node.attrs, checked: !this.node.attrs.checked}));
    });
    this.contentDOM = document.createElement('div');
    this.contentDOM.className = 'item-content';
    this.dom.append(this.number, this.box, this.contentDOM);
    this.render();
  }
  render() {
    const {checked} = this.node.attrs;
    const holder = !!this.node.firstChild && /_list$/.test(this.node.firstChild.type.name);
    this.dom.className = (holder ? 'holder ' : '') + (checked === null ? '' : checked ? 'todo done' : 'todo');
    this.box.hidden = checked === null || holder;
  }
  setNumber(decorations) {
    const deco = (decorations || []).find(d => d.spec.number);
    const text = deco ? deco.spec.number : '';
    if (this.number.textContent !== text) this.number.textContent = text;
  }
  update(node, decorations) {
    if (node.type !== this.node.type) return false;
    this.node = node;
    this.setNumber(decorations);
    this.render();
    return true;
  }
  ignoreMutation(mutation) {
    return !this.contentDOM.contains(mutation.target) || mutation.type === 'attributes' && mutation.target === this.dom;
  }
  stopEvent(event) { return this.box.contains(event.target); }
}

// A code block, with Collapse, Run, and Copy buttons that show while the
// mouse is over it. The buttons sit over the block by a grid, not by
// positioning: in a positioned box WebKit puts what Korean input composes
// on a line of its own.
//
// A block with a title has a head above its code: a chevron that collapses
// it, to its title alone, or expands it, and its title, a field to change.
// Collapse on a block with no title shows the head with its field to name
// it: Enter, or leaving it named, collapses it; Esc, or leaving it empty,
// does not. A title emptied expands the block.
export class CodeBlockView {
  constructor(node, view, getPos, onCopy, onRun, onStop, decorations, onLeave) {
    this.node = node;
    this.view = view;
    this.getPos = getPos;
    this.naming = false;
    this.runs = [];
    this.dom = document.createElement('div');
    this.dom.className = 'code-block';
    // The pre itself holds the text: with a code element inside it, WebKit
    // took the emptied code element away along with the last character
    // deleted, which the note never saw (ignoreMutation), so the note kept
    // that character while the block showed none, and it came back, or the
    // block stayed as an undrawn space.
    const pre = this.contentDOM = document.createElement('pre');
    // An icon alone, as in Confluence and Obsidian; a check for a moment
    // says it is copied.
    this.copy = doneButton('code-copy', () => onCopy(this.node.textContent));
    this.copy.append(strokeIcon('copy', 15));
    this.copy.title = 'Copy';
    this.copy.setAttribute('aria-label', 'Copy');
    // Run, on a block of shell commands: the line or lines selected in it,
    // else all of it, in a terminal (run.py). While a run without one goes
    // on, the button is Stop, shown, until it ends (runs.js); pressed, it
    // stays so until the pointer leaves, so a double click on Run never
    // stops what it started.
    this.run = doneButton('code-run', () => (stopState(this.runs) ? onStop(getPos()) : onRun(getPos())));
    this.runIcon = strokeIcon('run', 15);
    this.stopIcon = strokeIcon('stop', 15);
    this.run.append(this.runIcon, this.stopIcon);
    this.fold = inertButton('code-collapse', () => this.startNaming());
    this.fold.append(strokeIcon('up', 15));
    this.fold.title = 'Collapse block';
    this.fold.setAttribute('aria-label', 'Collapse block');
    this.tools = document.createElement('div');
    this.tools.className = 'code-tools';
    this.tools.contentEditable = 'false';
    this.tools.append(this.fold, this.run, this.copy);
    this.head = document.createElement('div');
    this.head.className = 'code-head';
    this.head.contentEditable = 'false';
    this.chevron = inertButton('code-fold', () => {
      if (this.naming) return;
      view.dispatch(setCollapsed(view.state.tr, getPos(), !this.node.attrs.collapsed));
    });
    this.chevron.append(strokeIcon('down', 15));
    this.title = document.createElement('input');
    this.title.className = 'code-title';
    this.title.type = 'text';
    this.title.spellcheck = false;
    this.title.placeholder = 'Title';
    this.title.setAttribute('aria-label', 'Code block title');
    this.title.addEventListener('keydown', event => {
      if (event.isComposing || event.keyCode === 229) return;
      if (event.key === 'Enter') { event.preventDefault(); this.done = true; this.commit(); view.focus(); }
      else if (event.key === 'Escape') {
        event.preventDefault();
        event.stopPropagation();
        this.done = true;
        this.title.value = this.node.attrs.title;
        this.naming = false;
        this.render();
        view.focus();
      } else if (!this.naming && !event.shiftKey && !event.ctrlKey && !event.altKey && !event.metaKey) {
        // Up and Down, and Left at its start or Right at its end, go out of
        // the title, as out of any line: it is the one place the keys had
        // no way out of, but Enter and Esc.
        const {selectionStart: from, selectionEnd: to, value} = this.title;
        const dir = event.key === 'ArrowUp' || (event.key === 'ArrowLeft' && !from && !to) ? -1
          : event.key === 'ArrowDown' || (event.key === 'ArrowRight' && from === value.length && to === value.length) ? 1 : 0;
        if (!dir) return;
        event.preventDefault();
        this.done = true;
        this.commit();
        const pos = getPos();
        if (pos !== undefined && onLeave) onLeave(view, pos, dir);
      }
    });
    this.title.addEventListener('focus', () => { this.done = false; });
    this.title.addEventListener('blur', () => { if (!this.done) this.commit(); });
    this.head.append(this.chevron, this.title);
    // A press on the head off its chevron and title: the caret stays where
    // it was, not lost in the head (codefold.js).
    this.head.addEventListener('mousedown', event => {
      if (event.button === 0 && event.target !== this.title && !this.chevron.contains(event.target)) event.preventDefault();
    });
    this.dom.append(this.head, pre, this.tools);
    this.setRuns(decorations);
    this.render();
    // Whether it scrolls sideways is measured once it is laid out, as its
    // text or the note's width changes.
    this.resized = new ResizeObserver(() => this.fit());
    this.resized.observe(pre);
  }
  // A block that scrolls sideways has its scrollbar right below its last
  // line, not over it (note.css .code-block.scrolls).
  fit() {
    const pre = this.contentDOM;
    this.dom.classList.toggle('scrolls', pre.scrollWidth > pre.clientWidth);
  }
  // Collapse on a block with no title: its field, to name it first.
  startNaming() {
    this.naming = true;
    this.render();
    this.title.focus();
  }
  // The title as typed: kept, and the block collapsed when it was named to
  // be; an empty one expands it.
  commit() {
    const value = this.title.value.trim();
    const naming = this.naming;
    this.naming = false;
    const {title, collapsed} = this.node.attrs;
    const pos = this.getPos();
    if (pos === undefined) return;
    const tr = this.view.state.tr;
    if (value !== title) tr.setNodeAttribute(pos, 'title', value);
    if (!value && collapsed) tr.setNodeAttribute(pos, 'collapsed', false);
    else if (value && naming && !collapsed) tr.setNodeAttribute(pos, 'collapsed', true);
    if (tr.steps.length) this.view.dispatch(tr);
    else this.render();
  }
  render() {
    const {title, collapsed} = this.node.attrs;
    const head = !!title || collapsed || this.naming;
    this.dom.classList.toggle('titled', head);
    this.dom.classList.toggle('collapsed', !!collapsed);
    this.fold.hidden = head;
    if (document.activeElement !== this.title) this.title.value = title;
    this.chevron.title = collapsed ? 'Expand block' : 'Collapse block';
    this.chevron.setAttribute('aria-label', this.chevron.title);
    const stop = stopState(this.runs);
    this.run.hidden = !isShell(this.node) && !stop;
    this.runIcon.style.display = stop ? 'none' : '';
    this.stopIcon.style.display = stop ? '' : 'none';
    this.run.classList.toggle('running', !!stop);
    this.run.classList.toggle('waiting', stop === 'wait');
    this.run.classList.toggle('force', stop === 'force');
    // The last run without a terminal ended in an error: shown, until run
    // again, so it is seen without opening its output.
    const failed = failedStatus(this.runs);
    this.run.classList.toggle('failed', failed !== null);
    const label = {stop: 'Stop', wait: 'Stopping…', force: 'Force stop'}[stop]
      || (this.node.attrs.terminal ? 'Run in a terminal' : 'Run without a terminal');
    this.run.title = failed !== null ? `Ended with status ${failed}` : label;
    this.run.setAttribute('aria-label', stop ? label.replace('…', '') : 'Run');
  }
  setRuns(decorations) {
    const deco = (decorations || []).find(d => d.spec.runs);
    this.runs = deco ? deco.spec.runs : [];
  }
  update(node, decorations) {
    if (node.type !== this.node.type) return false;
    this.node = node;
    this.setRuns(decorations);
    this.render();
    requestAnimationFrame(() => this.fit());
    return true;
  }
  destroy() { this.resized.disconnect(); }
  // The buttons and the head change by themselves; anything else taken from
  // the block, as its text was, is read again.
  ignoreMutation(mutation) {
    if (mutation.target === this.dom && mutation.type === 'childList') return false;
    return !this.contentDOM.contains(mutation.target);
  }
  stopEvent(event) { return this.tools.contains(event.target) || this.head.contains(event.target); }
}
