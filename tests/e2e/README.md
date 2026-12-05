# End-to-end tests

Ynote is tested the way a person uses it: the installed `.deb` in a Docker
container with a GNOME desktop, driven by real mouse and key input, and
checked from outside the app. This finds what only shows in a real window:
a menu cut off by the window's edge, a paste that loses its format, focus
that goes to the wrong window. The behaviors covered are in
[BEHAVIORS.md](BEHAVIORS.md).

![pytest calls GNOME's RemoteDesktop API, which gives Ynote mouse and keyboard input. pytest reads the result through AT-SPI, screenshots, and files, and asserts it is what is expected. All of it runs in an Ubuntu Docker container where ynote.deb is installed.](diagrams/overview.png)

- **Setup:** the real `.deb` is installed in an Ubuntu container that runs
  GNOME's window manager, mutter, headless.
- **Input:** mouse and keys go through mutter's RemoteDesktop API, so Ynote
  receives them as from real hardware.
- **Checks:** results are read through AT-SPI, the accessibility interface
  screen readers use, and through the clipboard, the saved files, and
  screenshots.

## Where each part runs

![The host builds the .deb and starts several Docker containers. Each one holds a desktop (mutter, Xwayland, D-Bus with AT-SPI, ibus), Ynote installed from the .deb, and pytest with its share of the tests.](diagrams/where.svg)

- `run.sh` builds the `.deb` and shares the tests among containers that run
  at once.
- `in_container.sh` installs the `.deb` with `dpkg -i`, as a user would,
  once per container, then starts the desktop: mutter with Xwayland, a D-Bus
  session with the accessibility bus, and ibus with its Hangul engine.
- Every test starts a new Ynote with a new, empty `HOME` and quits it at
  the end.

## Tools

| Need | Tool |
| --- | --- |
| Mouse and keys | mutter's `org.gnome.Mutter.RemoteDesktop` D-Bus API |
| A character with no key, as `→` | XTEST through `python-xlib`, on a spare key code |
| Korean typing | ibus with `ibus-hangul` |
| Text, caret, selection, focus, formats, windows, menus, buttons | AT-SPI (`gi.repository.Atspi`) |
| Waiting for the app | the AT-SPI event listener, `quiet()`, until the events stop |
| What was saved | `notes.json` in the test's `HOME` |
| What was copied | the clipboard, through GTK |
| What is on screen | each window's pixels, read from X |
| Running it all | pytest, with a hook that hands each container its share of the tests |

## One test from start to finish

*Ctrl+B bolds a selection*, from `test_text.py`.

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
    Note over T,A: quiet() waits until the events stop
    loop until the saved note matches, or time runs out
        Note over T,F: Ynote saves shortly after the last edit
        T->>F: read request
        F->>T: the note's blocks
    end
    Note over T: expects paragraph with ab in bold
    T->>Y: SIGTERM, to save and quit
```

## Run

```bash
tests/e2e/run.sh all                                    # Ubuntu 26.04 and 22.04
tests/e2e/run.sh 26.04 tests/e2e/test_tables.py -k L21  # one file or test
tests/e2e/run.sh debian-12                              # Debian 12, not in all
E2E_WM=openbox tests/e2e/run.sh                         # openbox and Xvfb, not mutter
```

They need Docker and the test images, built once and again when the
`Dockerfile` changes:

```bash
docker build --build-arg BASE=ubuntu:26.04 -t ynote-e2e:26.04 tests/e2e
docker build --build-arg BASE=ubuntu:22.04 -t ynote-e2e:22.04 tests/e2e
docker build --build-arg BASE=debian:12 -t ynote-e2e:debian-12 tests/e2e
```

- The tests are shared among containers that run at once: at most one per
  processor (`JOBS`), and as many as keep six tests in each (`PER_SHARD`).
- A failed test leaves a screenshot and the app's log in `tests/e2e/out/`,
  which the next run moves to `tests/e2e/out.failed/`.

## Write a test

- **One test per behavior,** named after its entry in
  [BEHAVIORS.md](BEHAVIORS.md). Unit tests under `tests/` are for logic that
  needs no window, as the Markdown conversion.
- **It starts from what a user can make:** it types, clicks, and pastes its
  starting content. Only what a user cannot type, as notes of an old format,
  files on disk, or broken data, is written into `notes.json`.
- **See it fail:** after a test for a fixed bug, put the bug back and watch
  the test fail.
- **Test where edge cases hide:** editing, the cursor and selections,
  formats, tables, expands, the clipboard, wrapping.
- **To look at the real window,** render it under
  `xvfb-run -a dbus-run-session -- python3 …` with a throwaway `HOME`, never
  `~/.config/ynote`. Capture it by cropping the screen
  (`Gdk.pixbuf_get_from_window` on the root window), not from a window's own
  surface, which aborts inside cairo since a libxrender1 update.

### Which behaviors get a test

Every behavior in [BEHAVIORS.md](BEHAVIORS.md), once: a behavior another test
already proves gets no second one, and code shared by two behaviors does not
make them one. One is left out only when its test returns less than it
costs:

| Reason | What it means |
| --- | --- |
| The test costs too much | Its writing and keeping: run time on every image, flakiness, and any new setup, as hardware or a new kind of tool |
| The behavior matters too little | Its test would return little, whatever it costs |

A behavior left out stays in the *Left out of the tests* list at the end of
BEHAVIORS.md, with why, and gets its test with the fix if it breaks.
