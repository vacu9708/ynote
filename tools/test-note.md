# Ynote test note
A paragraph with **bold** and `inline code`, and Korean: 한글 문장에 **굵게**.
`inline code that wraps, with Korean 테스트: ynote --open-note "테스트" --with-a-long-option-name --and-another-one-to-wrap --past-the-right-edge-of-a-wide-note --so-that-it-goes-on-below`
`hi`
`hello`

# A heading with Bold on: **bolder 더 굵게**

# Lists
- First item
- Second item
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

Last line: the text below a table is drawn where it is.
