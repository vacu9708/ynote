# Ynote

Sticky notes for engineers on Linux. Keep your everyday commands, code, and
checklists beside your editor, copy or run them with a click, and edit them
as in Confluence. Claude Code or Codex works in your notes too.

**[Download the .deb](https://github.com/vacu9708/ynote/releases/latest)**
for Ubuntu 22.04 or later, or Debian 12. I use it at work and at home.

![Ynote at work: a note written in Markdown, a code block run in a terminal, one command copied, a hidden note found, and Claude Code explaining in a note](assets/ynote-demo.gif)

## Claude Code or Codex works in your notes

Claude Code or Codex runs the `ynote` command on the running Ynote. Every
change shows at once, and Ctrl+Z takes it back.

![Claude Code's explanation in Ynote: a pinned note with a diagram, a note with the step, the line pointed at, and a reply box below](assets/ynote-claude.png)

- **Reads and edits:** finds a command you wrote, adds the one it just ran
  as a code block, changes one line where it is.
- **Explains step by step:** writes a step, draws a diagram in a pinned note
  beside it, lights the line it means, and waits for your reply below the
  text.
- **Your reply has context:** what you selected and changed in the note goes
  with it, and buttons answer quickly.
- **Keeps the screen tidy:** opens notes beside the one you use, and can
  pin, color, size, hide, and archive them.

## What a note does

- **Commands a click away:** copy a code block, or one command with a double
  click; run it in your terminal, or in the background with a Stop button;
  a block you ran collapses to its title
- **Everything a note needs:** tables, expands, checklists, numbered steps,
  headings, links, emoji, pasted images, and links to files, folders, and other
  notes
- **Type `/` to insert anything**, or type Markdown such as `**bold**` and it
  turns into formatting
- **Find in every note,** hidden and archived ones too, plain or as a regular
  expression
- **Markdown in and out:** copy a note as Markdown, export every note, paste
  Markdown as formatted text
- **Seven colors, see-through, pinned on top, or collapsed** to the title bar
- **Arrange from the keyboard:** snap notes into columns with
  <kbd>Alt</kbd> and the arrows, switch with <kbd>Alt</kbd> and the wheel
- **Local:** notes save as you type, in `~/.config/ynote/`, and Ynote starts
  at login

![Three Ynote notes: a pinned note with a code block, a screenshot, and numbered steps; a note with a table, expands, and links; a to-do list](assets/ynote-screenshot.png)

![Find in every note, a note beside its Markdown, the / menu, a collapsed note, and a see-through note](assets/ynote-features.png)

## Tested end to end

- **Real input:** over 700 tests drive the installed `.deb` with real mouse
  and keys through GNOME
- **Read back from outside:** results are read from the screen, the
  accessibility tree, and the saved files
- **Every change** is tested on Ubuntu 22.04 and 26.04, under X11 and
  Wayland; Debian 12 passes too. [How it works](tests/e2e/README.md)

![pytest drives Ynote through GNOME's RemoteDesktop API and checks the result through AT-SPI, screenshots, and files, all in an Ubuntu Docker container](tests/e2e/diagrams/overview.png)

## Install

With the `.deb` you downloaded:

```bash
sudo apt install ./ynote_*.deb   # keep the ./
```

- Open Ynote from the app grid, or run `ynote`; <kbd>F1</kbd> in a note lists
  the shortcuts
- The package installs a skill that teaches Claude Code and Codex the `ynote`
  command:
  - Claude Code reads it from `/etc/claude-code/.claude/skills/ynote`;
    `ynote install-claude-skill` puts it in your own folder,
    `~/.claude/skills/ynote`
  - Codex reads it from `/etc/codex/skills/ynote`;
    `ynote install-codex-skill` puts it in your own folder,
    `~/.agents/skills/ynote`
- On Windows 11 under WSLg it runs too, with a few limits: [WSL.md](WSL.md)

## Under the hood

[ARCHITECTURE.md](ARCHITECTURE.md) describes how the code is organized.

## License

MIT © Youngsik Yang, see [LICENSE](LICENSE). The fonts in [ynote/fonts](ynote/fonts) are
under the licences that come with them: the SIL Open Font License, and the
Ubuntu Font Licence.
