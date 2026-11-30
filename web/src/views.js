// How an expand and a to-do are drawn: each has a button that is not text,
// beside the text it belongs to.
import {Plugin} from 'prosemirror-state';
import {Decoration, DecorationSet} from 'prosemirror-view';
import {setExpandOpen, commandsToRun} from './commands.js';
import {isShell} from './schema.js';
import {strokeIcon} from './icons.js';

// The number of each item of a numbered list: 1. 2. 3., in a nested one
// a. b. c., then i. ii. iii., as in Confluence. It is text of the item's
// own, set as the list changes, not a CSS counter: WebKit 2.50, drawing by
// the GPU, left a counter as it was when an item before it went.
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
      child.forEach((item, itemOffset, i) => {
        const from = at + 1 + itemOffset;
        decos.push(Decoration.node(from, from + item.nodeSize, {}, {number: itemNumber(i + 1, level)}));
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
    this.dom.className = checked === null ? '' : checked ? 'todo done' : 'todo';
    this.box.hidden = checked === null;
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

// A code block, with a Copy button that shows while the mouse is over it.
// The button sits over the block by a grid, not by positioning: in a
// positioned box WebKit puts what Korean input composes on a line of its own.
export class CodeBlockView {
  constructor(node, view, getPos, onCopy, onRun) {
    this.node = node;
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
    this.copy = inertButton('code-copy', () => {
      onCopy(this.node.textContent);
      this.copy.classList.add('done');
      this.copy.replaceChildren(strokeIcon('check', 15));
      clearTimeout(this.timer);
      this.timer = setTimeout(() => {
        this.copy.classList.remove('done');
        this.copy.replaceChildren(strokeIcon('copy', 15));
      }, 1200);
    });
    this.copy.append(strokeIcon('copy', 15));
    this.copy.title = 'Copy';
    this.copy.setAttribute('aria-label', 'Copy');
    // Run, on a block of shell commands: the line or lines selected in it,
    // else all of it, in a terminal (run.py).
    // A check for a moment says it ran: without a terminal nothing else
    // shows that it did.
    this.run = inertButton('code-run', () => {
      onRun(commandsToRun(view.state, getPos()), this.node.attrs.terminal);
      this.run.classList.add('done');
      this.run.replaceChildren(strokeIcon('check', 15));
      clearTimeout(this.runTimer);
      this.runTimer = setTimeout(() => {
        this.run.classList.remove('done');
        this.run.replaceChildren(strokeIcon('run', 15));
      }, 1200);
    });
    this.run.append(strokeIcon('run', 15));
    this.run.setAttribute('aria-label', 'Run');
    this.dom.append(pre, this.run, this.copy);
    this.render();
  }
  render() {
    this.run.hidden = !isShell(this.node);
    this.run.title = this.node.attrs.terminal ? 'Run in a terminal' : 'Run without a terminal';
  }
  update(node) {
    if (node.type !== this.node.type) return false;
    this.node = node;
    this.render();
    return true;
  }
  // The buttons change by themselves; anything else taken from the block,
  // as its text was, is read again.
  ignoreMutation(mutation) {
    if (mutation.target === this.dom && mutation.type === 'childList') return false;
    return !this.contentDOM.contains(mutation.target);
  }
  stopEvent(event) { return this.copy.contains(event.target) || this.run.contains(event.target); }
  destroy() { clearTimeout(this.timer); clearTimeout(this.runTimer); }
}
