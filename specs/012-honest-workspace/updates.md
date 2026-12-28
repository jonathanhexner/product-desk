# spec-012 updates

## 2026-12-28: built and checked on the owner's real projects

Owner, after checking on the PC: Albumify showed "8 PRDs in progress, 24 specs in progress"; Trip Notebook showed 8
items to decide; no dates; no priority; turns showed a dollar cost; architecture and reports were hard to reach.

What was really going on:
- **Trip Notebook "8 to decide"**: 5 had been answered the day before. The answers were
  written into the plan text, not recorded on the decisions, so the desk kept counting them. The phone test was
  listed in two features. The owner answered one more on the page while this was built. Now: 1 item.
- **Albumify "24 in progress"**: the folder the owner opened is an older copy with no commit since 7 Nov.
  Its specs' status lines were never closed (some from May). The roadmap repeats 8 of them, so they counted twice.
  The live work is in another copy registered as its own project: 13 specs changed there in the last 30 days.
- **The dollar figure**: the desk removes API keys before every turn (`scrub_credentials`) and warns if a key is
  used; turns run on the subscription. The SDK's `total_cost_usd` is what API prices would charge.

Fixes: `answer`, `asked`, `priority` on decisions and steps; notices sorted and dated with "Do first"; specs read from
the repo with git dates, stalled after 30 days, counted once; a spec page of numbers and diagrams; a library per
project; the cost label; the folder's own last change with a warning when it is old. Trip Notebook's two status
files corrected (backups `*.bak-2026-12-28` next to them; they are not in git).

### How it was verified

| Claim | Evidence |
|---|---|
| Answered in chat stops counting, on the list and the feature page | `tests/test_honest.py::test_answered_in_status_file_is_not_a_notice` |
| Dates, priority order, odd priority clamped | `tests/test_honest.py::test_notices_have_since_and_sort_by_priority`; `tests/e2e/test_honest_e2e.py::test_needs_you_has_dates_and_do_first` |
| Specs read: status, requirements, diagrams, date | `tests/test_honest.py::test_spec_items_read_status_requirements_and_date` |
| Stalled after 30 days by git date; done never stalls | `tests/test_honest.py::test_stalled_specs_are_split_from_active`; e2e `test_project_shows_stalled_specs_folded_and_a_spec_as_diagrams` |
| Board: Stalled lane, one count per spec | `tests/e2e/test_honest_e2e.py::test_board_counts_once_and_shows_stalled` |
| Library | `tests/test_honest.py::test_library_lists_views_plans_and_dated_reports`; e2e `test_library_shows_architecture_roadmap_and_reports` |
| Agent conventions | `tests/test_honest.py::test_agent_context_names_answer_asked_priority` |
| Cost label | `tests/e2e/test_desk_e2e.py::test_chat_stream_and_approval` |
| Real projects | preview desk on port 8795 against the owner's projects: Albumify shows the 7 Nov warning, 0 in flight, 56 stalled; Albumify (live) 13 in flight; Trip Notebook 1 for you |
| Whole suite | 407 passed |

Drafts (status Draft / Planned) changed in the last 30 days fold under "Planned", not "In flight": written, not being built.
