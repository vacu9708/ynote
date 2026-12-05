# Ynote

Sticky notes for engineers on Linux: the commands, code, and checklists you
reach for every day, in small notes beside your editor, to copy or run in
your terminal with a click. Edited as in Confluence, and Claude Code works
in them too.

**[Download the .deb](https://github.com/vacu9708/ynote/releases/latest)**
for Ubuntu 22.04 or later, or Debian 12. I use it at work and at home, on
Ubuntu 22.04 and 26.04, and every change is tested on both, under X11 and
Wayland. Debian 12 passes the same tests, but I don't use it myself.

![Ynote at work: a note written in Markdown, a code block run in a terminal, one command copied, a hidden note found, and Claude Code explaining in a note](assets/ynote-demo.gif)

## Claude Code works in your notes

Claude Code runs the `ynote` command on the running Ynote. Every change
shows at once, and Ctrl+Z takes it back.

![Claude Code's explanation in Ynote: a pinned note with a diagram, a note with the step, the line pointed at, and a reply box below](assets/ynote-claude.png)

- **Reads and edits:** finds a command you wrote, adds the one it just ran
  as a code block, changes one line where it is. "This note" is the one you
  used last, with what you selected in it.
- **Explains step by step:** writes a step, draws a diagram in a pinned note
  beside it, lights the line it means, and waits for your reply in a box
  below the text, as long as you take.
- **Your reply has context:** the text or image you selected and what you
  changed in the note go with it, and buttons answer quickly.
- **Keeps the screen tidy:** opens notes beside the one you use, on your
  monitor, and can pin, color, size, hide, and archive them.

## What a note does

- **Commands a click away:** copy a code block, or one command with a double
  click; run it in your terminal, or in the background with a Stop button;
  a block you ran collapses to its title
- **Everything a note needs:** tables, expands, checklists, numbered steps,
  headings, links, emoji, pasted images, and links to files and folders
- **Type `/` to insert anything**, or type Markdown such as `**bold**` and it
  turns into formatting
- **Find in every note,** hidden and archived ones too, plain or as a regular
  expression
- **Markdown in and out:** copy a note as Markdown, export every note, paste
  Markdown as formatted text
- **Seven colors, see-through, pinned on top, or collapsed** to the title bar
- **Arrange from the keyboard:** snap notes into columns with
  <kbd>Alt</kbd> and the arrows, switch with <kbd>Alt</kbd> and the wheel
- **Local:** notes save as you type, in `~/.config/ynote/`, and start at
  login

![Three Ynote notes: a pinned note with a code block, a screenshot, and numbered steps; a note with a table, expands, and links; a to-do list](assets/ynote-screenshot.png)

![Find in every note, a note beside its Markdown, the / menu, a collapsed note, and a see-through note](assets/ynote-features.png)

## Install

Download `ynote_<version>.deb` from the
[latest release](https://github.com/vacu9708/ynote/releases/latest), then:

```bash
sudo apt install ./ynote_*.deb   # keep the ./
```

Run `ynote` or open it from the app grid, and press <kbd>F1</kbd> in a note
for the keyboard shortcuts. The package also teaches Claude Code the `ynote`
command; to teach it by hand, run `ynote install-claude-skill`.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) and
[ARCHITECTURE.md](ARCHITECTURE.md).

## License

MIT © Youngsik Yang, see [LICENSE](LICENSE). The fonts in [ynote/fonts](ynote/fonts) are
under the licences that come with them: the SIL Open Font License, and the
Ubuntu Font Licence.
