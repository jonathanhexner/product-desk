# spec-004 updates

## 2026-12-18 — built

The owner asked for a visual home screen and chose "just do it". Built on `feat/home-screen`; 287 tests pass (3 new browser tests).

### How it was verified

| Claim | Evidence |
|---|---|
| Board, list tiles, a card opens its document, Home button comes back | `tests/e2e/test_home_e2e.py::test_home_shows_board_lists_and_actions` |
| An action on the home screen starts the chat's action | `tests/e2e/test_home_e2e.py::test_home_action_starts_the_chat_action` |
| Lane keywords on statuses like the real ones in the owner's projects | `tests/e2e/test_home_e2e.py::test_home_lane_keywords` |
| Works on real projects | real: the desk with the owner's three projects (phone channel off), 1500 px light and dark, 420 px: tiles "56 of 128 done" (Albumify), "3 of 5 done" (product-desk), "73 of 91 done" (Trip Notebook); Albumify Roadmap board 1 planned / 8 in progress / 0 in review / 6 done / 1 parked; no page errors |
| Existing behaviour kept | full suite: 287 passed |

Found and fixed during the real check: cards and project tiles shrank to a sliver inside the scrolling pane (flex children shrinking); a side column squeezed the lanes, so sessions and actions moved into the row of tiles.
