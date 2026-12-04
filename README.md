# Ynote

Sticky notes for engineers on Linux: the commands, code, and checklists you
reach for every day, in small notes beside your editor, to copy or run in
your terminal with a click. Edited as in Confluence, copied out as Markdown.

**[Download the .deb](https://github.com/vacu9708/ynote/releases/latest)**
for Ubuntu 22.04 or later, or Debian 12. I use it at work and at home, on
Ubuntu 22.04 and 26.04, and every change is tested on both, under X11 and
Wayland. Debian 12 passes the same tests, but I don't use it myself.

![Ynote at work: beside a note of camera bring-up commands, a table, an expand, a quote, and links to a folder and a file, a note is written from the start, its heading, checklist, inline code, bold text, link, table, and code block typed as Markdown, and a screenshot pasted; Run opens a terminal with a code block's commands, and one command, picked with a double click, is copied and pasted there; the code block collapses to a title and opens again; an expand opens and folds; a hidden note is found from another note and shows again; and a note collapses to its title bar](assets/ynote-demo.gif)

- **Commands a click away**, in colors: copy a code block, or one command by
  double-clicking its line, or run it in your terminal, or in the background
  with a Stop button for when it hangs; a block you run but never read
  collapses to its title
- **Everything a note needs:** tables whose cells hold lists and code,
  expands (sections that fold away), checklists and numbered steps, headings,
  links, emoji, pasted images, and links to files and folders, which you drop
  in from your file manager and open with a click

![Three Ynote notes: a pinned yellow note debugging a camera that sends no frames over a GMSL2 link, with a heading, a titled code block of shell commands in colors with one command selected and its Run and Copy buttons, a kernel log screenshot, bullets with an emoji, inline code, and numbered fix steps; a green note with a table of camera sensors being brought up, an open expand holding a checklist, a folded expand, a quote, links to a folder and a file, and a code block collapsed to its title with Run and Copy; and a blue to-do list with a link](assets/ynote-screenshot.png)

- **Type `/` to insert anything**, an emoji by its name too, or type Markdown
  such as `**bold**` or `- ` and it turns into formatting, which Ctrl+Z
  gives back as typed
- **Find in every note**, hidden and archived ones too, plain or as a regular
  expression: hidden notes stay out of the way until you need them, as
  runbooks do, and Ctrl+O lists them with a field that finds them by title;
  old ones rest in an archive
- **Markdown in and out:** copy a note to other apps as Markdown (a code
  block alone as plain code), or export every note as a Markdown file;
  pasted Markdown becomes formatted text
- **Claude Code works in your notes** when you ask it: puts the command it
  just ran into a note, changes a code block where it is, or looks something
  up, through the `ynote` command; it can point at a line, draw a diagram,
  and wait for your reply in a box below the note's text, to explain
  something step by step
- **Seven colors, see-through, pinned on top, or collapsed** to the title bar
- **Arrange from the keyboard:** snap notes into half-screen columns with
  <kbd>Alt</kbd> and the arrows, and switch between them with
  <kbd>Alt</kbd> and the wheel
- **Local:** notes save as you type, in `~/.config/ynote/`, and start at
  login

![Top: find with All notes on, listing matches for reset in this note, in two hidden notes, and in an archived one, and a note beside the Markdown it copies as. Bottom: the / menu open in a note, a note collapsed to its title bar, and a see-through note over a terminal](assets/ynote-features.png)

## Install

Download `ynote_<version>.deb` from the
[latest release](https://github.com/vacu9708/ynote/releases/latest), then:

```bash
sudo apt install ./ynote_*.deb   # keep the ./
```

Run `ynote` or open it from the app grid, and press <kbd>F1</kbd> in a note
for the keyboard shortcuts.

The package teaches Claude Code the `ynote` command, for every user of the
machine. To teach it by hand, run `ynote install-claude-skill`: it puts the
skill in your own `~/.claude/skills/`.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) and
[ARCHITECTURE.md](ARCHITECTURE.md).

## License

MIT © Youngsik Yang, see [LICENSE](LICENSE). The fonts in [ynote/fonts](ynote/fonts) are
under the licences that come with them: the SIL Open Font License, and the
Ubuntu Font Licence.
