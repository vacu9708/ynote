// Shell commands drawn in colors, in code blocks of a shell's language
// (schema.isShell()), as Ubuntu's text editor draws them. The text is not changed: the colors are
// decorations. Only the blocks a change touches are read again, so a long
// block stays fast to type in.
import {Plugin, PluginKey} from 'prosemirror-state';
import {Decoration, DecorationSet} from 'prosemirror-view';
import {isShell} from './schema.js';

// As Ubuntu's text editor colors shell (GtkSourceView 5's sh.lang, in the
// Yaru scheme): reserved words, the shell's own and common commands,
// operators, redirections, and the / of paths as keywords; variables,
// strings, comments, and $( ) and ( ) subshells, in which commands are not
// colored. Other commands and their options are left as they are.
const RESERVED = {
  '!': true, '{': true, '}': false, ':': false, if: true, then: true, else: true, elif: true, fi: false,
  while: true, until: true, do: true, done: false, case: false, esac: false, for: false, in: false,
  select: false, function: false, time: true,
};
const BUILTINS = new Set(('. alias bg bind break builtin caller cd command compgen complete compopt continue dirs '
  + 'disown echo enable eval exec exit false fc fg getopts hash help history jobs kill logout mapfile popd printf '
  + 'pushd pwd readarray read return set shift shopt source suspend times trap true type ulimit umask unalias '
  + 'unset wait export declare local readonly typeset let test [ [[').split(' '));
// Commands it colors as the shell's own, where a command is: its common
// commands (sh.lang's common-command, in gtksourceview 5).
const COMMON = new Set((
  'ar awk basename bash beep bunzip2 bzcat bzcmp bzdiff bzegrep bzfgrep bzgrep bzip2recover bzip2 '
  + 'bzless bzmore cc cat chattr chgrp chmod chown chroot clear cmp cpp cp cut date dd df dialog '
  + 'diff3 diff dirname dir du egrep eject env expr fgrep file find fmt free ftp funzip fuser gawk '
  + 'gcc getent getopt grep groups gunzip gzip head hostname id ifconfig info insmod install join '
  + 'killall lastb last ld less ln locate lockfile login logname lp lpr lsattr ls lsmod make man '
  + 'mkdir mkfifo mknod mktemp modprobe more mount mv namei nawk nice nl passwd patch perl pgawk '
  + 'pidof ping pkg-config pr ps readlink renice rmdir rm scp sed seq sh sleep sort split ssh-add '
  + 'ssh-agent ssh-keygen ssh-keyscan ssh stat sudo sum su sync tac tail tar tee tempfile touch tr '
  + 'umount uname uniq unlink unzip uptime wall wc wget whereis which whoami who write w xargs '
  + 'xdialog zcat zcmp zdiff zegrep zenity zfgrep zforce zgrep zip zless zmore znew '
).trim().split(' '));
// The commands whose words are names they define, as export CC=gcc.
const DEFINING = new Set(['export', 'declare', 'local', 'readonly', 'typeset']);
// Operators and redirections; ( and ) are subshells.
const OPERATOR = /^(?:\|\||&&|;;|\|&|[0-9]*>>?&?[0-9-]?|&>>?|[0-9]*<<<|[0-9]*<<-?|[0-9]*<&?[0-9-]?|[|;&()])/;
const STARTS_COMMAND = /^(?:\|\||&&|;;|\|&|[|;&(])$/;
// Matched where they stand (sticky), never on a copy of the text after
// them: a long block would be copied over and over.
const VARIABLE = /\$(?:\{[^}\n]*\}|[A-Za-z_][A-Za-z0-9_]*|[0-9@*#?$!-])/y;

function variableAt(text, i, end = text.length) {
  VARIABLE.lastIndex = i;
  const m = VARIABLE.exec(text);
  return m && i + m[0].length <= end ? m[0].length : 0;
}

// The colored spans of text, as [from, to, kind], from its start.
export function shellTokens(text) {
  const out = [];
  const n = text.length;
  const push = (from, to, kind) => { if (to > from) out.push([from, to, kind]); };
  // A double-quoted string, from to to: its variables, and its $( ), to the
  // ) that closes it, which is not string.
  const quoted = (from, to) => {
    let piece = from;
    for (let j = from + 1; j < to; j++) {
      if (text[j] === '\\') { j++; continue; }
      if (text[j] === '$' && text[j + 1] === '(') {
        let depth = 0, k = j + 1;
        for (; k < to; k++) {
          if (text[k] === '(') depth++;
          else if (text[k] === ')' && --depth === 0) break;
        }
        push(piece, j, 'string');
        push(j, Math.min(k + 1, to), 'subshell');
        piece = Math.min(k + 1, to);
        j = k;
        continue;
      }
      const len = text[j] === '$' ? variableAt(text, j, to) : 0;
      if (len) { push(j, j + len, 'variable'); j += len - 1; }
    }
    push(piece, to, 'string');
  };
  const subshells = [];   // where each ( or $( open is, to its )
  let command = true;     // the next word is a command
  let defining = false;   // after export, local, and the like: names defined
  let i = 0;
  while (i < n) {
    const c = text[i];
    if (c === '\n') { command = true; defining = false; i++; continue; }
    if (c === ' ' || c === '\t') { i++; continue; }
    if (c === '\\' && text[i + 1] === '\n') { i += 2; continue; }
    if (c === '#') {
      const end = text.indexOf('\n', i);
      push(i, end < 0 ? n : end, 'comment');
      i = end < 0 ? n : end;
      continue;
    }
    if (c === '$' && text[i + 1] === '(') {
      subshells.push(i);
      i += 2; command = true;
      continue;
    }
    const op = text.slice(i, i + 4).match(OPERATOR);
    if (op) {
      if (op[0] === '(') subshells.push(i);
      else if (op[0] === ')') { if (subshells.length) push(subshells.pop(), i + 1, 'subshell'); }
      else push(i, i + op[0].length, 'keyword');
      if (STARTS_COMMAND.test(op[0])) { command = true; defining = false; }
      i += op[0].length;
      continue;
    }
    // A word, to unquoted space or an operator; its strings and variables
    // are colored as they are found.
    const start = i;
    let plain = true;
    while (i < n && !/[\s|;&<>()]/.test(text[i])) {
      const ch = text[i];
      if (ch === "'") {
        const e = text.indexOf("'", i + 1);
        const end = e < 0 ? n : e + 1;
        push(i, end, 'string');
        i = end; plain = false;
      } else if (ch === '"') {
        let j = i + 1;
        while (j < n && text[j] !== '"') j += text[j] === '\\' ? 2 : 1;
        const end = Math.min(n, j + 1);
        quoted(i, end);
        i = end; plain = false;
      } else if (ch === '$' && text[i + 1] === '(') {
        break;          // a $( starts in the word: read next as its own
      } else if (ch === '$' && variableAt(text, i)) {
        const len = variableAt(text, i);
        push(i, i + len, 'variable');
        i += len; plain = false;
      } else if (ch === '\\') {
        i += 2;
      } else {
        if (ch === '/') push(i, i + 1, 'keyword');
        i++;
      }
    }
    if (i === start) { i++; continue; }
    const word = text.slice(start, i);
    if (!command && defining) {
      const name = text.slice(start).match(/^[A-Za-z_][A-Za-z0-9_]*(?=\+?=|[\s;|&]|$)/);
      if (name) push(start, start + name[0].length, 'variable');
      continue;
    }
    if (command && plain) {
      const assignment = word.match(/^[A-Za-z_][A-Za-z0-9_]*(?=\+?=)/);
      if (assignment) { push(start, start + assignment[0].length, 'variable'); continue; }
      if (word in RESERVED) { push(start, i, 'keyword'); command = RESERVED[word]; continue; }
      const substituted = subshells.some(at => text[at] === '$');
      if (!substituted && (BUILTINS.has(word) || COMMON.has(word))) push(start, i, 'keyword');
      defining = DEFINING.has(word);
      // A function's name and its (), as it is defined.
      const parens = /^[A-Za-z_][\w-]*$/.test(word) && text.slice(i, i + 8).match(/^\s*\(\s*\)/);
      if (parens) { push(start, i + parens[0].length, 'function'); i += parens[0].length; command = true; continue; }
    } else if (plain && (word === 'in' || word === 'do' || word === 'then')) {
      push(start, i, 'keyword');
      command = RESERVED[word];
      continue;
    }
    command = false;
  }
  return out.sort((a, b) => a[0] - b[0] || a[1] - b[1]);
}

// A block of more colored spans is left in one color: a block is one run of
// text, which the page draws again whole as it is typed in, every span; a
// few hundred lines of commands would make typing lag.
const MAX_SPANS = 2000;

function blockDecorations(node, pos) {
  const tokens = shellTokens(node.textContent);
  if (tokens.length > MAX_SPANS) return [];
  return tokens.map(([from, to, kind]) =>
    Decoration.inline(pos + 1 + from, pos + 1 + to, {class: `sh-${kind}`}));
}

// The block's colors made again, changing only those that differ, from the
// first to the last: typing changes a few, of thousands in a long block.
function recolor(set, doc, node, pos) {
  const old = set.find(pos, pos + node.nodeSize).sort((a, b) => a.from - b.from || a.to - b.to);
  const fresh = isShell(node) ? blockDecorations(node, pos) : [];
  const same = (a, b) => a.from === b.from && a.to === b.to && a.type.attrs.class === b.type.attrs.class;
  let s = 0;
  while (s < old.length && s < fresh.length && same(old[s], fresh[s])) s++;
  let e1 = old.length, e2 = fresh.length;
  while (e1 > s && e2 > s && same(old[e1 - 1], fresh[e2 - 1])) { e1--; e2--; }
  if (e1 > s) set = set.remove(old.slice(s, e1));
  if (e2 > s) set = set.add(doc, fresh.slice(s, e2));
  return set;
}

function allDecorations(doc) {
  const decos = [];
  doc.descendants((node, pos) => {
    if (node.type.name === 'code_block') {
      if (isShell(node)) decos.push(...blockDecorations(node, pos));
      return false;
    }
    return true;
  });
  return DecorationSet.create(doc, decos);
}

const key = new PluginKey('shell');

export const shellPlugin = new Plugin({
  key,
  state: {
    init: (_config, state) => allDecorations(state.doc),
    apply(tr, set) {
      if (!tr.docChanged) return set;
      set = set.map(tr.mapping, tr.doc);
      // The code blocks the change touched, where they are now.
      const ranges = [];
      tr.mapping.maps.forEach((map, k) => {
        const rest = tr.mapping.slice(k + 1);
        map.forEach((_a, _b, from, to) => ranges.push([rest.map(from, -1), rest.map(to, 1)]));
      });
      const seen = new Set();
      for (const [from, to] of ranges) {
        const a = Math.max(0, from - 1), b = Math.min(tr.doc.content.size, to + 1);
        tr.doc.nodesBetween(a, b, (node, pos) => {
          if (node.type.name !== 'code_block') return true;
          if (seen.has(pos)) return false;
          seen.add(pos);
          set = recolor(set, tr.doc, node, pos);
          return false;
        });
      }
      return set;
    },
  },
  props: {decorations: state => key.getState(state)},
});
