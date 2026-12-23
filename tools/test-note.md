# Ynote test note
A paragraph with **bold**, `inline code`, and **`bold code`**, and Korean: 한글 문장에 **굵게**.
`inline code that wraps, with Korean 테스트: ynote --open-note "테스트" --with-a-long-option-name --and-another-one-to-wrap --past-the-right-edge-of-a-wide-note --so-that-it-goes-on-below`
`hi`
`hello`

# A heading with Bold on: **bolder 더 굵게**

# Lists
- First item
- Second item, with a line break (Shift+Enter)
  and its second line
  - Indented item
    - Indented further
- [ ] A to-do
- [x] A done to-do

1. First step
2. Second step
   1. A nested step
3. Third step

# Quote
> First line of a quote
> Second line, with **bold**

# Code block
```
def hello():
    print("hi")
```
```bash
echo "a line long enough to scroll sideways, its scrollbar below the last line, not over it" && ls -la /var/log
ls
```

Code blocks with a title: the first open, with its head and chevron; the second collapsed, one row with Run and Copy (hover a block with no title: Collapse block). Arrows go over the collapsed one, Backspace after it selects it first, and Ctrl+F for **board-flash** opens it.
```bash title="Build the image"
make -j8 && echo build ok
```
```bash title="Flash a board" collapsed
echo board-flash --board a --image rootfs.img
```
```bash title="한글 제목 접힘" collapsed
echo 한글 제목은 접혀도 보입니다
```

# Links
An address: https://example.com/docs/page?x=1, one whole chip, Left and Right go over it, and a question mark ending one stays: https://example.com/edit?
Text of its own: [the Ynote project](https://github.com/vacu9708/ynote), and 한글 사이의 [링크 텍스트](https://example.com/ko) 링크.
A file: [hostname](file:///etc/hostname), and a folder: [applications](file:///usr/share/applications/), with Korean before and after: 앞[폴더](file:///usr/share/)뒤.
A note: type [[ for the list of notes; [[test note]] typed whole links to this note. Link to note, in ＋ or the / menu, writes nothing until a note is chosen.

# Emoji and dates
Emoji 😀 🚀 ✅ and a date 2026-12-02 typed with // at a word's start.

---
# Table


| Name | Description | State |
| --- | --- | --- |
| **Bold name** | First line<br>second line<br>third line | `done` |
| Pipe | an escaped pipe, as in a \| b | `x \| y` |
| Long cell | This cell is long on purpose, to see the column shrink to fit the note and its text wrap. 한글도 섞어서 줄바꿈을 봅니다. | Beside empty |
| Empty cell |  | End |


<details open>
<summary>A table in an open expand</summary>

| Key | Does |
| --- | --- |
| Tab | Next cell |
| Esc | Out of the table |

</details>

<details>
<summary>A folded expand: search for banana</summary>

Pasted folded. Searching for **banana** should show it open.


| Fruit | Color |
| --- | --- |
| Banana | Yellow |

</details>

<details open>
<summary>Two expands side by side: Left at this title's start makes a line above</summary>

```
git clone https://example.com/toolchain.git
```

</details>

<details open>
<summary>Enter on a title folds or opens it</summary>

Copying lines in here, or a word of the code above, copies them alone.

</details>

Last line: the text below a table is drawn where it is.
