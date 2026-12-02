// Code blocks run without a terminal: which block each run is of, as the
// block moves with edits, and its state, as the app tells it (run.py Runs):
// running, stopping, unresponsive, or done. Each block's runs reach its
// view as a decoration, so its Run button shows Stop while one goes on.
//
// The page decides how long a run's output is kept: while a block holds the
// run. A run the page lets go of, its block deleted, moved, or run again,
// is told to the app (onGone), which deletes its output once it is done.
// A block deleted while its run goes on keeps the run aside until it is
// done, and Ctrl+Z bringing the block back brings the run back: undo puts
// back the very node deleted, which a paste never does. A run done is let
// go of at once, its output with it, unless the same step puts its block
// back, as a drag moving it does.
import {Plugin, PluginKey} from 'prosemirror-state';
import {Decoration, DecorationSet} from 'prosemirror-view';
import {commandsToRun} from './commands.js';

const key = new PluginKey('runs');
// Ids no page loaded before has given: a page loaded again, after its web
// process stopped, starts counting again, and its runs must not be taken
// for those of the page before, which the app still holds.
const page = Math.random().toString(36).slice(2, 10);
let next = 0;

// Where the block at pos is after tr, or null when it is gone: deleted,
// replaced, made other than a code block, or moved, which is a delete and
// an insert. Its start and its content's start must stay together, and
// that content not be deleted across: mapped alone, the start of a block
// deleted lands on the block after it, which took its runs.
function follow(tr, pos) {
  const start = tr.mapping.mapResult(pos, 1);
  const inside = tr.mapping.mapResult(pos + 1, -1);
  if (inside.deletedAcross || start.pos !== inside.pos - 1) return null;
  const node = tr.doc.nodeAt(start.pos);
  return node && node.type.name === 'code_block' ? start.pos : null;
}

// The runs set aside whose block tr puts back, at its place, and the
// others.
function putBack(tr, aside) {
  if (!aside.length) return [[], aside];
  const back = [];
  let left = aside;
  tr.doc.descendants((node, pos) => {
    if (!left.length) return false;
    if (node.type.name !== 'code_block') return true;
    back.push(...left.filter(r => r.node === node).map(({node: _n, ...r}) => ({...r, pos})));
    left = left.filter(r => r.node !== node);
    return false;
  });
  return [back, left];
}

export function runsPlugin(onGone) {
  return new Plugin({
    key,
    state: {
      init: () => ({runs: [], aside: []}),
      apply(tr, {runs, aside}) {
        let out = runs;
        if (tr.docChanged) {
          // A block gone takes its runs out of the page; the app still
          // lists those going on in the tray, to follow or stop.
          const gone = [];
          out = [];
          for (const r of runs) {
            const pos = follow(tr, r.pos);
            if (pos === null) gone.push({...r, node: tr.before.nodeAt(r.pos)});
            else out.push({...r, pos});
          }
          const [back, left] = putBack(tr, [...aside, ...gone]);
          out = [...out, ...back];
          aside = left.filter(isActive);
        }
        const meta = tr.getMeta(key);
        if (meta && meta.add) out = [...out, meta.add];
        // Run in a terminal: the block's runs done, and what they showed,
        // go; those still going, once they are done.
        if (meta && meta.clear !== undefined) {
          out = out.filter(r => r.pos !== meta.clear || isActive(r))
            .map(r => (r.pos === meta.clear ? {...r, superseded: true} : r));
        }
        if (meta && meta.state) {
          const {id, state, failed} = meta.state;
          out = out.map(r => (r.id === id ? {...r, state, failed} : r));
          aside = aside.map(r => (r.id === id ? {...r, state, failed} : r)).filter(isActive);
        }
        // Of the runs done, a block keeps its last, whose output it shows.
        out = out.filter((r, i) => r.state !== 'done'
          || (!r.superseded && !out.slice(i + 1).some(o => o.pos === r.pos)));
        return {runs: out, aside};
      },
    },
    view: () => ({
      update(view, prev) {
        const held = state => {
          const {runs, aside} = key.getState(state);
          return [...runs, ...aside];
        };
        const now = new Set(held(view.state).map(r => r.id));
        const gone = held(prev).filter(r => !now.has(r.id)).map(r => r.id);
        if (gone.length) onGone(gone);
      },
    }),
    props: {
      decorations(state) {
        const byPos = new Map();
        for (const r of key.getState(state).runs) byPos.set(r.pos, [...(byPos.get(r.pos) || []), r]);
        const decos = [];
        for (const [pos, runs] of byPos) {
          const node = state.doc.nodeAt(pos);
          decos.push(Decoration.node(pos, pos + node.nodeSize, {}, {runs}));
        }
        return decos.length ? DecorationSet.create(state.doc, decos) : null;
      },
    },
  });
}

// The runs of the block at pos, the last last.
export function runsAt(state, pos) {
  return key.getState(state).runs.filter(r => r.pos === pos);
}

export const isActive = r => r.state !== 'done';

// What a block's runs show: stop when one is running, wait while asked to
// end, force when one did not end, else nothing.
export function stopState(runs) {
  const active = runs.filter(isActive);
  if (!active.length) return null;
  if (active.some(r => r.state === 'unresponsive')) return 'force';
  if (active.some(r => r.state === 'running')) return 'stop';
  return 'wait';
}

// Run the block at pos: in a terminal, or without one, as a run the page
// follows.
export function runBlock(view, post, pos) {
  const node = view.state.doc.nodeAt(pos);
  const commands = commandsToRun(view.state, pos);
  if (node.attrs.terminal) {
    view.dispatch(view.state.tr.setMeta(key, {clear: pos}));
    post({type: 'run', commands, terminal: true});
    return;
  }
  const id = `run-${page}-${++next}`;
  post({type: 'run', commands, terminal: false, run: id});
  view.dispatch(view.state.tr.setMeta(key, {add: {id, pos, state: 'running'}}));
}

// Stop the block's runs: ask them to end, or, those that did not, end them.
export function stopBlock(view, post, pos) {
  const runs = runsAt(view.state, pos).filter(isActive);
  if (runs.length) post({type: 'run-stop', runs: runs.map(r => r.id)});
}

export function showOutput(view, post, pos) {
  const runs = runsAt(view.state, pos);
  if (runs.length) post({type: 'run-output', run: runs[runs.length - 1].id});
}

// failed: the status a run done ended with in an error, else null.
export function setRunState(view, id, state, failed = null) {
  view.dispatch(view.state.tr.setMeta(key, {state: {id, state, failed}}));
}

// The status the block's last run ended with in an error, once it is done
// and none runs, else null.
export function failedStatus(runs) {
  const last = runs[runs.length - 1];
  return !stopState(runs) && last && last.state === 'done' && last.failed != null ? last.failed : null;
}
