# Ynote on Windows (WSL)

Ynote runs in WSL 2 on Windows 11, and every note is a window of Windows.
It was tried on Ubuntu 24.04.

## Install

Inside WSL, install the `.deb` as on Ubuntu (see the [README](README.md)),
then run `ynote`.

## Limits

| What | What you see | Instead |
| --- | --- | --- |
| Bringing a note forward | `Alt`+scroll does not raise a note, and a second dialog, or running `ynote` again, does not bring the first one forward | Click the note |
| `Alt+F4` | Windows takes it, so the note closes late | Close the note with its button |
| Resizing | Dragging an edge can make a note smaller than Ynote allows | Drag it back larger |
| `Win+Up`, then `Win+Down` | The note is minimized for a moment before it is restored | |
| See-through notes | A note turns opaque when it is drawn again | |
| Tray icon | There is none | |
| Start at login | WSL has no login session to start it from | |
| Files from Windows' Explorer | Dragging or pasting them into a note does nothing | Use a file manager in WSL |
| Windows' input method | Text typed with it, as Korean, does not reach the note | |
