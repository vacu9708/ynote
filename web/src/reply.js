// The reply box: below the text while an agent waits for the user's reply
// (`ynote wait`, ynote/agent.py). What the user writes in it, Enter sends,
// with what they selected in the text before, lit while they write, and the
// note as it was and is, for the app to tell what they changed in it. A
// choice the agent offered is a button that sends at once, with what is
// written. All of it goes with the reply: nothing of it stays in the note.
// The box takes no focus as it shows, so keys typed in another window stay
// there.
import {el, strokeIcon} from './icons.js';
import {pointRange, quoteRange, setQuote} from './point.js';

export function setupReply(editor, post) {
  const scrollBox = document.getElementById('scroll');
  const ask = el('div', {class: 'reply-ask', hidden: true});
  const quoteText = el('span', {class: 'reply-quote-text'});
  const dropQuote = el('button', {class: 'bar-btn reply-drop', 'aria-label': 'Leave the selection out', tabindex: '-1'},
    strokeIcon('cross', 13));
  const quote = el('div', {class: 'reply-quote', hidden: true}, quoteText, dropQuote);
  const input = el('textarea', {class: 'reply-input', rows: '1', spellcheck: 'false', 'aria-label': 'Reply',
    placeholder: 'Reply, then Enter'});
  const send = el('button', {class: 'bar-btn reply-send', 'aria-label': 'Send (Enter)', tabindex: '-1'},
    strokeIcon('send', 16));
  const choices = el('div', {class: 'reply-choices', hidden: true});
  const bar = el('div', {class: 'reply-bar', hidden: true}, ask, choices, quote, el('div', {class: 'reply-box'}, input, send));
  scrollBox.after(bar);

  let waiting = null;       // the request's id
  let before = null;        // the note as it was when the wait began
  let dropped = null;       // the selection the user left out, not taken again
  let sendOnCompositionEnd = false;

  // The text keeps what the user was reading as the box takes room from it,
  // as it comes up, as what is written makes it taller, or as the note is
  // made lower: at its end, it stays at its end, and what an agent pointed
  // at stays in view, as the box would hide them.
  const atEnd = () => scrollBox.scrollTop + scrollBox.clientHeight >= scrollBox.scrollHeight - 2;
  let pinned = false;
  scrollBox.addEventListener('scroll', () => { pinned = atEnd(); });
  function keepInView() {
    if (bar.hidden) return;
    if (pinned) {
      scrollBox.scrollTop = scrollBox.scrollHeight;
      return;
    }
    const point = pointRange(editor.view.state);
    if (!point) return;
    const node = editor.view.domAtPos(point.to).node;
    const target = node.nodeType === 1 ? node : node.parentElement;
    if (target) target.scrollIntoView({block: 'nearest'});
  }
  new ResizeObserver(keepInView).observe(scrollBox);

  // As tall as what is written, up to a third of the note, then it scrolls.
  function fit() {
    input.style.height = 'auto';
    const most = Math.max(22, Math.floor(window.innerHeight / 3));
    input.style.height = Math.min(input.scrollHeight, most) + 'px';
    input.style.overflowY = input.scrollHeight > most ? 'auto' : 'hidden';
  }
  window.addEventListener('resize', () => { if (!bar.hidden) fit(); });

  function showQuote() {
    const range = quoteRange(editor.view.state);
    quote.hidden = !range;
    if (range) {
      // An image has no text: it is told by the name it had.
      const text = editor.view.state.doc.textBetween(range.from, range.to, ' ',
        node => (node.type.name === 'image' ? `[image ${node.attrs.name}]` : ' ')).replace(/\s+/g, ' ').trim();
      quoteText.textContent = `“${text}”`;
      quote.title = text;
    }
  }

  function end() {
    waiting = null;
    before = null;
    dropped = null;
    sendOnCompositionEnd = false;
    bar.hidden = true;
    choices.replaceChildren();
    choices.hidden = true;
    if (quoteRange(editor.view.state)) setQuote(editor.view, null);
    quote.hidden = true;
  }

  // What is selected is what the reply is about, unless the user left it
  // out: lit and shown above the box, taken when they come to it, or press
  // a choice without coming to the box.
  function takeSelection() {
    const {from, to, empty} = editor.view.state.selection;
    if (empty || (dropped && dropped.from === from && dropped.to === to)) return;
    setQuote(editor.view, {from, to});
  }

  function sendReply(choice = null) {
    if (waiting === null) return;
    if (!quoteRange(editor.view.state)) takeSelection();
    const {state} = editor.view;
    const range = quoteRange(state);
    post({type: 'agent-reply', id: waiting, text: input.value.replace(/\s+$/, ''), choice,
      quote: range ? {content: state.doc.slice(range.from, range.to).content.toJSON() || []} : null,
      before: before.toJSON(), after: state.doc.toJSON()});
    const writing = document.activeElement === input;
    input.value = '';
    end();
    fit();
    if (writing) editor.view.focus();
  }

  input.addEventListener('focus', () => {
    if (waiting === null) return;
    takeSelection();
    showQuote();
  });
  input.addEventListener('input', fit);
  input.addEventListener('keydown', event => {
    // The note's own keys, as Ctrl+N or F2, are not for the box.
    event.stopPropagation();
    if (event.key === 'Enter' && !event.shiftKey && !event.ctrlKey && !event.altKey) {
      // Enter that ends a syllable being composed, as of Korean, sends once
      // it is written.
      if (event.isComposing || event.keyCode === 229) { sendOnCompositionEnd = true; return; }
      event.preventDefault();
      sendReply();
    } else if (event.key === 'Escape') {
      event.preventDefault();
      editor.view.focus();
    }
  });
  input.addEventListener('compositionend', () => {
    if (!sendOnCompositionEnd) return;
    sendOnCompositionEnd = false;
    setTimeout(sendReply, 0);
  });
  // A paste is plain text: what a note copied goes in without its Markdown
  // (web_note_window.py sends it).
  input.addEventListener('paste', event => {
    event.preventDefault();
    post({type: 'reply-paste'});
  });
  for (const button of [send, dropQuote]) button.addEventListener('mousedown', event => event.preventDefault());
  send.addEventListener('click', sendReply);
  dropQuote.addEventListener('click', () => {
    const range = quoteRange(editor.view.state);
    if (range) dropped = range;
    setQuote(editor.view, null);
    showQuote();
  });

  return {
    wait(id, question, offered = []) {
      waiting = id;
      before = editor.view.state.doc;
      dropped = null;
      ask.textContent = question || '';
      ask.title = question || '';
      ask.hidden = !question;
      choices.replaceChildren(...offered.map(word => {
        const button = el('button', {class: 'reply-choice', title: word, tabindex: '-1'}, word);
        button.addEventListener('mousedown', event => event.preventDefault());
        button.addEventListener('click', () => sendReply(word));
        return button;
      }));
      choices.hidden = !offered.length;
      pinned = atEnd();
      showQuote();
      bar.hidden = false;
      fit();
      keepInView();
    },
    end,
    paste(text) {
      if (bar.hidden) return;
      input.focus();
      if (!document.execCommand('insertText', false, text)) {
        input.setRangeText(text, input.selectionStart, input.selectionEnd, 'end');
        fit();
      }
    },
    // An edit of the agent's, made while it waits, is not the user's: the
    // note as it is after it is what the user's changes are told from.
    byAgent(make) {
      make();
      if (waiting !== null) before = editor.view.state.doc;
    },
  };
}
