# spec-005 updates

## 2026-12-20 — parts 1 and 2 built

The owner answered 25 questions (fp1-3, r1-r25), installed Tailscale on the PC and the phone and enabled Serve.
Built on `feat/phone-desk`, committed locally; 325 tests pass.

### How it was verified

| Claim | Evidence |
|---|---|
| Phone access only for the owner's devices | `tests/test_phone.py` (15 tests); real: `https://desktop-…ts.net` returns the page and the status API through `tailscale serve`, the local port still answers 127.0.0.1 only |
| Tailscale on Windows connects from the tailnet address, not 127.0.0.1 | real: a probe server behind `tailscale serve` saw client `100.95.x.x`, `Tailscale-User-Login` set; guard fixed and tested (`test_tailnet_address_with_owner_login_is_allowed`) |
| Phone layout | `tests/e2e/test_phone_e2e.py`, `test_desk_e2e.py::test_phone_width_has_no_side_scroll`; real: screenshots at 412 px, width 412, no page errors |
| Feature page and answers | `tests/test_status.py` (11 tests), e2e above; real: a real trip-notebook feature page at 412 px |
| Views | `tests/test_views.py` (9 tests); real: product-desk's 19 views, `views check` current after stamp; a change to `desk.js` made the two page views stale as expected |
| Existing behaviour kept | full suite: 325 passed |

Found and fixed: the tab bar inherited the navigator's `nav` styles (stacked vertically); a test copy of the desk
polled the owner's Telegram bot at the same time as the real desk (test copies now run with Telegram off);
wide mermaid diagrams were unreadable at phone width (now natural size with sideways scroll).
