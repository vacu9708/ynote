---
name: ynote
description: Work in the user's Ynote sticky notes with the `ynote` command, when they mention Ynote or their notes, or ask to look something up in them or put something into them, such as a command, a summary, a table, or an image; also to read what they have selected, insert under a heading, pin, color, place, collapse, hide, archive, or delete a note; and to explain something step by step in a note, with diagrams, pointing at lines, and waiting for the user's reply there.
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
| Code block | a fence with `title="..."`, `collapsed`, `no-terminal` | A command the user runs there with a click, in their terminal, or in the background with a Stop button; copies a command with a double click on its line |
| Image | `![name](path)` | Ynote keeps a copy of the file |
| File or folder link | `[name](/absolute/path)` | A click opens it |
| Link to another note | `[[Note Name]]` | The note's title; a click shows that note |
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

Where to put them: run `ynote screens` once. The user may have several
monitors, and what they are doing is on one of them, the one the note they
last used is on (`ynote info`). Put the figure note on the screen beside it
if there is one (`--screen N --snap right`, or left on the other side), and
the explanation next to it; with one screen, the figure on one half and the
explanation on the other (`--snap left`, `--snap right`). Do not cover the
window the user works in: the terminal you are run from is theirs. Pin the
figure note (`ynote set NOTE --pin`) so that clicking the terminal does not
hide it.

Keep the screen tidy, as the user sees every note you make:

- Look at `ynote notes` first and put what you have to say in a note that is
  there, with `append` or `insert`, before you make a new one. Make a new
  note only when the user asks for one or nothing there fits, and then one,
  titled for what it holds, not several small ones.
- Do not move or size the user's notes unless they ask. A note you make is
  placed beside the one they use, and need not be moved; give it a `--size`
  when it holds a table or a long listing, and tell the user its title.

## Explaining step by step

A note is a page you can work on while the user reads it, which a terminal
is not. To explain something, such as what some code does, build the
explanation in a note one step at a time, and let the user answer in it:

1. Make the note, sized for what it will hold, and write the first step:
   what it is, links to the files (`[main.cpp](/path/to/main.cpp)`), a code
   block of the part that matters.
2. A diagram says more than words for structure and flow: write an SVG file
   and put it in as an image, `![Call flow](/path/to/flow.svg)`. Draw it for
   the note's paper, dark text on light shapes, and size the note to it
   (`ynote set NOTE --size`, or `--snap` for half the screen). One note
   holds all the figures; keep it, and replace the figure in it as the steps
   go on, the part being explained drawn in a strong color, so it stays in
   view while the explanation scrolls. Do not make a note for each figure.
3. Point at what the user should look at (`ynote select`).
4. `ynote wait NOTE --ask "..." --choices "Got it" "Again, slowly"` with a
   short question, run in the background so the conversation stays free; the
   user may answer there or in the terminal. It waits as long as it takes,
   so the user is not hurried; to stop waiting, stop the command and the
   box goes. The box shows the moment it is run: write the whole step into
   the note, and point at it, first, as the user would otherwise face a
   question about an empty note. The reply box shows below the text with a
   button for each choice, for the quick answers, and goes once it is sent.
   Do not put such answers in the note as boxes: a box ticked there is the
   note's own and sends nothing.
5. Read what comes back: the choice they pressed, a reply, what the user selected, the lines they
   wrote into the note and after which line. Something selected with
   nothing written is unclear: ask what they want of it. Then add the next
   step with `ynote append` or `insert`, scroll to it with `select`, and
   wait again.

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
| `ynote delete NOTE` | Deletes the note for good; prints `Deleted` |
| `ynote archive NOTE` | Puts a note in the archive, out of sight; `show` takes it out |
| `ynote current` | Prints what the user has selected, with the note it is in (the one used last that has a selection), or else the note they used last and the line its caret is in: what "this note" and "this" mean |
| `ynote select NOTE TEXT [--to TEXT] [--nth N]` | Points at TEXT in a note on screen: lit in blue, scrolled to, and selected up to the end of `--to` when given. The note does not take the focus. TEXT is as the note shows it, without Markdown marks, within one line; `--nth` chooses one of several places |
| `ynote select NOTE --clear` | Stops pointing |
| `ynote wait NOTE [--ask TEXT] [--choices WORD ...] [--timeout SECONDS]` | Waits for the user's reply in a note on screen: a box below its text, under TEXT, takes what they write, and Enter sends it; each WORD (up to 6, 40 characters each) is a button that sends at once, with what is written. Reply box, text, and buttons go once sent: none stays in the note. Prints `chose:` and the word pressed, `reply:` and what they wrote, `selected:` and what they had selected in the note, then each change they made to it (`added after the line ...:`, `changed:`, `ticked:`, `cleared:`, `removed:`). Waits as long as it takes: no time limit unless `--timeout` gives one, so the user may take their time on a hard step. It fails when they hide or delete the note, or when the time is up; stopping the command (as with Ctrl+C) ends the wait and takes the box away |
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

- When the user says "this note" or "this", run `ynote current`: it is what
  they have selected, in whichever note it is (the one they used last that
  has a selection), or else the line their caret is in, in the note they
  used last.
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
- A link to another note is `[[Title]]`, the title of a note there, in any
  case; a click shows that note, even a hidden one. A title several notes
  share is refused: link to one of them as `[text](ynote://note/ID)`, its id
  from `ynote notes`, as reading gives a link whose text is not the title.
- Text that would read as Markdown has a backslash before it, as `\*` or
  `\#`, and so does an address that is not a link: `https\://`.
