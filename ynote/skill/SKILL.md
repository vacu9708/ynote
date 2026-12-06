---
name: ynote
description: Work in the user's Ynote sticky notes with the `ynote` command, when they mention Ynote or their notes, or ask to look something up in them or put something into them, such as a command, a summary, a table, or an image; also to read what they have selected, insert under a heading, pin, color, place, collapse, hide, archive, or delete a note; and to ask the user something in a note and wait for their reply there.
allowed-tools: Bash(ynote:*)
---

# Ynote notes

Ynote is the user's sticky-notes app. The `ynote` command reads and changes
the notes of the Ynote that is running. Every change shows in the open note
at once, and the user can undo it there with Ctrl+Z.

Touch the notes only for what the user asked. To take a note out of sight,
hide it or archive it. `ynote delete` deletes a note for good, with its
text and images, and nothing brings it back: use it only on a note the user
asked you to delete, or one you made in this work that is no longer needed
and the user has not used. When it is not certain which note, or whether the
user wants it gone, archive it instead and ask.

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
| Code block | a fence with a language, `title="..."`, `collapsed`, `no-terminal` | A command the user runs there with a click, in their terminal, or in the background with a Stop button; copies a command with a double click on its line |
| Image | `![name](path)` | Ynote keeps a copy of the file. A diagram is an SVG file put in this way, drawn dark on light shapes for the note's paper; size the note to it with `ynote set NOTE --size`, or `--snap` for half the screen |
| File or folder link | `[name](/absolute/path)` | A click opens it |
| Link to another note | `[[Note Name]]` | The note's title; a click shows that note |
| Emoji, date | the character itself | |

Three things the `ynote` command cannot do, so they are the user's own:
setting a note's opacity, finding in every note (Ctrl+F), and pressing Run
on a code block.

`ynote select` lights a place in a note and scrolls there, to show the user
where you mean. `--clear` takes it away, and it goes by itself when the
user selects or edits something else. What you pointed at is what
`ynote current` reads back once the user uses that note.

The user may have several monitors (`ynote screens` lists them). What they
are doing is on one of them, the one the note they last used is on
(`ynote info`). The terminal you are run from is the user's window. A
pinned note (`ynote set NOTE --pin`) stays in view when the user clicks
the terminal.

Do not move or size the user's own notes unless they ask.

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
| `ynote replace [--all] NOTE OLD NEW` | Makes text OLD, found once in the note's Markdown (with `--all`, everywhere), NEW. Where the same text appears in several places, a longer OLD that includes the words next to the one you want matches only that place |
| `ynote insert NOTE --after LINE` or `--before LINE` | Puts the Markdown after, or before, the one block of the note that starts with the line LINE, as `## Build` |
| `ynote code NOTE TITLE` | Makes the code of the code block titled TITLE the input |
| `ynote rename NOTE TITLE` | Gives a note a title |
| `ynote hide NOTE`, `ynote show NOTE` | Hides or shows a note |
| `ynote delete NOTE` | Deletes the note for good; prints `Deleted` |
| `ynote archive NOTE` | Puts a note in the archive, out of sight; `show` takes it out |
| `ynote current` | Prints what the user has selected, with the note it is in (the one used last that has a selection), or else the note they used last and the line its caret is in: what "this note" and "this" mean |
| `ynote select NOTE TEXT [--to TEXT] [--nth N]` | Points at TEXT in a note on screen: lit in blue, scrolled to, and selected up to the end of `--to` when given. The note does not take the focus. TEXT is as the note shows it, without Markdown marks, within one line; `--nth` chooses one of several places |
| `ynote select NOTE --clear` | Stops pointing |
| `ynote wait NOTE [--ask TEXT] [--choices WORD ...] [--timeout SECONDS]` | Waits for the user's reply in a note on screen, and prints it. It is for when their answer decides what you do next, as to ask whether a step was clear, to offer choices, to take their correction of what you wrote, and so on. A box below the note's text, under TEXT, takes what they write, and Enter sends it; each WORD (up to 6, 40 characters each) is a button that sends at once, as `--choices "Got it" "Again, slowly"`. The box shows the moment it is run. Reply box, text, and buttons go once sent. Prints `chose:` and the word pressed, `reply:` and what they wrote, `selected:` and what they had selected in the note, then each change they made to it (`added after the line ...:`, `changed:`, `ticked:`, `cleared:`, `removed:`); something selected with nothing written is unclear, so ask what they want of it. It waits as long as it takes, with no time limit unless `--timeout` gives one, so run it in the background to keep the conversation free. The user may answer in the note or in the terminal. It fails when they hide or delete the note, or when the time is up; stopping the command (as with Ctrl+C) ends the wait and takes the box away |
| `ynote screens` | Lists the user's monitors, left to right: number, work area `x y width height`, name, and `primary` |
| `ynote info NOTE` | Prints how a note is: state, pinned, collapsed, color, text size, place and size, the screen it is on, and that screen's work area |
| `ynote set NOTE ...` | Sets how a note looks: `--pin` or `--unpin`, `--collapse` or `--expand` (to its title bar), `--color` (yellow, orange, pink, purple, blue, green, gray), `--font-size` (8 to 32), and PLACE |

PLACE, for `new` and `set`, is where a note is and how large, in pixels:
`--size WIDTH HEIGHT` (at least 180 by 120), `--screen N` (on that monitor,
from `ynote screens`, centered there), `--at X Y` (its top left: from the
screen's top left with `--screen`, else on the whole desktop), `--beside NOTE`
(next to another note on screen), or `--snap` with `left`, `right`,
`top-left`, `top-right`, `bottom-left`, or `bottom-right` (a half-width column
or a corner of its screen, or of `--screen`; given again it stays there). A
note is kept wholly on screen.

Pass Markdown with a quoted heredoc, so the shell leaves it as it is:

````bash
ynote append "Build notes" <<'EOF'
```bash title="Build" collapsed
make -j8 && make test
```
EOF
````

## Editing

- `insert` goes between the blocks of a note, a line being a block, a list
  or a quote one block as a whole: between a list's items, or the lines of
  a quote, in an expand or a table cell, use `replace`, making the item
  `- a` into `- a` and `- new`. `write` replaces the whole note: keep
  everything the user did not ask to change, as read.
- `replace` takes the text as `ynote read` prints it, Markdown and
  backslashes included.
- When a command says the note changed, read it again and redo the change.
- When it says the note holds what its Markdown does not keep, `replace`
  and `write` cannot change it without losing that: use `code` or
  `append`, or tell the user what to change by hand.

## The Markdown

What `ynote read` prints, written back, gives the same note:

- Each line is a line of the note, and an empty line an empty one, but for
  the one Markdown needs after a table or an expand, and before a table or
  a divider.
- A line break inside a line (Shift+Enter) is two spaces at the end of the
  line, or a backslash alone on a line that would be empty, and the line
  under it goes on in the same line of the note: `first  ` then `second`
  is one line of the note, `first` then `second` are two.
- A list item or a quote holds more lines and blocks, code blocks and lists
  too, indented under the item's text or behind `>`.
- An expand is `<details open>` (open) or `<details>` (folded), with its
  title in `<summary>`, and a blank line after the summary and before
  `</details>`.
- Reading an image gives the path of its file, which you can open to see
  it; writing takes any image file's path.
- A file or folder link may be a `file://` address. An address alone
  becomes a link.
- A `[[Title]]` link matches the title in any case, and shows a hidden note
  too. A title several notes share is refused: link to one of them as
  `[text](ynote://note/ID)`, its id from `ynote notes`, as reading gives a
  link whose text is not the title.
- Text that would read as Markdown has a backslash before it, as `\*` or
  `\#`, and so does an address that is not a link: `https\://`.
