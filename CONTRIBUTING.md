# Contributing to Ynote

This page covers running Ynote from source, testing, and packaging, and the
rules a change follows. For how the code is organized, see
[ARCHITECTURE.md](ARCHITECTURE.md).

## Requirements

Ynote uses Python, GTK 3, PyGObject, and WebKitGTK. On Ubuntu/Debian:

```bash
sudo apt install python3 python3-gi gir1.2-gtk-3.0 gir1.2-webkit2-4.1 gir1.2-ayatanaappindicator3-0.1
```

- `gir1.2-webkit2-4.1` shows each note, a web page in a web view.
- `gir1.2-ayatanaappindicator3-0.1` draws the tray icon. Without it Ynote runs
  with no tray icon.

To run the tests, also install:

```bash
sudo apt install python3-pytest xvfb
```

## Run From Source

```bash
python3 ynote.py
```

Notes are read from and saved to `~/.config/ynote/`, the same place an
installed Ynote uses. Quit any running Ynote first: only one instance runs at
a time, so a second launch just brings the running one forward.

## The pages

Each note, its bars and its editor, is a web page in a web view (see
[ARCHITECTURE.md](ARCHITECTURE.md)). The pages' code is in `web/src/`,
bundled into `ynote/web/note.js` and `menu.js`, which are committed, so
building the package needs no Node.js. After changing `web/src/`, rebuild
the bundles:

```bash
(cd web && npm ci --no-bin-links)   # once
web/build.sh
```

`--no-bin-links` lets npm install on file systems without symbolic links.
`YNOTE_DEBUG=1` turns on WebKit's developer extras, the web inspector, and
logs what Alt+scroll does. The emoji the picker offers are made from the
`unicode-emoji-json` package by `node web/make-emoji.mjs`.

## Test

Run the checks a change can reach before committing it:

| What changed | Run |
| --- | --- |
| What the package ships (`ynote.py`, `ynote/`, `web/`, `packaging/`, `icon.png`), or what the end-to-end tests run on (`tests/e2e/` apart from its `test_*.py`, `build-deb.sh`) | `./test.sh`, then `tests/e2e/run.sh all` |
| End-to-end tests (`tests/e2e/test_*.py`) | `tests/e2e/run.sh all tests/e2e/test_x.py` |
| Unit tests (`tests/test_*.py`, `tests/conftest.py`) | `./test.sh` |
| Docs, README, pictures | nothing: no test reads them and none is in the package |

A check that passed on the same code still holds, so a version bump, or a
commit of what was just checked, needs only the package rebuilt.

`./test.sh` runs, in order:

1. A Python syntax check.
2. The unit tests. To run only these, use `python3 -m pytest`; plain
   `pytest` cannot import the `ynote` package.
3. A headless smoke test, `tests/smoke_launch.py`, which launches the real app
   and fails on any Python error. It is skipped without `xvfb-run`.
4. The Debian package build.

The end-to-end tests keep what works working. A behavior is tried once in the
real app, by hand, while it is built; its test then proves it again after
every change that could break it, on Ubuntu 26.04 and 22.04, which no one can
do by hand across hundreds of behaviors. They catch what unit tests cannot:
what only shows in a real window, with a window manager, real input, and the
clipboard, such as a menu cut off by the window's edge, a paste that loses its
format, or focus that goes to the wrong window. They do not replace trying a
change yourself, and a GPU or driver problem of a real desktop is beyond them.

```bash
tests/e2e/run.sh all
```

They build the package, install it in Ubuntu 26.04 and 22.04 containers with
a virtual desktop, and drive it with real mouse and key input, reading what it
shows through its accessibility tree, the clipboard, the screen, and its
files. The desktop is Ubuntu's window manager, GNOME's mutter, run headless
with Xwayland, given input as GNOME's remote desktop gives it;
`E2E_WM=openbox` runs them on openbox and Xvfb instead. The tests chosen are
shared among containers that run at once, one per processor at most (`JOBS`),
and as many as keep six in each, so a few, as those of a test file or `-k`,
run in one. They need Docker and the test images,
built once (again after the Dockerfile changes):

```bash
docker build --build-arg BASE=ubuntu:26.04 -t ynote-e2e:26.04 tests/e2e
docker build --build-arg BASE=ubuntu:22.04 -t ynote-e2e:22.04 tests/e2e
```

Debian 12 is tested now and then, not in `all`, after a change that may
part from it: `tests/e2e/run.sh debian-12`, on an image built from
`BASE=debian:12` as `ynote-e2e:debian-12`.

To test what a feature does, add an end-to-end test under `tests/e2e/`, one
per behavior, named after its entry in
[tests/e2e/BEHAVIORS.md](tests/e2e/BEHAVIORS.md). Unit tests under `tests/`
are for logic that needs no window, such as the Markdown conversion. A failed
end-to-end test leaves a screenshot and the app's log in `tests/e2e/out/`, kept
in `tests/e2e/out.failed/` by the next run.

- **Every behavior is proven in the real app.** Each change gets an
  end-to-end test of what it does, normal cases and small edge cases alike,
  not a unit test of internals: unit tests with fake windows passed while
  about ten real bugs were there. Only in the containers, with a window
  manager, is a test meaningful: without one, focus between windows behaves
  otherwise.
- **A test is seen to fail.** After writing a test for a fixed bug, put the
  bug back and see the test fail: several tests passed without testing
  anything until checked so.
- **A test starts from what a user can make.** It types, clicks, and pastes
  the content it starts from, as a user does, and does not write it into
  `notes.json`: only what a user cannot type does, as notes of an old
  format, files on disk, or broken data. A state written by hand can be one
  the app never reaches.
- **Test where edge cases hide**, down to the small details: editing, the
  cursor and selections, formats, tables, expands, the clipboard, wrapping.
- **A behavior gets a test when it pays.** Every expected behavior is
  listed in `tests/e2e/BEHAVIORS.md`, and gets a test unless the test costs
  more than it gives. The cost is the test's writing and its keeping: run
  time on every image, flakiness, and any new setup it needs, as hardware or
  a new kind of tool; a tool the tests already have makes it cheap. What it
  gives is the chance it breaks times the harm: a cheap test of a feature
  that matters little is still worth it, a costly one of an important
  feature may not be. A behavior is left untested when:
  - it cannot be made in the containers;
  - it has one path, no state it depends on, and every step after its
    trigger is proven by another test: such a test would only repeat the
    code; or
  - the maintainer judges the cost above the gain. The cost changes, as a
    tool is added, so look again then.

  Leaving a behavior out is not written in `BEHAVIORS.md`, which lists the
  expected behaviors only. If a behavior left out breaks, the fix adds its
  test.
- **A test earns its keep.** Take out a test that repeats another (the same
  input, the same thing checked), that passes with the code it is for taken
  out, that starts from a state a user cannot make, or that checks the
  implementation, as a class name or a call, and not what the user sees.
- **When what should happen is unclear**, look at what Confluence does, and
  other editors people know, then do what works best for the person
  writing.

To look at the real window yourself, render it under
`xvfb-run -a dbus-run-session -- python3 …`, with a throwaway `HOME`, never
your own `~/.config/ynote`. Capture it by cropping the screen
(`Gdk.pixbuf_get_from_window` on the root window), never from a window's own
surface: that aborts inside cairo since a libxrender1 update.

## Package

Build a Debian package into `dist/`:

```bash
./build-deb.sh
```

The package metadata lives in `packaging/debian/`, and the desktop launcher is
defined in `packaging/ynote.desktop`. Keep the dependency list in
`packaging/debian/control` and the Requirements section above in sync.

The package version comes from `__version__` in `ynote/__init__.py`, which is
also what Help (F1) and `ynote --version` show.

## Rules of the code

- Markdown shown in a menu or tooltip must also work when typed.
- Icons are drawn with 2px strokes (`web/src/icons.js`), to stand beside the
  bold labels.
- Every command keeps the cursor in view (`scrollIntoView()` on its
  transaction).
- The goal is the best editing experience. Confluence is the first
  reference, not a rule: where it surprises or loses work, do better.
- Code, comments, docs, commit messages, and test data are in English, but
  for Korean text that tests how Korean is handled.

## Docs

- **README.md is taken in at a glance:** what Ynote is, a short list of
  features and the pictures, then install. Say each thing once; fold a new
  feature into an existing line rather than adding a bullet; leave out what
  the UI shows (menus, tooltips) and what the keyboard shortcuts list. The
  one hidden thing it keeps is the way to them: F1.
- **The project page,** `docs/index.html`, says what README.md says: change
  both together. It shows the README's pictures from `main`.
- **The keyboard shortcuts** in Help (F1, `menus.helpPage()`) are made
  from the actions (`web/src/actions.js`): every action with keys or Markdown.
- Update ARCHITECTURE.md when a mechanism changes.

## Commits

- Commit each feature, or each step of a large one, as soon as it is done
  and its checks pass, so every commit builds and passes the tests on its
  own. A fix to a feature not yet merged goes into that feature's commit.
- A message starts with `[feature]`, `[fix]`, `[docs]`, `[test]`, or
  `[release]` and a summary in plain words, then bullets on what the user
  sees. It says what Ynote does, not what it follows: no names of other
  products.
