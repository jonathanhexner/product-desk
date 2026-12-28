# spec-011 — Claude's chat replies show as formatted text

**Status:** Code Review · owner: "fix the markdown in chat replies too" (2026-12-28)

## 1. Objective
Claude's replies in the desk chat show bold, lists, code, headings, links and tables as formatted text instead of
raw marks like `**bold**`, on the phone and the PC, while the reply streams in. Nothing in a reply can run as code.

## 2. Requirements

| # | Status | Requirement | How we know it works |
|---|---|---|---|
| R1 | ● | Bold, italic, inline code, headings, bullet and numbered lists, quotes, rules and code blocks show formatted | `tests/e2e/test_desk_e2e.py::test_reply_markdown_is_formatted_and_safe` |
| R2 | ● | Tables show as tables and scroll sideways inside the chat, never the page, at 390 px | `tests/e2e/test_desk_e2e.py::test_reply_markdown_is_formatted_and_safe` |
| R3 | ● | Links open in a new tab; only http(s) links become links | same test |
| R4 | ● | HTML in a reply shows as text and never runs (built from DOM nodes, never innerHTML) | same test (an `<img onerror>` stays text) |
| R5 | ● | Formatting holds while the reply streams in pieces, and for replies from a saved session | same test (marks split across chunks); `test_chat_stream_and_approval` still passes |

**Definition of done:** R1-R5 ●, all tests pass, live desk restarted.

## 3. Plan

```mermaid
flowchart TB
  A["desk.js: mdRender(box, text), mdInline(parent, s)"] --> B["desk.js chatEvent: bubble keeps raw text, re-renders per frame"]
  B --> C["index.html CSS: #log .claude md styles"] --> D["tests/e2e/test_desk_e2e.py"] --> E{{"R1 R2 R3 R4 R5"}}
```

## 3a. Architecture

```mermaid
flowchart LR
  SRV["Desk server"] -- "WebSocket: text chunks" --> JS["desk.js chatEvent"]
  JS -- "raw text so far" --> MD["mdRender: DOM nodes only"] --> LOG["#log .claude bubble"]
```

## 4. Class diagram

```mermaid
classDiagram
  direction TB
  class desk_js {
    <<page>>
    ✚ mdRender(box, text)
    ✚ mdInline(parent, s)
    ✎ chatEvent(m)
  }
  style desk_js fill:#FFF1D6,stroke:#C98A1B
```

## 4a. Code sketches

```python
# sketch, not final (JavaScript in desk.js, shown as Python-like pseudocode)
def md_render(box: "Element", text: str) -> None:
    """Clear box; per block (fence, heading, list, quote, table, rule, paragraph) append DOM nodes built with textContent."""
```

```python
# sketch, not final
def md_inline(parent: "Element", s: str) -> None:
    """`code`, **bold**, *italic*, [text](https://...) and bare https:// links; everything else is a text node."""
```

## 5. New files

| File | Class | Responsibility | Methods | Attributes | Status |
|---|---|---|---|---|---|
| – | – | – | – | – | – |

## 6. Modified files

| File | Class / function | Today | After this spec | Req | Status |
|---|---|---|---|---|---|
| `product_desk/static/desk.js` | `chatEvent`, new `mdRender`, `mdInline` | reply is plain text | reply is formatted from DOM nodes | R1-R5 | ● |
| `product_desk/static/index.html` | `#log .claude` CSS | `white-space: pre-wrap` | styles for lists, code, tables | R1, R2 | ● |
| `tests/e2e/test_desk_e2e.py` | new test | – | R1-R5 | R1-R5 | ● |

## Decisions (taken, reversible)
- A small built-in formatter instead of a library from a CDN: the chat works offline and the page loads nothing new;
  DOM nodes only, so no sanitizer is needed.
- `_underscores_` stay as typed (file names like `my_file_name` are common in replies); `*italic*` works.

## Risks
- An unusual markdown form shows as plain text, as it does today.

## Non-goals
- Images, nested lists deeper than one level, footnotes.
