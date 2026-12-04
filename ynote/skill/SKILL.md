---
name: ynote
description: Work in the user's Ynote sticky notes with the `ynote` command, when they mention Ynote or their notes, or ask to look something up in them or put something into them, such as a command, a summary, a table, or an image; also to read what they have selected, insert under a heading, pin, color, collapse, hide, archive, or delete a note.
allowed-tools: Bash(ynote:*)
---

# Ynote notes

Ynote is the user's sticky-notes app. The `ynote` command reads and changes
the notes of the Ynote that is running. Every change shows in the open note
at once, and the user can undo it there with Ctrl+Z.

Touch the notes only for what the user asked. To take a note out of sight,
hide it or archive it. Delete one only when the user asked you to delete
that note: `ynote delete` asks them on the note itself, and waits up to
five minutes for their answer. Only their press of Delete on that sheet
deletes it. If they choose Cancel or Hide, or do not answer, the note is
there, and so it stays: do not ask again or work around it.

## What a note holds

A note is a free-form page, not a form. What it holds, and how to write it:

| A note holds | Write it as | Know |
| --- | --- | --- |
| Heading | `# text` | **One level only.** `##` and `###` are read as `#`: use `#`, and bold for a smaller title |
| Bold, inline code, link | `**bold**`, `` `code` ``, `[text](url)` | |
| Bullets, numbered steps, checklist | `- `, `1. `, `- [ ]` / `- [x]` | Nest by indenting. The user ticks to-dos with a click |
| Quote, divider | `> text`, `---` | |
| Table | a Markdown table | A cell holds lists and code too, its lines joined by `<br>` |
| Expand | `<details>` | A section that folds away, with its title in `<summary>` |
| Code block | a fence with `title="..."`, `collapsed`, `no-terminal` | A command the user runs there with a click, in their terminal, or in the background with a Stop button; copies a command with a double click on its line |
| Image | `![name](path)` | Ynote keeps a copy of the file |
| File or folder link | `[name](/absolute/path)` | A click opens it |
| Emoji, date | the character itself | |

Put a command the user will run, such as one you just ran for them, in a
code block with a short `title`, so a run needs one click; a long output,
a log, or a note's text is better as plain text or a quote than in a code
block.

What belongs to the user, not to you: opacity, finding in every note
(Ctrl+F), and running a code block. You can pin, collapse, color, place,
and size a note and its text, and hide, archive, show, or delete it.

Point when the user has to see where you mean, as in "this line" or "the
step I changed": `ynote select` lights it and scrolls there, and you decide
when it is worth it and when to `--clear` it, as the user is reading, not
typing there. It goes by itself when the user selects or edits something
else. What you pointed at is what `ynote current` reads back once the user
uses that note.

Keep the screen tidy, as the user sees every note you make:

- Look at `ynote notes` first and put what you have to say in a note that is
  there, with `append` or `insert`, before you make a new one. Make a new
  note only when the user asks for one or nothing there fits, and then one,
  titled for what it holds, not several small ones.
- Do not move or size the user's notes unless they ask. A note you make is
  placed beside the one they use, and need not be moved; give it a `--size`
  when it holds a table or a long listing, and tell the user its title.

## Commands

A note is named by its title, or by its id when titles repeat
(`ynote notes` lists both). Markdown and code go in on standard input.

| Command | Does |
| --- | --- |
| `ynote notes` | Lists the notes, one per line: id, `shown`/`hidden`/`archived`, title, first line |
| `ynote read NOTE` | Prints a note as Markdown |
| `ynote find TEXT` | Prints every line that holds TEXT, any case: note id, title, line |
| `ynote new TITLE [PLACE]` | Makes a note holding the Markdown; prints its id. It opens 420 by 340, beside the note the user used last, and the next beside it |
| `ynote write NOTE` | Makes a note hold the Markdown, all of it |
| `ynote append NOTE` | Adds the Markdown at the end of a note |
| `ynote replace [--all] NOTE OLD NEW` | Makes text OLD, found once in the note's Markdown (with `--all`, everywhere), NEW |
| `ynote insert NOTE --after LINE` or `--before LINE` | Puts the Markdown after, or before, the one block of the note that starts with the line LINE, as `## Build` |
| `ynote code NOTE TITLE` | Makes the code of the code block titled TITLE the input |
| `ynote rename NOTE TITLE` | Gives a note a title |
| `ynote hide NOTE`, `ynote show NOTE` | Hides or shows a note |
| `ynote delete NOTE` | Asks the user, on the note, to delete it; prints `Deleted` when they press Delete, and fails when they do not |
| `ynote archive NOTE` | Puts a note in the archive, out of sight; `show` takes it out |
| `ynote current` | Prints the note the user used last, and what is selected in it, or the line the caret is in: what "this note" and "this" mean |
| `ynote select NOTE TEXT [--to TEXT] [--nth N]` | Points at TEXT in a note on screen: lit in blue, scrolled to, and selected up to the end of `--to` when given. The note does not take the focus. TEXT is as the note shows it, without Markdown marks, within one line; `--nth` chooses one of several places |
| `ynote select NOTE --clear` | Stops pointing |
| `ynote info NOTE` | Prints how a note is: state, pinned, collapsed, color, text size, place and size, and the work area of its screen |
| `ynote set NOTE ...` | Sets how a note looks: `--pin` or `--unpin`, `--collapse` or `--expand` (to its title bar), `--color` (yellow, orange, pink, purple, blue, green, gray), `--font-size` (8 to 32), and PLACE |

PLACE, for `new` and `set`, is where a note is and how large, in pixels of the
screen's work area, which `ynote info` prints: `--size WIDTH HEIGHT` (at
least 180 by 120), `--at X Y` (its top left), `--beside NOTE` (next to
another note on screen), or `--snap` with `left`, `right`, `top-left`,
`top-right`, `bottom-left`, or `bottom-right` (a column or a corner, as the
user's Alt and the arrows). A note is kept wholly on screen.

Pass Markdown with a quoted heredoc, so the shell leaves it as it is:

````bash
ynote append "Build notes" <<'EOF'
```bash title="Build" collapsed
make -j8 && make test
```
EOF
````

## Editing

- When the user says "this note" or "this", run `ynote current`: it is the
  note they used last, and what they have selected in it, or the line
  their caret is in.
- Read the note first, and change it in the smallest way that does it:
  `code` for a code block with a title, `replace` for a piece of text,
  `insert` to add under a heading or between lines, `append` to add at
  the end. `insert` goes between the blocks of a note, a line being a
  block, a list or a quote one block as a whole: between a list's items,
  or the lines of a quote, in an expand or a table cell, use `replace`,
  making the item `- a` into `- a` and `- new`. `write` replaces the whole note: keep everything the
  user did not ask to change, as read.
- `replace` takes the text as `ynote read` prints it, Markdown and
  backslashes included, and it must be there exactly once: give more of it
  when it is not.
- When a command says the note changed, read it again and redo the change.
- When it says the note holds what its Markdown does not keep, `replace`
  and `write` cannot change it without losing that: use `code` or
  `append`, or tell the user what to change by hand.

## The Markdown

What `ynote read` prints, written back, gives the same note:

- Each line is a line of the note, and an empty line an empty one, but for
  the one Markdown needs after a table or an expand, and before a table or
  a divider.
- Headings, **bold**, `inline code`, links, bullet, numbered, and checklist
  items (`- [ ]`, `- [x]`), quotes, dividers (`---`), and tables.
- A line break inside a line (Shift+Enter) is two spaces at the end of the
  line, or a backslash alone on a line that would be empty, and the line
  under it goes on in the same line of the note: `first  ` then `second`
  is one line of the note, `first` then `second` are two.
- A list item or a quote holds more lines and blocks, code blocks and lists
  too, indented under the item's text or behind `>`. A table cell's lines
  are joined by `<br>`.
- A code block's fence holds its language, its title, whether it is
  collapsed, and whether Run uses no terminal:
  ```` ```bash title="Build" collapsed no-terminal ````.
- An expand is `<details open>` (open) or `<details>` (folded), with its
  title in `<summary>`, and a blank line after the summary and before
  `</details>`.
- An image is `![name](path)`: reading gives the path of its file, which
  you can open to see it; writing takes any image file's path, and Ynote
  keeps a copy.
- A link to a file or folder is `[name](path)` to it, written as an absolute
  path or a `file://` address. An address alone becomes a link.
- Text that would read as Markdown has a backslash before it, as `\*` or
  `\#`, and so does an address that is not a link: `https\://`.
