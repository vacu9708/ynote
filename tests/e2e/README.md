# How the end-to-end tests work

Every test installs the real package and uses Ynote the way a person does:
the pointer moves, the mouse clicks, and keys are pressed on GNOME's own
window manager. It then reads back what Ynote shows and saves, always from
outside the app. No test imports Ynote's code, so the same tests would hold
for any toolkit Ynote were written in. There are 673 tests, each run on
Ubuntu 26.04 and 22.04. How to run them is in
[CONTRIBUTING.md](../../CONTRIBUTING.md#test), and the behaviors they cover
are listed in [BEHAVIORS.md](BEHAVIORS.md).

## Where each part runs

![The host builds the .deb and starts several Docker containers. Each one holds a virtual desktop (mutter, Xwayland, D-Bus with AT-SPI, ibus), Ynote installed from the .deb, and pytest with its share of the tests.](diagrams/where.svg)

- `run.sh` builds the `.deb`, then shares the tests out evenly among
  containers that run at the same time, at most one per processor. On a
  16-thread PC each release gets 8 containers, and each container's share
  takes about four minutes.
- `in_container.sh` installs the `.deb` with `dpkg -i`, as a user would.
  It then starts the desktop: mutter headless with Xwayland, a D-Bus
  session with the accessibility bus, and ibus with its Hangul engine.
- Every test starts Ynote with a new, empty `HOME`, so no test sees
  another's notes or settings.

## How a test drives Ynote and reads it back

![pytest sends pointer and key input through mutter's RemoteDesktop API to Xwayland and on to Ynote. It reads back through the AT-SPI accessibility bus, the clipboard, the saved notes.json, and window pixels from Xwayland.](diagrams/drive.svg)

| Need | Tool | Why this one |
| --- | --- | --- |
| Mouse and keys | mutter's `org.gnome.Mutter.RemoteDesktop` D-Bus API, the one GNOME's remote desktop uses | The input enters at the window manager, as from a real mouse and keyboard, so a click focuses and raises a window as on Ubuntu's desktop. XTEST input, injected inside Xwayland, does not. |
| A character the keyboard has no key for | XTEST through `python-xlib`, on a spare key code mapped to that character | It types any character, such as `→`. |
| Korean typing | ibus with `ibus-hangul`, and the Hangul key | Korean is composed in a real input method, as on a Korean desktop. |
| Text, caret, selection, focus, formats, windows, menus, buttons | AT-SPI (`gi.repository.Atspi`) | WebKitGTK exposes the page's editor through the accessibility tree, as it does to a screen reader. The tree also gives each character's position on screen, so a test can click exactly between two letters. |
| Waiting for the app | the AT-SPI event listener, `quiet()` | After each piece of input, the test waits until Ynote's accessibility events stop for 60 ms. Tests wait for what the app does, not for fixed sleeps. |
| What was saved | the `notes.json` file in the test's `HOME` | It shows what a note holds once saved: blocks, marks, nesting. |
| What was copied | the clipboard, through GTK | Copy, cut, and paste go through the clipboard of the real desktop. |
| What is on screen | each window's pixels, read from X and drawn in stacking order | A failed test leaves a screenshot. |
| Running it all | pytest, with a hook that hands each container its share | Each container runs a plain pytest session. |

## One test from start to finish

This is the first case of `test_text.py`, *Ctrl+B bolds a selection*.

```mermaid
%%{init: {'theme': 'base', 'themeVariables': {'actorBkg': '#FFFFFF', 'actorBorder': '#4A5568', 'actorTextColor': '#1A202C', 'actorLineColor': '#64748B', 'signalColor': '#1A202C', 'signalTextColor': '#1A202C', 'noteBkgColor': '#FFF4D6', 'noteBorderColor': '#B7791F', 'noteTextColor': '#1A202C', 'labelBoxBkgColor': '#E2E8F0', 'labelBoxBorderColor': '#4A5568', 'labelTextColor': '#1A202C', 'loopTextColor': '#1A202C'}}}%%
sequenceDiagram
    box rgb(255, 255, 255)
    participant T as pytest test
    participant M as mutter
    participant Y as Ynote
    participant A as AT-SPI
    participant F as notes.json
    end
    Note over T,F: Start Ynote fresh, give it real input, wait until it settles, then check what it saved
    T->>F: a note with the line ab
    T->>Y: start, with a new HOME
    Y->>A: window shown
    A->>T: a Ynote window
    T->>A: request for the editor's box on screen
    A->>T: x, y, width, height
    T->>M: pointer move and click at the text's start
    M->>Y: click, the window gets focus
    T->>M: End, Shift+Home, Ctrl+B
    M->>Y: key presses
    Y->>A: caret, selection, and format changes
    Note over T,A: quiet() waits until no event has come for 60 ms
    loop until the save matches or 5 s pass
        Note over T,F: Ynote saves 600 ms after the last edit
        T->>F: read request
        F->>T: the note's blocks
    end
    Note over T: expects paragraph with ab in bold
    T->>Y: SIGTERM, to save and quit
```

The test is one row of a table of cases: the text the note starts with, the
input, and the blocks it must save.

```python
'E1 Ctrl+B bolds a selection': (
    ('ab',), {}, ['^shift+home', '^ctrl+b'], P("'ab'[strong]")),
```

The cases of this file start from a note written into `notes.json`, in an
old format that Ynote converts as it opens. New tests make their starting
content by input instead, typing, clicking, or pasting it, so they start
only from states the app can reach.

## Why it is built this way

| Choice | Reason |
| --- | --- |
| The real package, not a checkout | A test also catches a file left out of the `.deb`. |
| A real window manager, not a bare X server | Focus between windows, raising, and moving windows behave differently without one. These are bugs a user sees. |
| Reading from outside the app | A test checks what a user can see and keep: text on screen, the clipboard, the saved file. Unit tests with fake windows once passed while about ten real bugs were there. |
| Not a browser driver such as Playwright | Each note is a WebKitGTK view inside a GTK window, not a browser tab. Window focus, stacking, the tray menu, the input method, and the clipboard all live outside the page. |
| Two Ubuntu releases | They carry different GTK, WebKitGTK, and mutter versions: 22.04 has mutter 42. |
| A test is seen to fail | After a bug is fixed, the bug is put back to check that its test fails. |
