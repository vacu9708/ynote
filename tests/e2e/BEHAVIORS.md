# Ynote behaviors

The list the end-to-end tests are written from. It holds every expected
behavior and, at its end, those left out of the tests, each with why
([README.md](README.md#which-behaviors-get-a-test)). Keep it
up to date as tests are added or changed. It does not record what was removed
or when: git history does.

- One item is one test, named after its id. An item that names others in
  parentheses is proven by them.
- Each is checked in the real app, with real mouse and key input, and the
  results are read from files, the clipboard, the accessibility tree
  (AT-SPI), or pixels. How: [README.md](README.md).

Marks: **[WM]** needs a window manager · **[GNOME]** runs on a GNOME session
of its own (`gnome.py`) · **[px]** checked by pixels

---

## A. Starting, saving, files

- A1 Starting with no notes at all makes a new note at the mouse pointer
- A2 With one hidden note and none shown, that note shows where it was
- A3 With several hidden notes and none shown, the latest hidden shows where it was (their list, opened at the pointer, opened far from it on GNOME)
- A4 An edit is saved without quitting (notes.json changes)
- A5 Each start copies notes.json to notes.json.bak
- A5b Notes saved by Ynote 1 open converted and are saved in today's format, their old file kept as notes-old.json
- A6 An empty notes.json does not replace a good .bak
- A7 An unreadable notes.json is renamed notes.json.broken-<time>, a dialog says so, and no image is cleaned up while that file is there, the next starts too
- A8 A note that fails to open is saved back unchanged, with a warning, and image cleanup is skipped
- A9 Notes open stacked as they were when Ynote quit [WM]
- A10 notes.json keeps Korean as it is and each range on one line, read and written as UTF-8
- A11 Starting Ynote while it runs brings its notes forward instead of a second copy [WM]
- A12 `ynote --version` prints the version
- A13 Quitting while Delete asks on the note quits and keeps the note
- A14 A note saved off screen, as after a monitor was unplugged, moves onto the primary monitor
- A15 On an X server with no primary monitor, the first note is still placed on screen
- A17 A note moved and resized is saved where it is, and opens there again [WM]
- A18 A note the editor cannot read, or whose document is not one, opens read-only under a notice and is saved exactly as it was; typing in it changes nothing
- A19 A note a newer Ynote saved, of a higher format, opens read-only under a notice and is saved as it was, with what that Ynote added; while one is open, no image is cleaned up
- A20 Fields of a note Ynote does not know are saved again as they were, and every note is saved with its format, the lowest that holds it: 3 with a line break (G30), 2 with a first item indented, which Ynote 2.5.7 shows read-only, else 1
- A21 Each day Ynote starts, a copy of notes.json is kept in backups/, the last seven days' (tests/test_storage.py)
- A22 Running on into a new day, the first save keeps that day's copy in backups/, of the notes as they were before it
- A23 Ynote opens on a display that names an accessibility bus this computer does not have, as over `ssh -Y`, and can still be read through accessibility

## B. A note's window

- B1 New note (Ctrl+N) makes a square note right of the current one, else left, wholly on a monitor
- B1b A new note shows at once, drawn, never black or left clear
- B1c New note twice quickly shows both notes drawn
- B1d A note has a hairline outline all round, over its bars and text, so a note over another of its color stands apart
- B2 Hide (✕) hides the note and puts it first in the hidden notes
- B3 The window manager's close button or Alt+F4 hides that note; Ynote keeps running [WM]
- B4 Delete asks on the note first (T10)
- B5 One of seven colors is picked in the note menu and saved (T6)
- B6 Opacity fades everything below the title bar, down to 0%; with Solid while in use (always at 0%), the note shows whole while in use (B6c, B6d)
- B6b A see-through note stays see-through as it is drawn again. On Ubuntu 22.04 the whole window fades, its title bar too, down to 20%
- B6c A note in use shows whole with Solid while in use on
- B6d A note at 0% shows whole while in use
- B6e Opacity set in the note menu is saved
- B7 Font size steps by one, between 8 and 32 (T7)
- B8 A new title (F2) is saved; a note without one shows a dimmed Untitled
- B9 Collapsing leaves the title bar, Expand brings back the height, and the state is saved (T21)
- B10 A double click on the title bar maximizes and restores; the size before is saved [WM]
- B11 While maximized, collapse is disabled; while collapsed, maximize does nothing [WM]
- B12 Every edge resizes the note [WM]
- B13 Always on top keeps the note on top, and is saved [WM]
- B14 Right-clicking the title bar opens the note menu (T23)
- B15 Start at login turned off turns the autostart entry off, and it stays off on later starts
- B16 Help (F1) shows, under About, the version, who made Ynote, where the notes are saved, and its project, which a click opens (T20)
- B17 Help lists every action with keys or Markdown but Help itself, by section, Insert led by /; the Markdown lines up down a column (T20)
- B18 Check for updates, in Help's About, says when a newer Ynote is out, with what each newer release changed, newest first, and Get it opens the release (B25, B26)
- B19 Check for updates says when this is the latest version
- B20 Check for updates says when GitHub cannot be reached, and Try again asks again
- B21 Nothing is asked of GitHub until Check for updates is clicked
- B22 Download, on a newer Ynote with a package, saves the newest .deb in the Downloads folder, and says so
- B23 Install, once downloaded, installs it in a terminal, where apt asks for the password, in sight
- B24 A download that is not a package is dropped, and Try again asks again
- B25 A release with no package offers its page, as Get it
- B26 A Ynote run from source, not installed from its .deb, offers the release page, not Download
- B27 With no terminal to install in, the command to run is shown
- B28 A release out but not yet in GitHub's list of releases, which lags, is shown as the newest

## C. Hidden notes

- C1 Hidden notes lists them under its title and their count, the latest hidden first, each a card of its note's colors (T18)
- C3 Choosing one shows it where it was (T18, X5)
- C6 Show all shows every hidden note (T19)
- C7 The note menu's Hidden notes tells how many notes are hidden
- C8 The tray's Hidden Notes is a submenu of the tray menu: the hidden notes, latest hidden first, then Show All; choosing one shows it
- C9 Show All in the tray shows every hidden note
- C10 A card's Archive, shown while it is pointed at, moves its note to the archive: the hidden notes change in place and stay open, and Archive at their foot counts it
- C11 Archive, at the foot of the hidden notes, lists the archived notes in their place, the latest archived first; Hidden notes, at its foot, goes back
- C12 Choosing an archived note shows it, still archived, and hidden again it goes first in the archive, not among the hidden notes
- C13 A card's Unarchive, in the archive, puts its note first among the hidden notes
- C14 Archived notes are not counted as hidden in the note menu, nor listed in the tray's Hidden Notes
- C15 Show all shows the hidden notes and leaves the archive as it is
- C16 With only archived notes and none shown, starting Ynote makes a new note, as with none at all
- C17 Find's All notes finds archived notes too, tagged archived
- C18 Hidden notes opens centered below the pointer that chose it in the note menu, opened from its button or by a right click anywhere on the title bar
- C19 A long title wraps to two lines in its card and ends in an ellipsis, all of it shown on hover
- C20 Hidden notes has a field that keeps, as typed, the notes whose title holds it, case aside; Up and Down go through them, Enter shows the one lit
- C21 Enter in the field shows the first note found
- C22 A title found in no note says No notes found
- C23 The archive has the field too
- C24 What is typed stays as a card's button changes the list
- C25 Ctrl+O in a note opens Hidden notes below its title bar, wherever the pointer is, its field taking the keys

## D. Arranging notes

- D1 Alt+Left/Right snap into the left or right half of the monitor, keeping height and y
- D2 Alt+Up/Down alone move the note up or down by its height, keeping x and width, and stop at the screen's edge
- D3 Alt with two arrows sends the note to a corner
- D4 Alt+Left/Right again from an edge column goes to the next monitor, if there is one
- D5 A collapsed note snaps to its new width at once
- D6 Snapping does nothing while maximized [WM]
- D7 Alt+scroll steps through notes from the latest used; the order holds while Alt is held, so scrolling back retraces it, and the note stopped on counts as the latest once Alt is let go [WM] (X2, X3, X7, X10)
- D8 Small scrolls add up to one step, and a quick second one is ignored (X4)
- D9 Notes are placed within the work area, panels left out, across monitors

## E. Text formats: bold, heading, inline code

- E1 Ctrl+B bolds or unbolds a selection; without one it turns bold on or off for what is typed
- E2 With bold text before the cursor, Bold is on and its button lights up
- E3 At the start of a line, the text after the cursor counts
- E4 At the start of a list item's, to-do's, or quote's text, after its marker, the text after the cursor counts
- E5 At the left edge of bold within a line, Bold is off: the text before the cursor counts
- E6 Ctrl+B on a selection partly bold takes the bold off
- E7 Bold turned off in the middle of bold text types plain text there, splitting it
- E8 Enter turns every format off
- E9 Ctrl+H makes the cursor's line, or every line a selection touches, a heading; again takes it away when all are headings
- E10 Heading on an empty line makes the text typed next a heading; again cancels it
- E11 Code lines, dividers, and list items do not become headings
- E12 Enter at the end of a heading starts a plain line
- E13 A heading is bold; bold in it is bolder, in the font's Black weight [px] (U3)
- E14 Making a line a heading, or taking the heading away, keeps the bold in it
- E15 Bold in a heading goes out and comes back as Markdown, `# Title **bold**`
- E16 Ctrl+E turns inline code on or off, or makes a selection code or plain
- E18 Text typed right after inline code is plain; typed inside it, code
- E19 At each end of inline code the caret has two places, as in Slack: out of it at first, where what is typed is plain, and in it, drawn in its box, where it is code; Left at its end or Right at its start goes in, the other way out, and Left or Right onto an end from in it, typing on, or Backspace there stays in it
- E24 Enter does not carry inline code to the next line
- E25 Bold inline code is drawn bold, made with Ctrl+B or typed as `` **`code`** ``, which keeps it code; it copies out as `` **`code`** `` and that Markdown pastes back as bold code (tests/test_markdown.py)

## F. Markdown typed into a note

- F1 `**text**` typed makes bold; stars around spaces, or in a glob like `*.txt`, stay as they are
- F1b `**` typed before text that ends with `**` makes it bold, as typed after it does
- F2 `` `text` `` typed makes inline code, with the cursor after it
- F2b `` ` `` typed before text that ends with `` ` `` makes it code, also within a line
- F3 Backticks in a code block, in inline code, or on two lines do not make code
- F4 `# ` on an empty line makes the next text a heading; before text, its line; after text, `#` stays
- F5 ` ``` ` on an empty line starts a code block; after text it stays text
- F6 `- ` makes a bullet, `[ ] ` a to-do, also after a bullet; not in a code block
- F7 `> ` starts a quote
- F8 A line of `---` is a divider
- F10 `[text](address)` typed makes a link
- F11 Right after Markdown made something of what was typed, `**bold**`, `` `code` ``, a link, `#`, `-`, `---`, or `//` for the date, Ctrl+Z gives the text as typed, with its last character in, so typing on makes nothing of it again; Redo makes it of it again; text typed after a rule is a Ctrl+Z step of its own. Backspace deletes a character of the bold text or the date, and after `#` or `-` takes the heading or bullet away
- F9 Each tool's tooltip shows its name, the Markdown typed for it, and its keys (T15)

## G. Lists: bullets and to-dos

- G1 Ctrl+8 toggles a bullet and Ctrl+9 a to-do; Ctrl+8 on a to-do makes it a bullet
- G2 Enter starts the next item of the kind (a to-do unchecked); Enter on an empty item ends the list
- G3 Enter at an item's start adds an empty item above; in its text, splits it
- G4 Tab and Shift+Tab indent and outdent an item by one level; Ctrl+Z right after typing takes back the move only
- G5 Tab over a selection indents each item in it
- G4b Tab on a list's first item indents it, in an item with no line of its own that shows no bullet, box, or number; again, further. Shift+Tab, or Backspace at its start, brings it back; Enter on an empty last item there goes out a level; Delete at its end, or Backspace at the next item's start, joins the next item to it
- G4c A first item indented is drawn a level in
- G4d Tab and Shift+Tab move each item by itself: the items under it stay where they are, and move along only when selected too; each Tab takes the lines a level in, up to eight, a list's first, nested or not, under an item with no line of its own
- G5b Tab over items from a list's first, bullets and to-dos alike, indents them together so; Tab over lines beyond a list does nothing (IN9)
- G6 Backspace at the start of a list's first item takes its marker; of a nested list's first item, outdents it one level
- G6b Backspace at the start of the line after a list joins the line to the last item's text, and Backspace held on a last item empties it and goes on into the item before (G6c)
- G6c Backspace at the start of an item with an item before it joins the line above: an empty item goes, the cursor goes up to the end of that line, the items under it go along, and a numbered list's numbers close up
- G7 Delete at a line's end joins the next item's line to it
- G8 A click on a to-do's box checks it without moving the cursor; done items are gray
- G9 Ctrl+Enter checks or unchecks the to-dos on the selected lines only
- G13 Left from an item's start goes to the end of the line before
- G15 Bullets and to-dos do not apply to code block lines, as Ctrl+8 in a code block
- G16 A list item does not become a heading (E11)
- G17 An older note's lists indented by spaces open nested (R2)
- G18 An empty item shows its bullet at once, as one with text does
- G19 `1. ` typed starts a numbered list; Enter numbers the next item, and Enter on an empty one ends the list; another number typed stays text, as a list starts at 1
- G20 Ctrl+7 (the toolbar, ＋, or /numbered) numbers the selected lines, a whole list of bullets and to-dos, or takes the numbers away; Ctrl+8 makes a numbered list bullets, and Ctrl+9 or `[ ] ` a to-do in a bullet list: a numbered list holds no to-dos
- G30 Shift+Enter breaks the line where the caret is, in a plain line, a bullet, a numbered item, or a to-do, as in Confluence: what follows stays in the item with no bullet, number, or box of its own, Enter after it splits the item at the caret, Backspace right after it takes it away, and a selection is replaced; it is Markdown's two spaces and a line under the item's text, copied out and pasted in
- G21 Tab nests a numbered item in a numbered list, numbered a. b. c., then i. ii. iii. (G22); a first item indented has no number of its own, and the next counts from 1
- G22 Numbers are drawn beside the items, an empty item's too [px]
- G22b The numbers on the screen close up when an item goes [px]

## H. Quotes

- H1 Quote (＋ or /quote) or `> ` starts a quote, with a bar beside it (F7, T4)
- H2 Enter continues a quote; Enter on an empty line ends it
- H3 A wrapped quote's later rows start as far in as its text [px]

## I. Code blocks

- I1 Code block (Ctrl+Shift+E), or ` ``` ` on an empty line (F5)
- I2 Lines in a code block do not wrap: the block, as wide as the note, scrolls sideways
- I3 A double click in a code block selects its line; a triple click, the whole block (U1, U2)
- I4 Enter on an empty line of code makes another line of code (U12)
- I5 Text typed over a selection in a code block stays code (U1)
- I6 A paste into code takes the text as it is, without reading Markdown (V9); what a note copied goes in as its Markdown (V11)
- I7 Lines with formats made one code block show their Markdown (`# Title`, `**bold**`, `- item`); Ctrl+Z brings them back in one step
- I7b Numbered lines made a code block keep their numbers, 1. 2.
- I7c Only the lines selected are made a code block: not one the selection only touches, ending at its start or starting at its end, nor empty lines at either end
- I8 Lines already code stay as they are; lines with an image are not made code
- I9 A code block made plain again keeps its lines, the Markdown in them as text
- I10 A find match in a code block is lit [px]
- I11 A long code block (3000 lines) opens fast and typing in it stays fast
- I12 Backspace in an empty code block makes it an empty line: the divider or expand title before it stays, and the text cursor with it
- I13 A code block's right-click menu deletes it, as a table's does; the text cursor goes to the line after it, and Ctrl+Z brings it back
- I14 Backspace held in a code block empties it, at the end of a note or between lines, leaving no letter behind and no undrawn block
- I15 A code block that scrolls sideways has a thin scrollbar of its own below its last line, 1px from it, along the block's bottom
- I16 Code, in a block or inline, is in Ubuntu Sans Mono, which Ynote brings, a little heavier than regular (on 26.04, whose WebKit takes the font's weights; 22.04 draws it regular), and bold code the heaviest
- I17 Collapse block, on a block, asks for its title in place; Enter collapses the block to it, with Run and Copy, and it opens collapsed; a caret in it goes after it
- I18 Esc, or Enter with no title, leaves the block as it was
- I19 A titled block's chevron expands and collapses it, keeping the title; Ctrl+Z takes back naming and collapsing in one step
- I20 Left, Right, Up, and Down go over a collapsed block, as over one line, and Up and Down over collapsed blocks one after another; where no line is, as between two or above one first in a note, Left, Right, Up, or Down makes one, which goes again if left empty, or when another is made; Ctrl+Home above one first in a note makes one too, and Ctrl+Shift+Home takes it in; Shift with them selects a collapsed block whole; Up or Down on a divider selected goes over them so too, never into a block's unseen code, where what is typed went nowhere
- I21 Backspace after a collapsed block, or Delete before it, selects it, and the next takes it away: its code never joins a line; on an empty line, they take the line away and select the block; Backspace after an expand ending in one selects it too; Right, Down, Left, and Up on a collapsed block so selected go over it, as from a line, and a click on a line, past its end too, puts the caret there
- I22 A find match in a collapsed block opens it while it is the current match, and it collapses again after
- I23 Copy as Markdown takes a collapsed block as plain code, without its title
- I24 A title emptied expands the block
- I25 A title changed is kept, and Enter puts the caret back in the text
- I26 A collapsed block copied is pasted collapsed, with its title
- I27 Up, Down, Left, and Right go by a titled block's head as by any code block's edge, never into its title
- I28 A drag over a collapsed block, or ending on its title, down or up, selects it whole, never a part of its code, and one ending on the first it reaches of two one after another stops at it, without the other; what is typed then goes in its place; past it, by a drag or by Shift with Up or Down, a selection's end goes into the line next to it, or else stays at its edge, taking in no code, divider, table, or expand beyond it, and Left or Right then makes a line there; one ending on an open block's head ends at its code; a drag in a titled block's code selects what it passes; a press on a block's chevron, Run, or Copy, moved a little, selects nothing; a selection whose end stays at a block's edge is drawn on all the text it takes in, in an expand too
- I29 A collapsed block selected, by Backspace or Delete beside it or in a selection, is drawn selected [px]
- I30 Up and Down go out of a code block's title, and Left at its start or Right at its end, to the lines around the block, as from the block selected, the title kept as it is; an open block's Down, or Right at the end, goes into its code

## J. Dividers, links, emoji

- J1 Up and Down select a divider, from a line, a code block, or a table alike, and typing replaces it
- J2 A click on a link opens it, once; right-click changes it, so a click need not place the cursor
- J3 A link leaves out the punctuation after it, and keeps parentheses, queries, and ports, and a ? it ends in, typed or pasted
- J2a An http or https address typed becomes a link once a space or Enter ends it, and one pasted at once; notes saved before links were kept as links have theirs made links as they open
- J2b A link shows the hand
- J2c An address's link is one piece too, a chip with its icon, as a file's is (FL25 to FL28): the caret goes around it, Left and Right go over it whole, Backspace and Delete take it whole, and Up or Down put the caret at its nearer end; its text is changed by Edit link…, on the link selected whole
- J4 Emoji… (＋ or /emoji) finds emoji by name and puts one at the cursor; the ones used last come first. It has no keys (Ctrl+. is the input method's own emoji). The text's right-click menu leaves it out, starting with Undo (O4); on a selection, it starts with Link… and Expand (J6, M1)
- J5 Emoji are drawn in color, not in a text font's black and white [px]
- J5b Emoji are drawn larger than the text, without making their line taller [px]
- J6 Link… (Ctrl+K, ＋, /link, a selection's or a link's right-click menu) makes the selection or new text a link, or changes a link's text and address, an address typed too; Remove link leaves its text, which stays text; a link copies as `[text](address)` and pastes back as one; its fields fit in it

## K. Images

- K1 Ctrl+V pastes an image (U15), and files and folders as links (FL15); Image… in ＋ inserts a file, and the shortcuts list Ctrl+V as Paste, not under Image…
- K2 Image files are saved in images/, and one no note uses is cleaned up
- K3 An image taken out of a note is kept while undo can bring it back
- K4 An image in a table cell counts as in use
- K5 An image a kept copy of the notes uses (notes.json.bak, one in backups/) is not cleaned up, so going back to that copy brings it back

## L. Tables

- L1 Table (the toolbar or /table) opens a picker, a grid of 10 columns by 8 rows, opened on 3 × 3: the cells up to the one under the pointer are lit and the size is written under them, a click makes the table, and the arrows size it for Enter, so Enter alone makes a 3 × 3 table; Esc makes none. The table has a header row and the cursor in its first cell (U5)
- L2 A click right of a cell's text puts the cursor at its end
- L3 A drag selects in a cell, and a double click selects a word
- L4 Tab and Shift+Tab go to the next or previous cell; Tab past the last cell adds a row and goes to its first cell
- L5 Tab on a list item in a cell indents it
- L6 Enter makes a new line in a cell, not a row, and the table grows
- L7 Up and Down at a cell's first or last row go to the cell above or below, or out of the table; Esc leaves it
- L8 The arrows go into a table from the lines around it: the first cell from above, the last from below
- L9 Down from a table last in an expand goes below the expand (U18)
- L10 A cell's right-click menu adds rows above or below and columns left or right (no row above the header, which stays first), and deletes them or the table; a column added takes typing; deleting the last row or column deletes the table
- L10a Deleting the header row makes the next row the header: a table always keeps a header, as a Markdown table must have one (U6)
- L11 A deleted table comes back with Ctrl+Z, and takes clicks
- L12 Ctrl+Z in a cell undoes that cell's edits
- L13 A cell holds lists, quotes, code blocks, and formats
- L14 The toolbar and the shortcuts act on the cell with the cursor
- L15 A column is as wide as its text
- L16 Short inline code, as `x | y`, does not wrap in a narrow column
- L17 The header row is shaded and bold, and bold turns off in it; typing in a new table's header starts bold (U4, U5)
- L18 A note has one selection: a double click in a cell, then a click elsewhere, leaves no selection behind
- L19 Typing or Backspace over a selection across a table removes it without a crash, and Ctrl+Z brings it back
- L20 Backspace at the start of the line below a table goes into its last cell, or takes that line away when empty; Delete at the end of the line above selects the table, which typing replaces
- L21 A click right of a table puts the cursor beside it, not in a cell; typing there goes on the line after it
- L21b Beside a table, Enter opens a line after it, Backspace goes into the last cell, and Left goes into the table
- L22 Find finds text in cells, and Esc leaves the match selected in its cell
- L23 A folded expand hides a table in it
- L24 A table copies as a GitHub Markdown table: `<br>` for a line break in a cell, `\|` for a pipe, inline code as it is, a `<br>` in it too, the header row without bold, which it has anyway
- L25 A pasted Markdown table becomes a table, `<br>` a line of a cell, with the cells' formats
- L26 Markdown pasted into a cell keeps its formats; a whole table pasted in a cell goes after its table, which stays whole (cells copied go into cells, L29)
- L27 A table in the 1.13 format, rows of tab-separated text, opens as a table (R4)
- L28 A cell's right-click opens one menu (T8)
- L29 Cells copied from a table paste into the cells from the cursor's on, each taking the kind of its row, a header in the first; the table grows as they need
- L30 Cells pasted on cells selected fill those alone
- L31 One cell copied, selected as a cell, pastes into the cell with the cursor, not below the table
- L32 A cell's right-click menu acts on the cell clicked, also one between cells selected but not one of them, and in a cell's padding
- L33 With cells selected, the right-click menu offers Delete rows and Delete columns, which take every row or column of the cells
- L34 A cell's right-click menu adds a row below and a column right only, and has no keys for them
- L35 With cells selected, the text under the pointer shows no selection of its own [px]

## M. Expands

- M1 Expand (＋, /expand, or a selection's right-click menu) puts the selected lines in it; inserted on the last line, a line follows it; items of a list put in it stay a list in it, the items around them in lists before and after it
- M2 A click on the arrow, or Enter or Ctrl+Enter on the title, folds or opens it, the cursor staying in the title; folding moves a cursor inside to the title
- M3 An expand holds code blocks, lists, tables, and other expands
- M4 Enter on an empty line of an expand makes another line in it (U11)
- M5 An expand's edge is a wall for Backspace and Delete: Backspace at the start of what follows an expand, a line, heading, quote, or code, goes to the end of the expand's last line shown, and Delete at the end of its last line to the start of what follows; an empty line there is taken away. Nothing goes into the expand nor out of it; a line is added in an expand with Enter
- M6 Backspace at the title's start keeps what it holds
- M7 In a note of the old format, an expand never ended gets an end, and an end without one is taken out (tests/test_convert.py)
- M8 A find match in a folded expand opens it (T13)
- M9 An expand copies as `<details>` and pastes back as an expand (V8)
- M10 Backspace at the start of an expand's first line goes to the end of its title, taking the line away when empty and not the only one; on an empty expand, a second Backspace takes the expand away
- M11 An expand's right-click menu deletes it with all it holds, as a table's does; Ctrl+Z brings it back
- M12 Delete at the end of a title takes an empty first line below it away, as Backspace there does (M10); else it does nothing, open or folded
- M13 Delete at the end of the line right above an expand goes to the start of its title, taking an empty line away
- M14 The same after a folded expand goes to the end of its title, its folded lines never changed
- M15 A selection from before an expand that ends at the very start of its title, as Shift+Down from the line above makes, holds none of it: typing, Korean too, Backspace, Delete, a cut, or a copy stop before the expand
- M16 Code block over a title and the lines after it makes those lines code and keeps the title
- M17 A title is one line of text: Heading, lists, Quote, Code block, Table, Divider, and Expand are off there, in the toolbar and the / menu; Markdown typed in it stays as typed

## N. Clipboard

- N1 Copied text goes to other apps as Markdown: headings, bold, inline code, fenced code, list levels, to-dos, quotes, dividers, tables, expands (V1)
- N2 Code alone is copied as it is, without fences (V2)
- N3 A paste into another note keeps everything as it was (V3)
- N4 Once another app takes the clipboard, its text is pasted, not Ynote's copy (V4)
- N5 Markdown from another app pastes in with its formats, and a link as a link
- N5b A numbered list pasted with blank lines between its items, or a line indented under each, stays one list, numbered in order, the line under an item a line break in it (G30)
- N6 A heading or code block pasted after text starts a line of its own
- N7 Ctrl+Shift+V pastes the text alone, without reading Markdown (V7)
- N8 Cut and paste brings everything back, tables included (V8)
- N9 Copying out and pasting back as Markdown gives the same note: the blank line Markdown needs before a divider or a table, or after a table or an expand, is not made a line
- N10 Names with underscores and lone stars stay text; inline code holding a backtick gets longer backticks

## O. Undo and redo

- O1 Ctrl+Z puts the cursor where the edit was
- O2 A table's changes and cell edits are steps of the note's undo (L11, L12)
- O3 After undo, the toolbar follows the formats at the cursor
- O4 Undo and Redo start the text's right-click menu, grayed out with nothing to undo or redo

## P. Search

- P1 Ctrl+F opens find, with Match case, regular expression, and All notes as last set (U21)
- P2 With All notes off, only this note is searched (T12)
- P3 Find ignores case and takes the query literally, unless Match case or .* is on
- P4 All notes lists each match with its note's title and the line, cut around the match; a hidden note's is tagged so
- P5 Enter goes to the next match (T12)
- P6 Choosing a match in All notes shows its note, a hidden one too, finding the query in it (U16); a match in another note leaves the list as it is, to choose the next (U16b), and one in the searching note turns its find to its own text (U16c); the match found in the note is the one chosen, not its first (U16e); the list follows: a note shown from it is no longer tagged hidden (U16d)
- P7 Highlights go when the search closes
- P8 Esc closes find, leaving the match selected (T12)

## Q. Drawing and wrapping [px]

- Q1 A long line wraps at the note's width; a code block's lines do not (I2)
- Q2 In a note with Korean, the lines are evenly spaced, the Korean line too
- Q10 After Enter in a list, quote, code block, or table, and any key the note handles, the new line is in view
- Q11 Bold in a heading is drawn bolder, in English and Korean

## R. Notes from Ynote 1

- R1 Inline code padded by older versions opens as code
- R2 Lists indented by spaces open nested
- R4 Tables of tab-separated rows (1.13) become tables of cells
- R5 A note saved without newer fields (color, opacity, collapsed...) gets their defaults

## S. Korean through an input method

Typed through ibus with its Korean engine, as on a Korean desktop.

- S1 Korean is saved as composed: space and Enter end a syllable, and Backspace in one takes its last jamo
- S2 Enter while composing in a list item ends the syllable and starts the next item
- S3 Markdown typed around Korean, as `**굵게**` or `` `코드` ``, makes it bold or code
- S4 Ctrl+B while composing keeps the syllable as it was and bolds what follows
- S5 Korean typed into a table cell, empty or selected by Tab, stays on the cell's line
- S6 Korean typed into an expand's title and content stays where it is typed
- S7 A click while a syllable is composed keeps it once
- S8 The same syllable typed twice stays twice, also when a click ends the second
- S9 Tab and Shift+Tab while a syllable is composed keep it once: in code a tab goes after it, Shift+Tab takes the line's indent off, and in a list the item is indented
- S10 Korean typed before or after a folder's link goes there, out of the link
- S11 Korean typed in Hidden notes' field finds a Korean title, and Enter, while it is composed, shows the note
- S12 A Korean title names a code block, Enter ending what is composed
- S13 Korean typed at the end of inline code goes after it, or in it once Left or Right put the caret in it (E19)
- S14 Enter while Korean is composed in the reply box of `ynote wait` sends the reply whole, the last syllable too, and leaves nothing behind (AG29)

## T. A note's bars, menus, and find

Its menus show in a popup window of their own, so they may reach past the
note.

- T1 A toolbar button applies its format to the selection
- T2 A menu reaches past a small note, and choosing an item applies it: a divider puts the cursor on a line below it
- T3 A click outside a menu closes it and does nothing else
- T4 Keys move in a menu and Enter chooses
- T5 Esc closes a menu and nothing changes
- T6 A color from the note menu is the note's, and saved
- T7 Font size from the note menu is saved
- T7b Ctrl+scroll makes the text larger or smaller, a step for each notch, and is saved; it stops at the note menu's sizes, 8 to 32
- T8 Right-click in a table cell offers rows and columns: Add row below adds one, Add row above and Add column left put one before the cell
- T8b The right-click menu starts with what is under the click: a link, then what a selection can be made, then the table, code block, or expand it is in, the innermost first; Undo, Redo, and the clipboard come last
- T9 Copy on a code block copies the whole block
- T9b Copy, once clicked, stays pressed, darker, until the pointer leaves it, and does nothing meanwhile: the icon stays as it was, and the press shows that it copied
- T10 Delete from the note menu asks on the note, and Delete deletes it
- T10b A note with no title and nothing in it, as a new one, is deleted at once, without asking
- T10c A note with a title, or anything in it, is asked about
- T11 F2 renames the note
- T11b A long title, renamed, shows from its start, ending in an ellipsis
- T12 Find (Ctrl+F) moves through the matches with Enter, and Esc leaves the current one selected
- T13 A match in a folded expand opens it
- T14 A narrow note puts the end of the toolbar into ＋
- T15 A tool's tooltip shows its name, the Markdown typed for it, and its keys, and only that
- T16 A note is not resized smaller than it can be used: 180 × 120, or its title bar collapsed
- T17 A note saved smaller than that opens at the least size
- T18 Hidden notes, in the note menu, lists them latest hidden first, each on its own color, and choosing one shows it; Find's All notes finds any
- T19 Show all shows every hidden note
- T21 Collapse leaves the note as tall as its title bar, and Expand brings back its height
- T22 A click outside closes the shortcuts, as any menu, and does nothing else; a note whose menu is open closes it when another window takes the focus
- T23 The note menu starts with New note and Hidden notes, which have no button, and ends with Delete, away from a quick click
- T24 A wheel notch scrolls about the view's height to the 2/3 power, and at once, without animation
- T24b The first wheel notch after the pointer comes into a note scrolls too, up as well as down **[GNOME]**
- T25 Find's All notes stays where it is as it is turned on and off, beside Close
- T26 A menu, the shortcuts, or the hidden notes close when another window becomes active, as a click on another app on a Wayland desktop makes it
- T20 F1 shows Help: the keyboard shortcuts, made from the actions, with their Markdown lined up and without Help itself, and About, with Ynote's version and where its notes are
- T20b Text selected in Help, a row or About, is copied with Ctrl+C
- T27 One dialog at a time: dialogs are not modal (X12b), so another note still takes clicks, and a second dialog asked for brings the open one forward instead
- T28 Quitting with a dialog open quits, and saves the notes
- T29 Find fits a note made narrow while it is open: the box keeps room to type, and the buttons it has no room for go below it

## U. Editing

- U1 A double click in a code block selects the line clicked
- U2 A triple click in a code block selects the whole block
- U3 Bold in a heading is drawn bolder than the heading
- U4 Bold turns off in a table's header, which is bold by its own format
- U5 Typing in a new table's header starts bold, and Table offers a 3 × 3 table first
- U6 Deleting a table's header row makes the next row its header
- U7 /expand inserts an expand
- U8 / opens a menu that what is typed after it narrows, and Enter inserts the first, such as the date
- U9 A path typed after a space, as /var/log/syslog, stays as typed
- U10 Esc closes the / menu and leaves what was typed
- U11 Enter on an empty line of an expand makes another line in it
- U12 Enter on an empty line of code makes another line of code
- U13 A note always ends with a line, so Down goes below a code block, an expand, or a table at its end
- U14 Right at the end of a table's last cell, in an expand, then typing, makes a line below the table, in the expand
- U15 Ctrl+V pastes an image from the clipboard
- U16 Find's All notes (Alt+A) lists the matches in every note, hidden ones too, and Enter shows the note chosen
- U17 The note menu holds nothing a title bar button does
- U18 Down from a table's last row in an expand goes below the expand
- U21 Find's Match case, regular expression, and All notes stay as last set, for every note and the next start, and apply in All notes too
- U22 A drag up over a table selects everything it passes, ending where the pointer is
- U23 A drag from below the text selects up from the end
- U24 A drag from the empty line below a table, up over it, selects everything it passes
- U25 A drag over a table shows what it selects while dragging, not only once let go
- U26 Right at the very end of a code block, a table, or an expand puts the text cursor after it: on the line there, or, with none, as before a divider or a table, on an empty line made there, which stays once typed in and goes again if left as it is
- U27 The same after a table, and after an expand
- U30 Shift+Down on a code block's last line selects to its end, and the next takes a divider below in as a line of its own, drawn selected, stopping at the start of the line after it; Shift+Up the same upward, to a code block's start. In an expand too. A code block keeps its sideways scroll as whole lines are taken so: the view stays on their start, not the end of the longest (Shift+Left and Right still follow the cursor). A copy so ending at a code block's edge holds none of it
- U28 Left at the very start of a code block, a table, or an expand does the same before it: where no line comes before, as after another expand, below an expand's title, or at the note's start, it makes an empty line there, which goes again if left as it is; so every two blocks side by side can have a line put between them
- U29 Right at the end of a folded expand's title goes after the expand, and at the end of an open one's title onto its first line, made when a block comes first
- U19 // where a word starts types today's date
- U19b Backspace right after the date deletes a character of it; Ctrl+Z gives the slashes (F11)
- U20 // after other text, as in https://, stays as typed

## V. Copy and paste

As in N. Ctrl+C, X, and V in the text are the window's, which puts
Markdown on the clipboard; the right-click menu does the same.

- V1 Copied text goes to other apps as Markdown: headings, bold, inline code, code, lists and their levels, to-dos, quotes, dividers, expands, tables
- V2 Code alone is copied as it is, without fences
- V3 A paste into another note keeps everything as it was
- V4 Once another app takes the clipboard, its text is pasted, not Ynote's copy
- V5 Markdown from another app pastes in with its formats: headings, bold, code, to-dos, tables
- V6 A list pasted after text starts a line of its own
- V7 Ctrl+Shift+V pastes the text alone, a line for each line, without reading Markdown
- V7b What a note copied, Ctrl+Shift+V pastes as its text alone, as Copy as plain text gives it (V22), not as its Markdown
- V8 Cut and paste brings everything back, tables and expands included
- V9 Markdown pasted into code goes in as it is
- V10 Copy as Markdown (Ctrl+Shift+M, or the note menu) copies the whole note as Markdown, wherever the cursor is
- V11 What a note copied pastes into code as the Markdown other apps get: a table as a Markdown table, not a line for each cell
- V12 A numbered list copies out as Markdown's 1. 2., a nested item indented to its parent's text as Markdown reads it, and Markdown's numbered list pastes back as one
- V13 Lines copied from inside an expand go out as those lines, and paste so
- V14 A word copied in a code block in an expand, or in an expand in one, goes out as that word, and pastes back into the code as it
- V15 A copy or cut whose selection ends at the very start of an expand's title, as Shift+Down past what is above it ends it, leaves that expand out, and an expand whose title it starts at goes whole
- V16 An expand's title is one line of text: blocks pasted in it, a table, its cells, an expand, or lines, go in as their text, a space between them; one line pasted keeps its formats, and Ctrl+Shift+V's lines go in on it too
- V17 An image copied alone, with no text beside it, goes to other apps as the picture, and pastes back into a note as the same image
- V19 An item with a line break (G30) is copied as its text and a line under it, and pastes back as the same item
- V20 The find bar takes what a note copied as plain text, without its Markdown, and what another app copied as it is
- V21 Text copied within one line, a word of a table's cell or part of a line, goes out as that text alone, not as a one-cell table or an item; a whole line keeps what it is
- V22 Copy as plain text (Ctrl+Shift+C, or the right-click menu) copies the text alone of each line selected, with no list markers or indents, and a table's cells apart by tabs. A paste into a note takes that text too
- V18 Lines copied from the end of an expand's title into its lines go out as those lines

## W. Running commands

A code block of shell commands runs in a terminal from its Run button. The
containers have no terminal: a fake one runs what it is given and types
into it (test_run.py).

- W1 Run shows on a block of shell commands only, its language sh, bash, shell, or zsh: never on a log or JSON pasted as code. Not on console either, a session of prompts and output
- W2 Run runs the block in the user's terminal, from home, shown before it runs, and leaves the shell open where the commands left it, taking what is typed next, as Ctrl+C does
- W3 With lines selected in the block, as a line double-clicked, Run runs those alone
- W4 The shell reads the user's ~/.bashrc first, so aliases and PATH are as in any terminal
- W5 For a user of zsh, the shell is zsh, after their .zshrc
- W6 Run without a terminal, checked in the block's right-click menu, has Run run it with no terminal, for a command that starts an app and leaves it, as one ending in `& disown`: whether a block wants a terminal is the user's choice, not guessed from its text; Run stays pressed (W13)
- W7 Shell commands in a code block's right-click menu marks it as shell commands, with a Run button, and back
- W8 With no terminal installed, Run says so
- W9 A block of shell commands copies out as ```` ```bash ````, and a pasted ```` ```sh ```` block runs; a code block right after another stays a block of its own
- W10 Run on a block of blank lines does nothing
- W11 What runs is not held to X11 on Wayland, as Ynote itself is: an app it starts picks its own way
- W12 Run without a terminal stays with the block, after a restart too
- W13 Run, once clicked, stays pressed, darker, until the pointer leaves it, and does nothing meanwhile, so a double click or another click runs it once; back on it, Run runs again, in a new terminal or not
- W14 Run from the right-click menu runs each time it is chosen
- W15 In the terminal, Ctrl+Z stops the command running, and bg and disown take it on, past the terminal's closing, in bash and zsh
- W16 A block run without a terminal shows Stop in place of Run, red and shown, not only on hover, until all it started ends; Stop asks it to end, and Run comes back once it has, or once it ends by itself
- W17 Stop never ends a run unasked: one still going after it shows Force stop, which ends it at once; Stop ends an app the block started and left too
- W18 Show output, in the block's right-click menu while it runs or after, follows its output in a terminal from the commands on, with the status they ended with; with no terminal, the file opens in the app for text; a block's last run's output alone is kept, the one before going as the block runs again, with a terminal or without, or once it is done
- W19 Running in the tray lists the runs without a terminal, also once their block or note is gone, each with Show output and Stop; a run in a terminal shows no Stop
- W20 A run without a terminal that ends in an error leaves Run red, shown, its tooltip saying the status it ended with, until the block runs again, with a terminal or without; one Stop ended is no error
- W21 A terminal Ynote opens, to run a block, show its output, or install an update, comes up over the notes on top: they are let down until the user has been in another window and comes back to a note, on top again; on top stays as set, saved, and on the pin. Where the terminal opens is the desktop's, as for any app
- W22 A block of shell commands is drawn in colors as Ubuntu's text editor draws shell (GtkSourceView, Yaru): reserved words, the shell's own commands, operators, and redirections in green, variables and the names export and the like define in blue, strings in orange, comments in purple, $( ) and ( ) in black, a function defined in purple; other commands and options as they are. In Yaru's own colors, but for a string's orange, darkened as far as needed to be read on a yellow note (a contrast of 7:1); a comment a little heavier than the code. Also as typed, and gone when the block is no longer shell commands; other code stays one color. A block of more than about two hundred lines stays one color
- W23 A run stays with its own block: its block deleted or cut, the run leaves the page, never passing to a block beside it, which keeps its own Run; Ctrl+Z bringing back a block deleted while its run goes on brings the run back, its Stop and its output, as a drag moving a block keeps its runs. A copy pasted is a new block, with no run
- W24 A run's output is kept while its block holds it: once its block is deleted or cut, or its note deleted, the output goes as soon as the run is done, and Ctrl+Z bringing the block back after that brings no run; one still going stays in the tray until it ends (W19), and with its block if Ctrl+Z brings that back meanwhile (W23)
- W25 Quitting Ynote deletes every run's output; what runs goes on. Output left by a Ynote that did not quit goes as it starts
- W26 A note's page loaded again, after its web process stopped, takes no run of before for its own: Stop on a block run after stops that run alone; the runs of before stay in the tray, their output going once they are done

## X. A note among other windows

- X1 A note on top stays above another app's window [WM]
- X2 Alt+scroll steps through the notes from the latest used [WM]
- X3 Scrolling back while Alt is held retraces the steps [WM]
- X4 A quick second scroll is one step
- X5 A hidden note shows again where it was
- X6 Alt+scroll brings up stacked notes one after another [WM]
- X7 Letting go of Alt gives the note Alt+scroll stopped on the focus, as Alt+Tab does
- X8 The first Alt+scroll after a start steps too (X9)
- X9 Every Alt+scroll notch steps, also the first after a start and the first after a note comes up under the pointer [WM]
- X10 Letting go of Alt leaves the note stepped to active and on top [WM]
- X11 Scrolling back while Alt is held retraces the steps, also after a note comes up under the pointer [WM]
- X12 A file dialog, Export all as Markdown, Image…, File…, or Folder…, opens wholly on the note's monitor, also for a note at the edge of the second of two monitors [GNOME]
- X12b A note at the first monitor's right edge has its dialog on the first monitor, with GNOME set as Ubuntu sets it, attaching modal dialogs [GNOME]
- X12c A note across the edge of two monitors has its dialog wholly on one [GNOME]

## Y. The tray

The tray menu is read and clicked as the desktop's panel does, through the
menu the indicator publishes on D-Bus (dbusmenu).

- Y1 The tray menu has the actions first, then the open and the hidden notes in a submenu each, then Quit, apart: as short with many notes as with one
- Y2 Open Notes lists the open notes by name, and choosing one brings it forward

## Z. Exporting notes

Export all as Markdown… in the note menu asks, in a save dialog, for a new
folder, and writes every note into it as a Markdown file of its own.

- Z1 Every note, hidden ones too, is written into the new folder, which then opens in the file manager
- Z2 A file holds its note as Copy as Markdown gives it, and its images too, linked to copies in images/ beside the files (copied to the clipboard, images are left out)
- Z3 A file is named after its note's title, or its first line when it has none, a slash made a dash; names alike, whatever their case, get a number
- Z4 A name already taken, as by a file, is never written over: the new folder gets a number (a folder already there is not offered: the dialog goes into it)

## IN. Tab and Shift+Tab on text and code

Where no list item moves, a line is a text block, or a line of a code block.

- IN1 Tab puts a tab at the cursor, at a line's start too
- IN2 Shift+Tab takes one level of indent off the cursor's line, from anywhere in it: a tab, or up to four spaces, a tab after some spaces going with them; on a line with none it changes nothing and the cursor stays
- IN3 With a selection, Tab and Shift+Tab move every line it reaches, and the selection stays on the same text; a line the selection ends at the very start of is not moved
- IN4 Tab leaves empty lines empty
- IN5 Tab over text in one line indents the line and keeps the text
- IN6 Headings and quote lines are indented as plain lines
- IN7 Over text and code together, every line moves; Ctrl+Z gives all back in one step, apart from text typed just before
- IN8 In an expand's title Tab and Shift+Tab do nothing; over a title and the lines below it, the lines move
- IN9 Over list items and lines beyond them nothing changes (G5b)
- IN10 Tab in a code block puts a tab at the cursor
- IN11 Shift+Tab in a code block takes the line's indent off, two spaces whole, four of five
- IN12 Over code lines, Tab and Shift+Tab move each line, keep the selection, and leave empty lines empty
- IN13 In a code block in a table cell, Tab indents the code and stays in the cell
- IN14 Indented lines copied and pasted keep their indent
- IN15 Tab on a selected image indents its line and keeps the image

## FL. Links to files and folders

- FL1 A file dropped from a file manager is a link to it where it lands, named by the file; a name with spaces, Korean, `#`, `%`, `( )`, and `[ ]` too
- FL2 Several files dropped go each on a line of its own, the first into the line where they land
- FL3 A folder dropped is a link to it, drawn with a folder before it, a file's with a page, on a ground of its own as one piece
- FL4 An image file dropped shows in the note, a copy in images/, as one pasted does
- FL5 A file dropped on code goes in as its path, as code takes no links
- FL6 A collapsed note takes no files, nor one listing All notes' matches
- FL7 A click opens a file in its default app
- FL8 A click opens a folder in the file manager
- FL9 A link to a file gone, as moved or on a drive not connected, says so and opens nothing
- FL10 A link to a program does not run it, but says so
- FL11 Show in folder, in a file link's right-click menu, opens the file manager on it, or on the folder it is in where the file manager cannot show it chosen; Open file comes first
- FL12 Copy path puts the file's path on the clipboard, not its address, as a terminal takes it
- FL13 File… (＋, /file) links to files chosen, an image too, not shown: to link a large image rather than copy it
- FL14 Folder… (＋, /folder) links to folders chosen
- FL15 Files copied in a file manager paste as links, and images as images
- FL16 A link to a file copies as `[name](file:///…)`, brackets in its name escaped, and pastes back as the same link
- FL17 Files dropped go away with one undo
- FL18 File… and Folder… open in the folder last chosen from, else home
- FL19 Text dragged within a note still moves
- FL20 A link is one whole: Link…, on it selected whole, changes all of it
- FL22 Edit link…, from a link's right-click menu, changes the link clicked, all of it, whatever is selected
- FL23 A folder a link opens comes up over the notes on top, which are let down until the user has been in another window and comes back to a note, on top again, as a terminal does (W21)
- FL23b The same when Ynote is busy and hears that the user left and came back only once they are back
- FL24 A file a link opens comes up over the notes on top, the same
- FL21 An image cannot be made a link: Link… is off for a selection that holds one, or spans lines
- FL25 By a file's or folder's link, at a line's start too, the caret is drawn out of it, before or after, where what is typed goes, out of the link
- FL26 Left and Right go over a file's or folder's link whole, and with Shift select it whole
- FL27 Backspace after such a link and Delete before it take it whole, and Ctrl+Z brings it back
- FL28 Up or Down into such a link puts the caret at its nearer end, never in its name

## NL. Links to notes

- NL1 `[[` lists the other notes, shown, hidden, and archived ones, narrowed by what is typed after it, names starting with it first; Enter links to the note lit, the link's text its title
- NL2 `[[Title]]` typed whole links to the note titled so, the same case first, else any case
- NL3 A name no note has ends the list with New note, which makes a hidden note of that title and links to it
- NL4 `[[Title]]` typed whole for a name no note has makes that note too
- NL5 A click on a link to a note shows that note, hidden or not, and brings it forward
- NL6 A note renamed has the links to it, in every note, hidden ones too, take its new title; a link with text of its own keeps it
- NL7 A link to a note deleted is drawn gray and struck through, and a click on it says the note was deleted
- NL8 Esc closes the list and leaves the text as typed
- NL9 The `ynote` commands write a link to a note as `[[Title]]` and read `[[Title]]` as one; a title several notes share is an error
- NL10 Link to note, in the / menu and ＋, lists the other notes in a menu with a field that finds them; the one chosen becomes the link
- NL11 Link to note closed with nothing chosen, by Esc or a click elsewhere, leaves nothing in the text
- NL12 A name no note has, typed in Link to note's field, offers New note, which makes a hidden note of that title and links to it
- NL13 Link to note with text selected makes that text the link, its bold and code kept

## AG. The ynote command, for AI agents

The `ynote` commands read and change the notes of the running Ynote, as an
AI agent such as Claude Code or Codex runs them.

- AG1 A note made with `ynote new` from Markdown reads back with `ynote read`, by its title or its id, as the same Markdown: headings, bold, inline code, links, lists, to-dos, quotes, dividers, tables, expands, code blocks with their titles and collapsed state in their fences, and code and lists inside list items and table cells
- AG2 What `ynote read` gives, written back with `ynote write`, leaves the note as it was
- AG3 An image file written as `![name](path)` shows in the note from a copy in images/, and reads back as that copy's path
- AG4 A path written as a link, from the folder the command ran in too, is a link to that file or folder
- AG5 `ynote replace` changes text there once, in the open note at once, and Ctrl+Z in the note takes it back in one step
- AG6 `ynote replace` of text there twice, or not at all, changes nothing and says so
- AG7 `ynote code` changes the code of the code block with that title, inside an expand too, in a hidden note, which stays hidden; a collapsed block stays collapsed
- AG8 `ynote notes` lists every note, shown, hidden, or archived, and `ynote find` lists every line that holds the text, in any case
- AG9 `ynote rename`, `ynote hide`, and `ynote show` do as the note's own Rename, Hide note, and the hidden notes' list do
- AG10 A title that two notes have is refused, and an id names one
- AG11 With Ynote not running, a command says so
- AG12 `ynote install-claude-skill` puts the skill into `~/.claude/skills/ynote/`
- AG12b `ynote install-codex-skill` puts the skill into `~/.agents/skills/ynote/`
- AG13 A note made or shown by a command leaves the focus where it is: keys typed go on into the window in use
- AG14 A note holding what was typed, as a list in a table cell or bold ending in a space, changes through its Markdown with `ynote replace`, the rest left as it was
- AG15 `ynote replace --all` changes the text at every place, in the open note at once, and Ctrl+Z in the note takes all back in one step; without `--all`, text there more than once is refused
- AG16 `ynote insert` puts Markdown after, or before, the one block of the note that starts with a given line, and refuses a line no block, or two blocks, start with
- AG17 `ynote archive` puts a note in the archive, out of sight, and `ynote show` takes it out and shows it
- AG18 `ynote current` prints what is selected, in the note last in use that has a selection, or else the line the caret is in, in the note last in use
- AG18b A selection stays in its note when another note is clicked, and `ynote current` finds it there
- AG19 `ynote set` pins, collapses, colors, and sizes the text of a note as its own menu and keys do, `ynote info` says how it is, and a color or size that does not exist is refused
- AG20 `ynote delete` deletes a note at once, for good, whether it is shown, hidden, or archived
- AG22 The package puts the skill in `/etc/claude-code/.claude/skills/ynote/` and `/etc/codex/skills/ynote/`, where Claude Code and Codex read the skills of the whole machine, the same one the two install commands give
- AG23 `ynote set` puts a note at a place with `--at`, sizes it with `--size`, and refuses a size under the least a note is, and `ynote info` says where it is and how large, with the work area of its screen
- AG24 `ynote set --snap` puts a note in a column or a corner of the screen, as Alt and the arrows do
- AG25 Notes that `ynote new` makes are 420 by 340 and line up, each right of the one before, the first beside the note last in use, none over another
- AG26 `ynote new` takes `--size`, `--snap`, and `--beside` another note
- AG27 A note that `ynote new` makes, when no note of Ynote is open, shows in front of the window in use, which keeps the focus (GNOME)
- AG28 `ynote select` lights a place in a note and scrolls to it without taking the focus, as `ynote current` reads it back selected, asks for `--nth` when the text is in several places, runs to the end of `--to`, and says when the text is not there
- AG29 `ynote wait` shows a reply box below the note's text, under its `--ask` question, without taking the focus; what is written there, pasted as text, with Shift+Enter for a new line, Enter sends, and the box goes
- AG30 A reply carries what was selected in the note when the box was clicked, lit while the user writes, unless they leave it out
- AG31 A choice of `ynote wait --choices` is a button in the reply box that sends the reply at once, with what was written, and goes with the box; a box ticked in the note is the note's own and sends nothing, but shows among the changes with the lines the user added and after which line; an edit `ynote` makes meanwhile is not the user's
- AG32 A wait ends unanswered, the box gone, when its `--timeout` is up or the user hides the note; a second wait on the same note is refused
- AG33 A small or collapsed note waited on is expanded and grown, so its reply box, Send, and the choices show wholly inside it, the question cut short
- AG34 `ynote screens` lists the monitors left to right with their work areas, `ynote info` says which one a note is on, and `--screen N` puts a note on one, with `--snap` in its column or corner, staying there however often it is given, and `--at` from its top left (GNOME, two monitors)
- AG35 The reply box of `ynote wait` takes room from the text without hiding what the user was reading: a note scrolled to its end stays at its end as the box comes up and as what is written makes it taller, and what an agent pointed at stays in view
- AG36 An image selected goes with a reply to `ynote wait` as the image's Markdown, and the line above the box names it, `[image name]`, as it has no text to show
- AG37 A wait has no time limit unless `--timeout` gives one, and ends, the box gone, when the command that waits is stopped, so the note can be waited on again
- AG38 A note scrolls to what a command last wrote in it, below or above what is in view: to all of it, or to its start when it is taller than the note; in a closed expand, to the expand, which stays closed
- AG38b A note the user is writing in stays where they write as a command writes elsewhere in it

## TB. The toolbar

- TB1 Toolbar, in the note menu, hides the bottom bar of every note, hidden notes' and new notes' too, and is kept in settings.json
- TB2 Notes open without it once it is off; Toolbar again brings every note's back, with every tool that fits
- TB5 Without the toolbar, Ctrl+F finds and / inserts, as the bar's find and ＋ did
- TB6 A collapsed note expands still without the toolbar

---

## Left out of the tests

| Behavior | Why |
| --- | --- |
| A15, on an X server with no primary monitor | The containers' X server has a primary monitor: the test needs an X server of its own. |
| W2, Ctrl+C in a Run's terminal | The fake terminal the tests use takes no keys. |
| An edit by `ynote` refused when the note was typed in after it was read | The typing would have to land between the command reading the note and the page making the edit, a few milliseconds the test cannot aim at. |
| B16, a click on Help's project opens it | It matters too little: one path, which Ynote's other links prove (J2). |
| T20b, Ctrl+C copies what is selected in Help | It matters too little: one key on a page that only shows text. |
| D9, panels left out of the work area | The headless desktop has no panel. |
| D9, a note saved off every monitor opens on one | The headless desktop keeps a window on screen itself, so a test passes without Ynote's part. |
