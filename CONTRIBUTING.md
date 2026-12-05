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

## Run from source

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

[tests/e2e/README.md](tests/e2e/README.md) explains how to run and write the
end-to-end tests, and which behaviors get one.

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
- Code, comments, docs, commit messages, and test data are in English,
  except Korean text that tests how Korean is handled.

## Docs

- **README.md can be read at a glance:** it says what Ynote is, a short list of
  features and the pictures, then install. Say each thing once; fold a new
  feature into an existing line rather than adding a bullet; leave out what
  the UI shows (menus, tooltips) and what the keyboard shortcuts list. The
  one thing it says about them is how to open them: F1.
- **The project page,** `docs/index.html`, says what README.md says: change
  both together. It shows the README's pictures from `main`.
- **The keyboard shortcuts** in Help (F1, `menus.helpPage()`) are made
  from the actions (`web/src/actions.js`): every action with keys or Markdown.
- Update ARCHITECTURE.md when the modules, or what owns what, change. It is
  an overview.

## Commits

- Commit each feature, or each step of a large one, as soon as it is done
  and its checks pass, so every commit builds and passes the tests on its
  own. A fix to a feature not yet merged goes into that feature's commit.
- A message starts with `[feature]`, `[fix]`, `[docs]`, `[test]`, or
  `[release]` and a summary in plain words, then bullets on what the user
  sees. It says what Ynote does, not what it follows: no names of other
  products.
