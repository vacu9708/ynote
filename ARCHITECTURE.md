# Ynote Architecture

Ynote is a single-process GTK 3 app written in Python with PyGObject. One
`Gtk.Application` (`PostItApp`) owns every note window. Each note is a
frameless GTK window holding a WebKit web view, and the whole note is the
web page: its title bar, bottom bar, find bar, and a ProseMirror editor. The
window handles what only a window can do. Ynote runs on GTK's X11 backend, through
XWayland on a Wayland session, because it places and pins its own windows,
which native Wayland does not allow. Everything a user creates is saved
under `~/.config/ynote/`.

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

| Part | Files | Does |
| --- | --- | --- |
| Entry | `ynote.py`, `ynote/main.py`, `ynote/cli.py` | Starts the app, or runs an `ynote` command against the running one |
| App | `ynote/app.py` | The app's life, the tray, the set of notes, and saving |
| Note window | `ynote/web_note_window.py`, `ynote/web_popup.py`, `ynote/web_view.py` | One window per note, the popup that shows every menu, and the web views |
| Agent | `ynote/agent.py` | The D-Bus object the `ynote` commands call |
| Pages | `web/src/`, bundled into `ynote/web/` | The note page (bars, find, editor) and the menu page |
| Pure logic | `storage.py`, `models.py`, `convert.py`, `markdown.py`, `search.py`, and others | Reading and writing files, converting, and finding, with no GTK |

## Saved data

`notes.json` is a list with one object per note: its ProseMirror document as
JSON (`doc`) and the state of its window: position, size, color, pinned,
hidden, and archived. Beside it, `~/.config/ynote/` holds `images/` (a copy of
every inserted image), `settings.json`, and `backups/` (a daily copy of
`notes.json`). A note of an older format is converted as it opens, and one
Ynote cannot read is kept as it was.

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

## The `ynote` commands

`ynote read NOTE` and the other commands (`cli.py`) let an AI agent such as
Claude Code or Codex, or a script, read and change the notes of the running Ynote. A
command cannot write `notes.json` itself, as the app saves over it, so each
is one D-Bus call to the app (`agent.py`): a JSON request in and a JSON
reply out. A note goes out and comes in as Markdown (`markdown.py`).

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

- The page replaces only the part that differs, so the caret and the rest
  stay, and Ctrl+Z in the note takes the edit back in one step.
- The page first checks that the note still holds the document the edit was
  made from: one typed in since is refused, and the agent reads it again.
- `ynote select` and `ynote wait` work with the user in a note: `select`
  lights a place and scrolls to it, and `wait` shows a reply box below the
  text and answers once the user replies. Neither takes the focus.
