// The kinds of content a note holds. A note is saved as this schema's JSON
// (ynote/convert.py turns a note of the old format into it), so a node or an
// attribute is only ever added, never renamed.
import {Schema} from 'prosemirror-model';
import {tableNodes} from 'prosemirror-tables';

// Where the note's image files are, as a file:// URL ending in a slash. The
// app sets it before the note's content is loaded.
let imagesUrl = '';
export function setImagesUrl(url) { imagesUrl = url; }
export const imageSrc = file => imagesUrl + encodeURIComponent(file);

const nodes = {
  // attrs.links: the note's addresses are links (convert.linkify()), as
  // every note saved since; one saved before has them made links once.
  doc: {content: 'block+', attrs: {links: {default: 1}}},

  paragraph: {
    content: 'inline*', group: 'block cellblock',
    parseDOM: [{tag: 'p'}],
    toDOM: () => ['p', 0],
  },

  // One level, as Ynote has one heading. A pasted h2 or h3 becomes one too.
  heading: {
    content: 'inline*', group: 'block cellblock', defining: true,
    parseDOM: ['h1', 'h2', 'h3', 'h4', 'h5', 'h6'].map(tag => ({tag})),
    toDOM: () => ['h1', 0],
  },

  // language is what a Markdown fence names, as ```bash; a block of a
  // shell's language has a Run button (isShell()).
  code_block: {
    content: 'text*', marks: '', group: 'block cellblock', code: true, defining: true,
    // terminal: whether Run runs it in a terminal; off for commands that
    // start an app and leave it. title and collapsed: a block collapsed
    // shows its title alone, with Run and Copy (codefold.js); Markdown
    // knows neither, so a copy or an export is the code alone.
    attrs: {language: {default: null}, terminal: {default: true}, title: {default: ''}, collapsed: {default: false}},
    parseDOM: [{tag: 'pre', preserveWhitespace: 'full', getAttrs: dom => ({
      language: dom.getAttribute('data-language') || null,
      terminal: !dom.hasAttribute('data-no-terminal'),
      title: dom.getAttribute('data-title') || '',
      collapsed: !!dom.getAttribute('data-title') && dom.hasAttribute('data-collapsed')})}],
    toDOM: node => ['pre', {
      ...(node.attrs.language ? {'data-language': node.attrs.language} : {}),
      ...(node.attrs.terminal ? {} : {'data-no-terminal': ''}),
      ...(node.attrs.title ? {'data-title': node.attrs.title} : {}),
      ...(node.attrs.collapsed ? {'data-collapsed': ''} : {})}, ['code', 0]],
  },

  blockquote: {
    content: 'block+', group: 'block cellblock', defining: true,
    parseDOM: [{tag: 'blockquote'}],
    toDOM: () => ['blockquote', 0],
  },

  horizontal_rule: {
    group: 'block cellblock',
    parseDOM: [{tag: 'hr'}],
    toDOM: () => ['hr'],
  },

  // A bullet and a to-do are items of the same list, where
  // each line had its own marker: checked is null for a bullet.
  bullet_list: {
    content: 'list_item+', group: 'block cellblock',
    parseDOM: [{tag: 'ul'}],
    toDOM: () => ['ul', 0],
  },
  // A numbered list, as in Confluence: 1. 2. 3., a nested one a. b. c.,
  // then i. ii. iii. Its items are bullets' (to-dos only in a bullet list).
  ordered_list: {
    content: 'list_item+', group: 'block cellblock',
    parseDOM: [{tag: 'ol'}],
    toDOM: () => ['ol', 0],
  },
  // An item may start with a list, with no line of its own, and shows no
  // bullet: a list's first item indented goes in one (commands.indentItem()).
  // Notes holding one are saved as format 2 (ynote/config.py).
  list_item: {
    content: '(paragraph | bullet_list | ordered_list) block*', defining: true,
    attrs: {checked: {default: null}},
    parseDOM: [{
      tag: 'li',
      getAttrs(dom) {
        const box = dom.getAttribute('data-checked')
          ?? (dom.querySelector(':scope > input[type=checkbox]') ? String(dom.querySelector(':scope > input').checked) : null);
        return {checked: box === null ? null : box === 'true'};
      },
    }],
    toDOM: node => node.attrs.checked === null
      ? ['li', 0]
      : ['li', {class: 'todo', 'data-checked': String(node.attrs.checked)}, 0],
  },

  // A section that folds away, with a title, as in Confluence. The node view
  // in editor.js draws its button and hides what it holds when folded.
  expand: {
    content: 'expand_title block+', group: 'block cellblock', defining: true,
    attrs: {open: {default: true}},
    parseDOM: [{tag: 'details', getAttrs: dom => ({open: dom.hasAttribute('open')})}],
    toDOM: node => ['details', node.attrs.open ? {open: ''} : {}, 0],
  },
  expand_title: {
    content: 'inline*', defining: true,
    parseDOM: [{tag: 'summary'}],
    toDOM: () => ['summary', 0],
  },

  // An image is a file in the images folder, named by a UUID; name is the
  // name the file had when it was inserted.
  image: {
    inline: true, group: 'inline', draggable: true,
    attrs: {file: {}, name: {default: ''}},
    parseDOM: [{
      tag: 'img[data-file]',
      getAttrs: dom => ({file: dom.getAttribute('data-file'), name: dom.getAttribute('alt') || ''}),
    }],
    toDOM: node => ['img', {src: imageSrc(node.attrs.file), 'data-file': node.attrs.file, alt: node.attrs.name}],
  },

  // A line break inside a line, made with Shift+Enter: in a list item it
  // keeps what follows in the item, with no bullet or number of its own.
  hard_break: {
    inline: true, group: 'inline', selectable: false,
    parseDOM: [{tag: 'br'}],
    toDOM: () => ['br'],
    leafText: () => '\n',
  },

  text: {group: 'inline'},

  // Cells hold anything a note does but a table: every block but a table is
  // also a cellblock.
  ...tableNodes({tableGroup: 'block', cellContent: 'cellblock+', cellAttributes: {}}),
};

const marks = {
  strong: {
    parseDOM: [
      {tag: 'strong'},
      {tag: 'b', getAttrs: dom => dom.style.fontWeight !== 'normal' && null},
      {style: 'font-weight', getAttrs: value => /^(bold(er)?|[6-9]\d\d)$/.test(value) && null},
    ],
    toDOM: () => ['strong', 0],
  },
  code: {
    // Inclusive: what is typed at its end is code unless marks without it
    // are stored, as they are while the caret is out of it (codeedges.js).
    inclusive: true,
    parseDOM: [{tag: 'code'}],
    toDOM: () => ['code', 0],
  },
  // A link: an address typed or pasted (links.js), or text of its own
  // with Link… or [text](address). A click opens it. A file's or a folder's,
  // file:// (ynote/files.py), shows which before it and its path on hover; a
  // note's, [[Note Name]], shows a note's icon.
  link: {
    attrs: {href: {}},
    inclusive: false,
    parseDOM: [{tag: 'a[href]', getAttrs: dom => ({href: dom.getAttribute('href')})}],
    toDOM: mark => {
      const href = mark.attrs.href;
      const kind = linkKind(href);
      return ['a', {href, class: kind ? `link ${kind}` : 'link', 'data-url': href,
        title: kind === 'note' ? null : kind ? filePath(href) : href}, 0];
    },
  },
};

export const schema = new Schema({nodes, marks});

// A link to another note, typed [[Note Name]], has an address made of the
// note's id (ynote/notelinks.py); its text is the note's title.
export const NOTE_PREFIX = 'ynote://note/';
export const noteHref = id => NOTE_PREFIX + encodeURIComponent(id);
export function noteId(href) {
  if (!href || !href.startsWith(NOTE_PREFIX) || href.length === NOTE_PREFIX.length) return null;
  try { return decodeURIComponent(href.slice(NOTE_PREFIX.length)); } catch (_e) { return href.slice(NOTE_PREFIX.length); }
}

// What a link's address is: 'note', or 'file' or 'folder' on this computer,
// else null.
export function linkKind(href) {
  if (noteId(href) !== null) return 'note';
  if (!href || !href.startsWith('file://')) return null;
  return href.endsWith('/') ? 'folder' : 'file';
}

// A file:// address's path, as a person reads it.
export function filePath(href) {
  let path = href.replace(/^file:\/\/(localhost)?/, '');
  try { path = decodeURIComponent(path); } catch (_e) { /* left escaped */ }
  return path.length > 1 ? path.replace(/\/$/, '') : path;
}

// The languages of shell commands, as Markdown fences name them; not
// console, which is a session: prompts and what the commands printed.
export const SHELLS = ['sh', 'bash', 'shell', 'zsh'];
export function isShell(node) {
  return node.type.name === 'code_block' && SHELLS.includes(node.attrs.language);
}
