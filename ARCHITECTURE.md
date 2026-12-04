# Ynote Architecture

Ynote is a single-process GTK 3 app written in Python with PyGObject. One
`Gtk.Application` (`PostItApp`) owns every note window. Each note is a
frameless GTK window holding a WebKit web view, and the whole note is the
web page: its title bar, bottom bar, find bar, and a ProseMirror editor, the
editor Confluence's is built on. The window does what only a window can.
Everything a user creates is saved under `~/.config/ynote/`.

## Modules

This diagram shows which part owns or uses which. The pure modules have no
GTK dependency, so they are unit-tested without a display.

```mermaid
%%{init: {'theme': 'base', 'themeVariables': {'primaryColor': '#FFFFFF', 'primaryTextColor': '#1A202C', 'primaryBorderColor': '#4A5568', 'lineColor': '#64748B', 'edgeLabelBackground': '#FFFFFF', 'titleColor': '#1A202C'}}}%%
flowchart LR
    Main["ynote.py, main.py<br/>entry point"]
    Cli["cli.py<br/>ynote commands"]

    subgraph GTK["GTK layer"]
        App["app.py<br/>PostItApp"]
        Window["web_note_window.py<br/>WebNoteWindow"]
        Popup["web_popup.py<br/>WebPopup, every menu"]
        Tray["tray.py<br/>tray indicator"]
        Agent["agent.py<br/>Agent, the commands' requests"]
    end

    subgraph Page["Web pages, web/src"]
        Note["note.js<br/>bars, find, editor"]
        Menu["menu.js<br/>menu page"]
    end

    subgraph Pure["Pure logic, unit-tested"]
        Storage["storage.py, models.py"]
        Convert["convert.py"]
        Markdown["markdown.py"]
        Search["search.py"]
        Other["images.py, snap.py, files.py,<br/>autostart.py, export.py"]
    end

    Main -->|starts| App
    Main -->|runs a command with| Cli
    Cli -->|request over D-Bus| Agent
    App -->|owns| Agent
    Agent -->|edits through| Window
    Agent -->|uses| Markdown
    App -->|owns one per note| Window
    App -->|uses| Tray
    App -->|uses| Storage
    Window -->|shows| Note
    Window -->|opens menus in| Popup
    Popup -->|shows| Menu
    Window -->|uses| Convert
    Window -->|uses| Markdown
    Window -->|uses| Search
    App -->|uses| Other

    classDef node fill:#FFFFFF,stroke:#4A5568,color:#1A202C
    class Main,Cli,App,Window,Popup,Tray,Agent,Note,Menu,Storage,Convert,Markdown,Search,Other node
    style GTK fill:#FFF4D6,stroke:#B7791F,color:#3D2C00
    style Page fill:#E6F0FF,stroke:#2B6CB0,color:#102A54
    style Pure fill:#E8F8EF,stroke:#2F855A,color:#143C2B
```

| Module | Responsibility |
| --- | --- |
| `ynote.py`, `ynote/main.py` | Entry point. Handles `--version` and the `ynote` commands (`cli.py`), selects GTK's X11 backend, then runs `PostItApp`. |
| `ynote/cli.py` | The `ynote` commands that read and change the notes of the running Ynote, for an AI agent such as Claude Code: each one request to `agent.py`. Also installs the skill, `ynote/skill/SKILL.md`, that teaches Claude Code the commands. |
| `ynote/agent.py` | `Agent`, the D-Bus object the commands call: a note as Markdown, and Markdown made into a note's content, which its page puts in; the note last in use with its selection (`current`); how a note looks, and where it is, which its window sets (`set`, `info`), and the monitors (`screens`, from `app.screens()`); a place pointed at (`select`); the user's reply in a note (`wait`); the archive. |
| `ynote/__init__.py` | Holds `__version__`, the only place the version is set. |
| `ynote/app.py` | Application lifecycle, the tray, the set of notes, the hidden notes' order, Alt+scroll, the clipboard Ynote keeps, and saving. |
| `ynote/web_note_window.py` | `WebNoteWindow`, one note's window: position, size, moving and resizing on the page's request, collapse, keep on top, hide, snapping, opacity, the clipboard, finding in every note, and saving. |
| `ynote/web_popup.py` | `WebPopup`, the one popup window that shows every note's menus, so a menu may reach past its note. |
| `ynote/web_view.py` | Makes the web views: one web process for all, a content manager each, nothing navigating away. |
| `ynote/web/` | The pages, `note.html` and `menu.html`, their CSS, and the bundles `note.js` and `menu.js` built from `web/src/`. |
| `web/src/` | The pages' code, bundled by `web/build.sh`: `actions.js` (every action once: name, icon, Markdown, keys), `schema.js` (what a note holds), `editor.js` (keys, typed Markdown), `commands.js` (editing), `structure.js` (rules the content keeps), `views.js` (expand, to-do, and code block buttons), `codefold.js` (a collapsed code block), `shell.js` (shell commands in colors), `runs.js` (runs without a terminal), `links.js`, `find.js`, `point.js` (a place lit for `ynote select` and a reply), `reply.js` (the reply box of `ynote wait`), `slash.js` (the / menu), `menus.js` (what each menu holds), `chrome.js` (the bars, the find bar, the menus' coming and going), `note.js` (`window.ynote`), `menu.js` (the menu page and the emoji picker), `emoji-data.js` (made by `make-emoji.mjs`). |
| `ynote/convert.py` | Turns a note of the old format, text with ranges, into a document; a document into plain text for search; and a document's blocks into a rich state, text with ranges, which the clipboard keeps. |
| `ynote/markdown.py` | A document's blocks to Markdown for the clipboard, Export, and the `ynote` commands, and Markdown back to blocks. |
| `ynote/search.py` | Finds a query in every note, for find's All notes. |
| `ynote/dialogs.py` | Dialogs over a note, kept on its monitor, and run without being modal. |
| `ynote/files.py` | Links to files and folders: their `file://` addresses, paths, and names, and what dropped or chosen files put in a note. |
| `ynote/export.py` | Writes every note as a Markdown file of its own, with its images, into a new folder. |
| `ynote/tray.py` | Loads the application indicator library and makes the tray indicator, which the desktop draws and positions. Also words the tray menu's labels. |
| `ynote/run.py` | Runs a code block of shell commands in the user's terminal and shell, or without a terminal. |
| `ynote/updates.py` | Whether a newer Ynote is out, what each newer release changed, and its package, downloaded and installed when asked, all when Help's Check for updates is clicked. |
| `ynote/focus.py` | Brings a window forward at the X server's time, which GNOME takes as the user's own request. |
| `ynote/wheel.py` | Where the X server has each mouse wheel, for the way a scroll went that GTK gives no amount. |
| `ynote/models.py` | Fills defaults into saved note data, so older files still load. |
| `ynote/storage.py` | Reads JSON files and writes them atomically. |
| `ynote/images.py` | Finding and deleting image files no note uses. |
| `ynote/snap.py` | Snapped and placed note rectangles from monitor work areas. |
| `ynote/autostart.py` | The per-user login autostart entry. |
| `ynote/config.py` | Paths and constants, among them the characters the old format kept in a note's text. |
| `ynote/styles.py` | The names of the note colors. |
| `ynote/fonts/` | The Black weight of Noto Serif and Noto Serif KR, for bold in a heading, which most systems lack, with their SIL Open Font License; and Ubuntu Sans Mono, of every weight, for code, which Ubuntu 22.04 lacks, with the Ubuntu Font Licence. The page loads them by `@font-face`. |

## Note data model

`notes.json` is a list with one object per note, in UTF-8 with text such as
Korean as it is (`storage.to_json()`):

```json
{
  "id": "0b6e…", "title": "tmux",
  "doc": {"type": "doc", "content": [
    {"type": "heading", "content": [{"type": "text", "text": "Sessions"}]},
    {"type": "code_block", "content": [{"type": "text", "text": "tmux new -s work"}]},
    {"type": "paragraph"}]},
  "x": 120, "y": 80, "w": 300, "h": 320,
  "on_top": false, "hidden": false, "archived": false, "sort_order": 0.0, "font_size": 14,
  "color": "yellow", "opacity": 1.0, "solid_in_use": true, "collapsed": false,
  "stack": 0
}
```

| Field | Meaning |
| --- | --- |
| `doc` | The note's ProseMirror document as JSON (`web/src/schema.js`). A bullet and a to-do are items of one list (`list_item.attrs.checked` is `null` for a bullet), an item may start with a list and no line of its own, as a list's first item indented goes in, shown with no bullet (format 2), a numbered list (`ordered_list`) holds the same items but no to-dos, an expand is a node holding a title and blocks, a table's first row holds header cells, and its cells hold any block but a table. A line break inside a line, made with Shift+Enter, is a `hard_break` (format 3), `config.LINE_BREAK` in the old format's text, and in Markdown two spaces and a line under the item's text (a `<br>` in a table cell). An image names its file in `images/`. A link is a `link` mark with its address, whether typed, pasted, or made with Link…; `attrs.links` says the note's addresses are links, and a note saved without it has its addresses made links once as it opens (`convert.linkify()`). |
| `x`, `y`, `w`, `h` | Window position and size. A maximized note saves the rectangle it had before, and a collapsed note saves its expanded height as `h`. |
| `hidden`, `archived`, `sort_order` | Whether the note is hidden, whether it is archived, and its place among the hidden notes or in the archive. An archived note shown stays archived, and hidden again it goes back to the archive. |
| `stack` | Where the note was in the stack of windows, so the next start stacks them the same; -1 when hidden. |
| `on_top`, `font_size` | Always on top and the note's font size. |
| `color` | A name from `styles.PALETTE`. An unknown name loads as the default, `yellow`. |
| `opacity`, `solid_in_use` | How far below the title bar the note fades, from `0.0` to `1.0`, and whether it is solid while in use. |
| `collapsed` | Whether the note is shown as its title bar only. |
| `format` | The form `doc` is saved in, `config.FORMAT`; a note without it, with `doc`, is format 1. |

A note without `doc` is one Ynote 1 saved: text with ranges, and
structure kept as characters in it (`config.py`). It opens converted
(`convert.note_doc()`).

Other files under `~/.config/ynote/`:

- `images/` holds a copy of every inserted image, named by a UUID, so a note
  keeps working after the original file moves. An image is deleted once no
  note uses it, nor any copy of the notes kept to go back to: `notes.json.bak`,
  `backups/`, `notes-old.json`, and a file set aside as damaged. If one of
  them cannot be read, no image is deleted.
- `settings.json` records app-wide state: whether login autostart was set up
  once, find's Match case, regular expression, and All notes, and the emoji
  used last.
- `notes-old.json` is the file of Ynote 1, kept as it was when Ynote first
  opened it in today's format, which Ynote 1 cannot read.
- `backups/` holds a copy of `notes.json` from each of the last seven days
  Ynote started, or ran into, made at the start or at the first save of a new
  day (`storage.back_up_daily()`): `notes.json.bak` is replaced at every
  start. Before notes of an older format are migrated, the file is
  kept there too, as `notes-format-<n>.json`.

A field Ynote does not know, as one a newer Ynote added, is saved again as
it was. A note Ynote cannot read is locked, and kept exactly as saved: one
of a higher `format`, saved by a newer Ynote; one whose `doc` is not a
document or fails to migrate; or one the page cannot read
(`web_note_window.py`, `_do_unreadable()`). It shows read-only under a
notice, nothing changes its document (`lockPlugin` in `editor.js`), only
where it is and how it looks are saved, and while one is open no image is
cleaned up. A change to how documents are saved that the Ynote before could
not read raises `config.FORMAT` and adds a step to `convert.MIGRATIONS`,
which older notes go through as they open.

## Editing and saving

This diagram shows what an edit causes, from the keystroke to the files on
disk.

```mermaid
%%{init: {'theme': 'base', 'themeVariables': {'actorBkg': '#FFFFFF', 'actorBorder': '#4A5568', 'actorTextColor': '#1A202C', 'actorLineColor': '#64748B', 'signalColor': '#1A202C', 'signalTextColor': '#1A202C', 'noteBkgColor': '#FFF4D6', 'noteBorderColor': '#B7791F', 'noteTextColor': '#1A202C', 'labelBoxBkgColor': '#E2E8F0', 'labelBoxBorderColor': '#4A5568', 'labelTextColor': '#1A202C', 'loopTextColor': '#1A202C'}}}%%
sequenceDiagram
    box rgb(255, 255, 255)
    actor User
    participant Page as note page
    participant Win as WebNoteWindow
    participant App as PostItApp
    participant Disk as ~/.config/ynote
    end
    Note over User,Disk: Each edit reaches the window at once, and the notes are saved once edits pause for 600 ms
    User->>Page: keystroke or action
    Page->>Page: ProseMirror transaction, undo step
    Page->>Win: changed message with the document
    Win->>Win: restart the 600 ms save timer
    Note over Win,Disk: Save timer fires
    Win->>App: request to save all notes, save_all()
    loop every note
        App->>Win: request for the note dict, to_dict()
        Win-->>App: note dict
    end
    App->>Disk: notes.json, written to a temp file and renamed
    App->>Disk: deletion of image files nothing references
```

- Moving or resizing a note also starts the save timer.
- Undo history lives in the page, in memory.
- While the app runs, an image is kept if a note has shown it in this run,
  which covers its undo history, or the clipboard Ynote keeps refers to it.
  Quitting saves once more and keeps only images the saved notes, or
  `notes-old.json`, use.

## The `ynote` commands

`ynote read NOTE` and the other commands (`cli.py`) let an AI agent such as
Claude Code, or a script, read and change the notes of the Ynote running. A
command cannot write `notes.json` itself, as the app saves over it, so each
is one D-Bus call to the app on its own bus name: `Call` of the
`io.github.youngsikyang.ynote.Agent` interface, a JSON request in and a JSON
reply out (`agent.py`).

`ynote select` and `ynote wait` work with the user in a note: `select` lights
a place and scrolls to it (`web/src/point.js`); `wait` shows a reply box
below the text (`web/src/reply.js`) and answers once the user sends a reply
or presses a choice, with what they wrote, what they had selected, and the note
before and after, which `agent.note_changes()` tells apart line by line. A
wait has no time limit unless `--timeout` gives one: it ends when the user
replies, hides or deletes the note, or the command that waits is gone, which
the agent sees as its D-Bus name vanishing, so no reply box is left behind.
Neither takes the focus, so keys typed in the agent's terminal stay there.

A note goes out and comes in as Markdown (`agent.note_markdown()`), the
clipboard's with more: a code block's fence holds its title, whether it
is collapsed, and whether Run uses no terminal,
```` ```bash title="Build" collapsed no-terminal ````, and an image is the
path of its file. Read and written back, it is the same note.

```mermaid
%%{init: {'theme': 'base', 'themeVariables': {'actorBkg': '#FFFFFF', 'actorBorder': '#4A5568', 'actorTextColor': '#1A202C', 'actorLineColor': '#64748B', 'signalColor': '#1A202C', 'signalTextColor': '#1A202C', 'noteBkgColor': '#FFF4D6', 'noteBorderColor': '#B7791F', 'noteTextColor': '#1A202C', 'labelBoxBkgColor': '#E2E8F0', 'labelBoxBorderColor': '#4A5568', 'labelTextColor': '#1A202C', 'loopTextColor': '#1A202C'}}}%%
sequenceDiagram
    box rgb(255, 255, 255)
    participant Claude as Claude Code
    participant Cli as ynote command
    participant Agent as Agent, agent.py
    participant Win as WebNoteWindow
    participant Page as note page
    end
    Note over Claude,Page: An edit is made in the open note as one undo step, and saved as any edit is
    Claude->>Cli: ynote replace NOTE OLD NEW
    Cli->>Agent: JSON request, over D-Bus
    Agent->>Agent: the note's Markdown, changed, made a document
    Agent->>Win: new document and the one it was made from, agent_edit()
    Win->>Page: both documents, ynote.agentEdit()
    Page->>Page: one transaction over the part that differs
    Page->>Win: changed message with the document
    Page->>Win: agent-done message
    Win->>Agent: the edit done, edited()
    Agent-->>Cli: JSON reply
```

- The page replaces only the part that differs, found with
  `findDiffStart()` and `findDiffEnd()`, so the caret and the rest stay, and
  Ctrl+Z in the note takes the edit back in one step.
- The page first checks that the note still holds the document the edit was
  made from. One typed in since is refused, and the agent reads it again.
  For `write` and `replace` it also checks that the note's Markdown reads
  back as the note, but for bold on spaces, which Markdown cannot start or
  end bold with, and finds the part that differs from what it reads back
  as, so bold on a space elsewhere stays. What it does not keep, as a `<br>`
  in inline code in a table cell, is refused, as an edit would lose it
  elsewhere in the note.
- A note made or shown by a command leaves the focus where it is
  (`show_unfocused()`): what is typed in the terminal stays there.
- `ynote install-claude-skill` copies `ynote/skill/SKILL.md` into
  `~/.claude/skills/ynote/`, where Claude Code finds it.

## Startup

1. `main()` sets `GDK_BACKEND=x11` before GTK loads. Otherwise GTK would pick
   any Wayland socket it finds. See [Why X11](#why-x11). It also sets
   `IBUS_ENABLE_SYNC_MODE=1`, unless set, so that an input method such as
   Korean's answers each key in turn: answered asynchronously, a busy computer
   took keys out of order, and Enter after a Korean word could land after the
   next word had started. Answering in turn, ibus commits a syllable still
   being composed once more when a click or the focus ends it, after WebKit
   has put it in already; the page drops that second one
   (`dropRecommit()` in `editor.js`).
2. `PostItApp.do_startup()` creates the config directories, sets up login
   autostart on an installed app's first run, and creates the tray icon.
3. `_load()` copies `notes.json` to `notes.json.bak`, creates a window for
   each saved note, or one empty note when there are none, then deletes
   image files no saved note uses. Notes Ynote 1 saved are copied to
   `notes-old.json` first, and saved in today's format once open. If
   `notes.json` exists but cannot be read, it is renamed to
   `notes.json.broken-<time>` instead of being overwritten, the user is
   warned, and no image is cleaned up while that file cannot be read, so the
   kept notes' images survive. A note whose window fails to open is kept as it was read
   and saved back unchanged, with image cleanup skipped and a warning, so a
   bug in opening notes never deletes them.
4. `do_activate()`, which also runs when Ynote is started while it runs,
   brings the visible notes forward. When none is visible, it shows the one
   hidden note where it was, or lists the hidden notes at the pointer when
   more are hidden, or makes a new note at the pointer when none is.

## Mechanisms

- **Page and window.** The page sends JSON messages through
  `window.webkit.messageHandlers.ynote`; `_on_message()` runs `_do_<type>()`.
  `ready` makes the window send the note with `ynote.load()`, `changed`
  carries the document after every edit, and `move` and `resize` start a move
  or resize from the mouse press the window saw last, as a window manager
  needs. The window changes the page with `ynote.set()`.
- **One web process.** Every note's web view is related to another's, so all
  pages run in one web process: one each would take about 250 MB per note.
  Hardware acceleration is off: it saves hundreds of MB on some systems,
  and WebKit 2.50 (Ubuntu 22.04) drawing by an Intel GPU left parts of a
  page undrawn until the next key, as an empty item's bullet and the text
  cursor in an empty to-do item at the top of a note.
  A related view would share its relative's content manager, and so its
  messages, so each view gets one of its own. All views share one settings
  object, made before the first view: a view made with default settings
  starts with hardware acceleration, and turning it off after, with two
  pages in the process, crashed the web process on a real GPU (Xvfb, which
  renders in software, does not show it).
- **A new note at once.** Loading a note's page took up to a second, so the
  next new note is made ahead, hidden, its page loaded, once Ynote starts
  and right after each new note (`app._make_spare()`); New note shows it.
  Loading while the new note is typed in did not slow the typing. It is no
  note until then: nothing saves, lists, or shows it. A window shown before
  its page is drawn was black for a moment on a desktop, so a note's window
  stays clear (GTK draws an RGBA window at its opacity) until the page,
  shown, says `painted`, a frame after it is drawn, or for at most 3 s.
  Each wait has a number, and only `painted` with it ends it: an answer to
  an earlier one, as from the page drawn while hidden, came too early.
- **Actions.** `actions.js` lists every action once. The toolbar, ＋, the /
  menu, the note's menu, and Help's keyboard shortcuts (F1) are made from it, so
  an action has the same name, icon, Markdown, and keys everywhere. An action
  the window does (`window: true`) posts its id to the app.
- **Menus.** The page builds a menu as JSON and posts it with the rectangle it
  hangs from; `WebPopup` shows it there, inside the monitor, flipping above or
  below, and grabs the seat and GTK's input as a `Gtk.Menu` does, so a click
  anywhere else closes it without acting. The menu page reports its size,
  measured whole before the window fits it, and what is chosen, which the
  note hears before the menu closes. A menu with a field, as the emoji
  picker, the link form, and the hidden notes, takes the keys in its page
  instead, through the input method, so Korean is typed there too.
- **The right-click menu.** The editor does not see a right button's press,
  which would move the cursor and take away cells selected. A right click
  off the selection, in a cell that is not one of those selected too, moves
  the cursor there first (`clickedPos()`, `onSelection()` in `chrome.js`).
  The menu keeps the selection it was made for and puts it back before it
  acts, as cells selected became a cursor once the menu took the focus.
- **Menus and the focus.** A menu takes the mouse and keys once its window
  is mapped. On GNOME, Ynote's windows are X windows on a Wayland desktop, and
  a click on another app or the desktop never reaches the X server, so no
  grab sees it; while a menu is open, the window manager's active window is
  checked, and its turning to a window not Ynote's, or none, closes the menu.
- **Toolbar.** When the bottom bar is too narrow, its last tools hide and go to
  the top of ＋'s menu (`layoutToolbar()`, on every resize). A tool tells the
  desktop whether its format is on (`aria-pressed`).
- **The / menu.** `slash.js` notes a / typed where a word starts and what is
  typed after it; `chrome.js` shows the matching actions (`actions.SLASH`) in
  the popup, which then takes no keys: the editor passes it Up, Down, Enter,
  and Tab. A space, Esc, or moving away ends it, so paths type as usual.
- **Rules of the content.** `structure.js` keeps, after every change and when
  a note loads: a table's first row its header, and a line at the end of the
  note, so the cursor can go below anything. Typing in an empty header cell
  starts bold; a double click in code selects a line, a triple the block;
  short inline code stays on one line.
- **Expands.** A title is one line of text: the block commands are off in
  it (`commands.inTitle()`), so their buttons and / items are too, and
  blocks pasted in it go in as their text. An expand's edge is a wall
  for Delete and Backspace: they move the cursor over it, never anything
  into or out of the expand, nor select it whole, nor change its folded
  lines, which are not seen (`editor.js`).
- **A collapsed code block.** A code block has a `title` and whether it is
  `collapsed`: collapsed, its head alone shows, its chevron and title, with
  Run and Copy, as a command run often and seldom read (`CodeBlockView` in
  `views.js`). Its code, unseen, is never where the caret is: arrows go
  over it, making an empty line where none is past it, as at a code
  block's edge (`overCollapsed()` in `editor.js`), a selection's end takes
  it whole and goes on into a line next to it, or else stays at its edge,
  taking in nothing beyond, and it is drawn selected; Shift with Up or Down
  goes over it so too (`extendOverCollapsed()`), as the browser, finding no
  text in it, went on into what came after. Backspace or Delete beside it
  selects it before taking it, taking away an empty line first
  (`codefold.js`); arrows on it so selected go over it (`overSelectedCollapsed()`),
  and a click on a line puts the caret there, as the browser kept the selection. A drag over a block's
  head, which is not text, is the note's, not the browser's, which lost
  the caret there: it ends at the block's code. Find opens it while a
  match in it is the current one, as a folded expand. Collapsing is not an
  edit to undo, but naming is; Markdown, in a copy or an export, has the
  code alone.
- **Confluence as the reference.** The editor mostly does as Confluence
  does, and otherwise where that works better: Enter on an empty line of an expand or of
  code stays in it, Down from a table last in an expand leaves the expand,
  Right at the very end of a table or a code block puts the cursor after it,
  and Left at the very start of one, or of an expand, before it, where
  Confluence puts a gap cursor and Ynote an empty line that goes again if
  left as it is,
  arrows select a divider, and Delete before a table selects it.
  A table holds no table, unlike Confluence's: a
  Markdown table cannot, and Markdown is how a note leaves Ynote.
- **Links.** One kind of link, a mark: an address typed becomes one once a
  space or Enter typed right after it ends it, and one pasted at once
  (`links.js`); Link… (Ctrl+K) gives a link text of its own, or changes or
  takes it away, in a form in the popup (`chrome.js` `openLink()`), and
  `[text](address)` typed makes one too. A click opens a link: its
  right-click menu changes it. A link is one piece, a chip,
  as in Confluence: its icon and text on a ground, the caret never in its
  text, which Link… changes. By either end of a link the caret is drawn out
  of it, by images that take no room beside it. In Markdown a link is
  `[text](address)`, or the address alone when that is its text.
- **Copy and paste.** The window keeps the clipboard. The page takes Ctrl+C,
  X, V, and Shift+V in its keymap, in turn with the keys before them, and
  posts `clipboard` with what is selected, as a ProseMirror slice; one
  ending at the very start of an expand's title stops before that expand
  (`commands.rangeBeforeTitle()`, which typing, deleting, and cutting over
  such a selection keep to as well, Korean composing included), and one
  from a title's end into its lines takes those lines (`copied()` in
  `note.js`). The window
  puts its Markdown on the clipboard (`markdown.to_markdown()`), or its text
  when it is all code, and keeps the slice, which a paste into a note uses
  while Ynote still owns the clipboard. An image copied alone goes on the clipboard as its picture
  (`lone_image()` in `web_note_window.py`). Text from another app is read as Markdown
  (`markdown.from_markdown()`) and pasted as a
  slice, open at a paragraph at either end so it joins the line; into code it
  goes as it is. Blocks pasted in an expand's title, one line of text, go in as their text. Blocks pasted on an empty line take its place, and a whole
  table pasted in a cell goes after its table. Cells copied from a table (a
  slice open into one) go into the cells from the cursor's on, or fill the
  cells selected, as prosemirror-tables pastes them, each made the kind of
  the row it lands in (`pasteCells()` in `note.js`). A note is not stored as
  Markdown: Markdown is only how text crosses the clipboard, how notes leave
  in an export, and how the `ynote` commands read and write them.
- **Markdown.** `markdown.py` writes a document's blocks as GitHub's
  Markdown, a line to a paragraph, as a note reads: an empty line is an
  empty paragraph. A list item or a quote holds blocks of any kind, indented
  under the item's text or behind `>`; an expand is HTML's `<details>`, with
  a blank line inside at each end, as GitHub needs to read Markdown in HTML;
  a table cell's lines are joined by `<br>`. Text Markdown would read as a
  format has a backslash before it, and a blank line that only keeps two
  blocks apart, as after a table or before a divider, is written and read
  alike, so the Markdown of a note reads back as the same note
  (`tests/test_markdown.py` checks that of notes made at random too).
- **Export.** Export all as Markdown… asks for a new folder in a save dialog
  and `PostItApp.export_markdown()` has `export.export_notes()` write every
  note, hidden ones too, into it, then opens it in the file manager. A file
  is the note's `to_markdown()`, given `image`, so its images are written as
  `![name](images/file)` with their files copied into `images/` beside it;
  on the clipboard images are left out. Files are named after the title, or
  the first line, with a number for names alike in any case; a name already
  taken on disk gets a number too, so nothing is written over.
- **Dialogs.** Every dialog, Export, Image…, File…, and Folder… and the
  warnings, goes through `dialogs.py`. A file dialog is GTK's own, not the
  native one, so the window is Ynote's to move: the window manager centers
  a dialog on its note, which at a monitor's edge put part of it on the next
  monitor, so once shown it is moved into the note's monitor's work area,
  and made to fit it. A dialog is not modal: GNOME, set as Ubuntu sets it,
  attaches a modal dialog to its window and lets no app move it.
  `dialogs.run()` waits for the answer itself, as `Gtk.Dialog.run()` makes a
  dialog modal; one runs at a time, a second asked for brings the open one
  forward; and the wait ends when the dialog is destroyed, as quitting does.
- **Images.** A paste with an image on the clipboard saves it as a PNG in
  `images/` and puts it at the cursor.
- **Find.** A ProseMirror plugin (`find.js`) lights the matches of each block's
  text, plain or as a regular expression. The current match's folded
  expands open while it is current (not an undo step), and the others fold
  back.
- **Finding in every note.** Find's All notes asks the window for the
  matches of the query in every note, hidden ones too (`search.find_matches()`
  over each note's text), and lists them in place of the note's text, the
  match marked where the window found it. A match chosen shows its note and
  opens its find on the query; the list stays in the searching note, to
  choose the next, unless the match was in that note. Match case, regular expression, and All notes
  are kept in `settings.json` (`find`) and sent to every note.
- **The toolbar.** Every note's bottom bar shows or not by `toolbar` in
  `settings.json`, which Toolbar in the note menu sets; the app tells every
  note, hidden ones and the note made ahead too.
- **Links to files and folders.** A link with a `file://` address
  (`files.py`): a folder's ends with `/`, so the page draws a folder's or a
  file's icon before it without asking the disk, and every character that
  could end an address or a Markdown link is escaped. A page cannot read a
  dropped file's address, and WebKit put it in as text, so the window takes
  a drop from another app (`_on_drag_drop()`), asks for its addresses, and
  sends them with the point to `ynote.insertFiles()`, which puts them in as a
  paste is; a drag from a note stays WebKit's. Files copied in a file manager
  paste the same way. An image dropped or pasted is copied into images/;
  File… and Folder… link only. A click opens a file in its default app, or
  a folder in the file manager (`app.open_file()`), but never runs a
  program, and says so when the file is gone; Show in folder asks the file
  manager over D-Bus (`org.freedesktop.FileManager1`), else opens the
  folder.
- **Hidden notes and the shortcuts.** Both are menus of the popup window:
  the hidden notes under a title, latest hidden first, each a card of its
  note's colors, centered below the pointer that chose it
  (`web_note_window.HiddenList`), and
  Help, the keyboard shortcuts made from the actions (`menus.helpPage()`) in
  two columns, then About: Ynote, its version and maker, where the notes are, the project, and
  Check for updates, which asks GitHub for the releases only when clicked, away from the window
  (`updates.py`, from `web_popup.py`), and shows each newer one's notes. A Ynote its .deb installed
  (under `/usr/share/ynote/`) then offers Download, which saves the newest package, from the
  project's releases alone, in the Downloads folder after checking it is a .deb, and Install, which
  runs `sudo apt install` on it in the user's terminal (`run.run_in_terminal()`), where the password
  is asked in sight: Ynote never holds it. Run from source, it offers the release page. The tray menu lists the
  open and the hidden notes in a submenu each instead, which the desktop
  draws by the icon and closes. No menu opens from outside a note: on a Wayland desktop an X
  app knows neither where the pointer is over the shell nor of a click on
  another app.
- **The archive.** Archived notes are hidden notes kept out of the hidden
  notes' list, count, Show all, and the tray. A card's button archives its
  note, or in the archive unarchives it, and Archive and Hidden notes at
  the list's foot switch lists; each sends a `change`, not a `pick`, so the
  menu stays open and `HiddenList` shows it again as it is now. A field over
  either list keeps the cards whose title holds what is typed
  (`searchField()` in `menu.js`); `HiddenList` keeps what is typed, so the list,
  shown again, stays found in. It finds by title only: Find's All notes
  finds in the text of every note.
- **Opacity.** Everything below the title bar fades alike, text too, by
  the page (`--body-opacity`); the title bar stays solid, so a note is found
  and moved at any opacity, down to 0%. With Solid while in use
  (`solid_in_use`, always at 0%), the rest is solid while the mouse is on
  the note, it is active, or its menu is open. Seeing through needs a
  compositor. WebKit before 2.52 (Ubuntu 22.04), drawing in software,
  paints what changes over what it painted without clearing it, so a faded
  page turned solid once drawn again: there the whole window fades
  instead, its title bar too, down to 20% so a note is still found
  (`web_view.page_fades()`, `MIN_WINDOW_OPACITY`).
- **Collapse.** A collapsed note is its title bar and cannot be resized; its
  height is held by a size request, as GNOME made it 1px tall from what the
  web view asked for. A maximized note cannot be collapsed.
- **Least size.** A note is never resized below 180 × 120, its title bar's
  height when collapsed (`_apply_min_size()`, a GDK geometry hint), and a
  note saved smaller opens at that size.
- **Shown again where it was.** A note keeps where it last was while shown,
  and is moved there as it is shown again: the window manager would place a
  window mapped again anew.
- **Scrolling.** WebKit's smooth scrolling is off: its animation, drawn in
  software, lagged behind the wheel, and a notch already moves about as far
  as GTK's views do. The first notch after the pointer comes in, which GTK
  gives no amount (see Alt+scroll), goes to the page as a notch the way
  `scroll_amount()` tells (`_scroll_notch()`). The editor fills the space between the bars, so a press
  or a drag below the text is in the editor, as on any line.
- **Drags over tables.** WebKit moved the start of a drag that began
  outside a table and passed over one to the table's edge. The start is kept
  as the button goes down; while the drag crosses a table, the browser's
  selection is hidden and the range from the start to the pointer is drawn
  as decorations, and on release it becomes the selection (`structure.js`,
  `dragAcrossTablesPlugin`).
- **Running commands.** A code block whose `language` is a shell's (`sh`,
  `bash`, `shell`, `zsh`; `schema.isShell()`) has a Run button; Shell
  commands in its right-click menu sets it to `bash` or back, and Run
  without a terminal there its `terminal` attribute, kept with the block.
  The window takes the same commands again within `run.AGAIN_AFTER` for a
  double click. Run sends the lines selected in the block, else all of
  it, to the window (`run` message), and `run.py` writes them, after the
  user's own startup file, into a startup file of the user's shell, bash or
  zsh, which the first terminal found starts: the shell stays as itself
  afterwards, aliases and PATH as in any terminal, and Ctrl+C leaves it;
  job control is turned on before the commands, so Ctrl+Z stops one for bg
  and disown. A terminal Ynote opens comes up over the notes on top, which
  are let down (`let_window_up()`) until a note gets the focus back from a
  window not Ynote's; so does the app a link opens, a file's, a folder's, a
  page's, or Show in folder's. The terminal gets one argument, a launcher script, never the commands,
  which every terminal parses its own way. Markdown keeps the language as
  the fence's (```` ```bash ````).
- **Shell commands in colors.** `shell.js` reads a shell block's text into
  spans as Ubuntu's text editor does (GtkSourceView's `sh.lang`: keyword,
  variable, string, comment, subshell, function) and draws them as inline
  decorations in its Yaru colors (`note.css`); a change reads again only the blocks it
  touched and replaces only the spans that differ. A block of more than
  `MAX_SPANS` stays one color: it is one text node, which the view draws
  again whole, every span, at each key.
- **Runs without a terminal.** The page gives each a name, unique also
  across a page loaded again, and follows its block through edits
  (`runs.js`): a block's start and its content's start mapped together, so
  a block deleted lets its runs go rather than passing them to the block
  after it. Those still going are set aside with the deleted node, and
  taken back when that very node comes back, as undo and a drag put it
  back, a paste never; `run.Runs` starts it in a process group
  of its own, its output in a file under `~/.cache/ynote/runs/`, and tells
  the page and the tray as its state changes: running while anything in
  the group runs, an app it started and left included; Stop sends SIGTERM
  to the group, and only once it is still going after `STOPPING_SECONDS`
  does the button become Force stop, SIGKILL, never sent unasked, as a
  build may take long. The block's Run button is Stop meanwhile, and its
  right-click menu has Stop and Show output, which follows the file in a
  terminal (`tail -f`); the tray's Running lists them, also once their
  block or note is gone. A run that ends in an error, its shell's status,
  as GLib's child watch gives it, not 0, leaves the block's Run red until it
  runs again, with a terminal or without. The page decides how long a
  run's file is kept: while a block holds the run, its last alone. A run
  the page lets go of, its block run again, or deleted and the run done, is told to
  the app (`run-gone`), as are all of a note's when the note is deleted or
  its page loaded again (`Runs.release()`); its file goes once it is done.
  Runs go on after Ynote quits, which deletes their files, as does its next
  start, for a Ynote that did not quit.
- **Alt+scroll.** The note it steps to is brought forward at the X
  server's time, as from the tray, and gets the focus when Alt is let go
  (`end_note_switch()`): GNOME keeps the focus where it was while Alt is
  held. GTK on X11 starts measuring smooth scrolls over as the pointer
  comes into a window, after a start or as a note comes up under it, and
  gives the first no amount, marked as a stop; `scroll_amount()` takes its
  way from the wheel's position, which the X server keeps, read as the
  pointer came in and again then (`wheel.py`), or else counts it as a notch
  the way the last went (Xwayland sends no touchpad stop).
- **Login autostart.** `autostart.enable_on_first_run()` writes
  `~/.config/autostart/ynote.desktop` once per user, and only when the
  `ynote` command is installed. Start at login in the note menu adds or
  removes that file.
- **Bullets and numbers.** A bullet, and a numbered item's number, are
  drawn by the page beside the item, as the to-do box is, not as the
  list's marker, so each is placed as the box is. A number is text the page
  sets from decorations (`views.js`), not a CSS counter. Both were made so
  when WebKit 2.50 drawing by the GPU left an empty item's marker undrawn
  and a counter as it was; they were kept once the GPU was turned off.
- **Corners.** With a compositing window manager, the window has an RGBA
  visual and the page a transparent background, so the note's corners are
  round, and a menu's too. Without one, both are square. A menu has an
  outline and no shadow: drawn in software, a soft shadow looked unnatural.

## Why X11

Ynote always runs on GTK's X11 backend, through XWayland on a Wayland session.
Native Wayland does not let an app place its own windows or keep them on top,
and Ynote depends on both for saved positions, snapping, and pinning. The tray
icon is an application indicator, which the desktop draws and positions. It
replaced `Gtk.StatusIcon`, an X11 mechanism whose menu GNOME Shell under Wayland
opened in the middle of the screen.

## The snap

Besides the `.deb`, which uses the system's GTK and WebKit, Ynote is built
as a snap for the Snap Store (`snap/snapcraft.yaml`, `./build-snap.sh`), and
its end-to-end tests run against it too (`PACKAGE=snap tests/e2e/run.sh all`).
The snap's confinement
is classic: a code block runs in the user's own terminal and shell, which a
confined snap cannot reach. A classic snap runs on the host's files, with no
mount namespace, so the snap carries its own libraries and keeps the host's
out:

| What | How |
| --- | --- |
| C library and Python | The base snap's, core24: the snap leaves out what its base holds. `snap/local/launcher` starts the base's Python through the base's dynamic linker. |
| GTK, WebKit, ibus and fcitx modules | The snap's, from Ubuntu 24.04. snapcraft points their programs at the base's dynamic linker (`enable-patchelf`); the launcher sets `LD_LIBRARY_PATH` and the variables GTK and GIO load modules by, and makes GTK's module caches once per revision. |
| WebKit's helper processes | Started from a path built into the library, `/usr/lib/<triplet>/webkit2gtk-4.1`, with no setting to change it. `snap/local/relocate.py` overwrites it with a path of the same length into the snap. |
| Mesa | A part of its own, left unpatched: once patchelf changed it, Mesa crashed looking for its own build ID. WebKit starts it even to draw in software. |

Each variable the launcher changes keeps the host's value in
`YNOTE_HOST_<name>`. A program Ynote starts, a terminal for a code block or
an app for a link, gets the host's values back (`run.host_env()`): a host
program with the snap's `LD_LIBRARY_PATH` fails on the base's C library.

## Testing

Every behavior is tested end to end in the real app, the `.deb` or the
snap, in Ubuntu 26.04 and 22.04 containers, on GNOME's window manager run
headless ([tests/e2e/BEHAVIORS.md](tests/e2e/BEHAVIORS.md)), driven
and read as [tests/e2e/README.md](tests/e2e/README.md) shows. The pure
modules have unit tests in `tests/`. See
[CONTRIBUTING.md](CONTRIBUTING.md#test).
