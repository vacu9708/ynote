// Code blocks run without a terminal: which block each run is of, as the
// block moves with edits, and its state, as the app tells it (run.py Runs):
// running, stopping, unresponsive, or done. Each block's runs reach its
// view as a decoration, so its Run button shows Stop while one goes on.
import {Plugin, PluginKey} from 'prosemirror-state';
import {Decoration, DecorationSet} from 'prosemirror-view';
import {commandsToRun} from './commands.js';

const key = new PluginKey('runs');
let next = 0;

export const runsPlugin = new Plugin({
  key,
  state: {
    init: () => [],
    apply(tr, runs) {
      let out = runs;
      if (tr.docChanged) {
        // A block deleted takes its runs out of the page; the app still
        // lists them in the tray, to follow or stop.
        out = out.map(r => ({...r, pos: tr.mapping.map(r.pos, 1)}))
          .filter(r => tr.doc.nodeAt(r.pos) && tr.doc.nodeAt(r.pos).type.name === 'code_block');
      }
      const meta = tr.getMeta(key);
      if (meta && meta.add) out = [...out, meta.add];
      // Run in a terminal: the block's runs done, and what they showed, go.
      if (meta && meta.clear !== undefined) out = out.filter(r => r.pos !== meta.clear || isActive(r));
      if (meta && meta.state) {
        const {id, state, failed} = meta.state;
        out = out.map(r => (r.id === id ? {...r, state, failed} : r));
      }
      // Of the runs done, a block keeps its last, whose output it shows.
      return out.filter((r, i) => r.state !== 'done'
        || !out.slice(i + 1).some(o => o.pos === r.pos));
    },
  },
  props: {
    decorations(state) {
      const byPos = new Map();
      for (const r of key.getState(state)) byPos.set(r.pos, [...(byPos.get(r.pos) || []), r]);
      const decos = [];
      for (const [pos, runs] of byPos) {
        const node = state.doc.nodeAt(pos);
        decos.push(Decoration.node(pos, pos + node.nodeSize, {}, {runs}));
      }
      return decos.length ? DecorationSet.create(state.doc, decos) : null;
    },
  },
});

// The runs of the block at pos, the last last.
export function runsAt(state, pos) {
  return key.getState(state).filter(r => r.pos === pos);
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
  // The block's runs before, whose output goes once they are done.
  const replaces = runsAt(view.state, pos).map(r => r.id);
  if (node.attrs.terminal) {
    view.dispatch(view.state.tr.setMeta(key, {clear: pos}));
    post({type: 'run', commands, terminal: true, replaces});
    return;
  }
  const id = `run-${++next}`;
  view.dispatch(view.state.tr.setMeta(key, {add: {id, pos, state: 'running'}}));
  post({type: 'run', commands, terminal: false, run: id, replaces});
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
