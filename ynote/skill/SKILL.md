---
name: ynote
description: Read, search, write, and edit the user's Ynote sticky notes with the `ynote` command, when the user asks to look something up in their notes or to put something into them, such as a command, a summary, or an image.
allowed-tools: Bash(ynote:*)
---

# Ynote notes

Ynote is the user's sticky-notes app. The `ynote` command reads and changes
the notes of the Ynote that is running. Every change shows in the open note
at once, and the user can undo it there with Ctrl+Z.

Touch the notes only for what the user asked. There is no command to delete
a note, and none is to be worked around: to take a note out of sight, hide
it.

## Commands

A note is named by its title, or by its id when titles repeat
(`ynote notes` lists both). Markdown and code go in on standard input.

| Command | Does |
| --- | --- |
| `ynote notes` | Lists the notes, one per line: id, `shown`/`hidden`/`archived`, title, first line |
| `ynote read NOTE` | Prints a note as Markdown |
| `ynote find TEXT` | Prints every line that holds TEXT, any case: note id, title, line |
| `ynote new TITLE` | Makes a note holding the Markdown; prints its id |
| `ynote write NOTE` | Makes a note hold the Markdown, all of it |
| `ynote append NOTE` | Adds the Markdown at the end of a note |
| `ynote replace NOTE OLD NEW` | Makes text OLD, found once in the note's Markdown, NEW |
| `ynote code NOTE TITLE` | Makes the code of the code block titled TITLE the input |
| `ynote rename NOTE TITLE` | Gives a note a title |
| `ynote hide NOTE`, `ynote show NOTE` | Hides or shows a note |

Pass Markdown with a quoted heredoc, so the shell leaves it as it is:

````bash
ynote append "Build notes" <<'EOF'
```bash title="Build" collapsed
make -j8 && make test
```
EOF
````

## Editing

- Read the note first, and change it in the smallest way that does it:
  `code` for a code block with a title, `replace` for a piece of text,
  `append` to add. `write` replaces the whole note: keep everything the
  user did not ask to change, as read.
- `replace` takes the text as `ynote read` prints it, Markdown included,
  and it must be there exactly once: give more of it when it is not.
- When a command says the note changed, read it again and redo the change.
- When it says the note holds what its Markdown does not keep, `replace`
  and `write` cannot change it without losing that: use `code` or `append`,
  or tell the user what to change by hand.

## The Markdown

What `ynote read` prints, written back, gives the same note:

- Headings, **bold**, `inline code`, links, bullet, numbered, and checklist
  items (`- [ ]`, `- [x]`), quotes, dividers (`---`), and tables.
- A code block's fence holds its language, its title, and whether it is
  collapsed: ```` ```bash title="Build" collapsed ````.
- An expand is `<details open>` (open) or `<details>` (folded), with its
  title in `<summary>`, and a blank line after both.
- An image is `![name](path)`: reading gives the path of its file, which
  you can open to see it; writing takes any image file's path, and Ynote
  keeps a copy.
- A link to a file or folder is `[name](path)` to it, written as an absolute
  path or a `file://` address.
