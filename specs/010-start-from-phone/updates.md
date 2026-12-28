# spec-010 updates

## 2026-12-28: built, tried by ten testers, three-plus apps built through it

Owner: "this has been going on long enough... have 10 people try it out... develop 3 simple apps and verify you can.
just get it shipped already." Tailscale stays the phone path.

Round 1 (test desk, phone size, owner script): Tip Splitter built in 91 s with 4 approvals, opened via "Open app",
math checked. Packing List built. Interval Timer lost to the first-message race (below).

Ten tester agents (owner, product lead, impatient, QA, accessibility, careful approver, two-project juggler, small
phone / landscape, security, morning "needs you" loop) used one test desk at the same time. What they found, and what was done:

| Finding | Testers | Done |
|---|---|---|
| The idea went to the previously open project's chat (the old socket was still open) | t1 t2 t3 t6 t7 t8 | `DeskChat.send` waits for the new project's own socket |
| Dot files readable through Windows short names (`GIT~1/config`) | t9 | judge the resolved path; test |
| A built app's page could call the desk's API (same origin) | t9 | guard refuses browser requests from `/app/` pages or with a hidden Referer; test |
| Names like `yes`, `*x`, newlines broke desk.yaml; `CON`/`NUL` gave a wrong error | t9 | yaml.safe_dump, reserved names refused, folder removed on failure; tests |
| 4-9 approval cards per build, written as raw shell | t1 t2 t3 t4 t6 | `check_app` command + plain git trusted by desk.yaml `allow_commands`; cards lead with a plain sentence |
| Developer buttons and personas on a small app's chat; 9-step lifecycle | t1 t10 | new apps: no actions, no personas, 6-step lifecycle |
| Built apps have no dark mode | t5 | CLAUDE.md asks for it; `check_app` fails without it |
| "Open app" before anything exists showed raw JSON | t4 t5 t8 | the button appears once index.html exists |
| A long name made the page 495 px wide; tabs unreachable | t2 t7 t8 t10 | names wrap |
| Landscape phone got the desktop layout | t8 | phone layout also at height <= 500 px on touch |
| Message sent while Claude works was lost | t10 | it stays in the box with a plain note |
| No Open app on the feature page | t10 | added |
| Double tap on Create showed "already exists"; the error showed a folder path | t4 | one create, plain words |
| Status chip said "working" while an approval waited | t4 | "waiting for you" |

Round 2 (fresh desk, fixed code): Interval Timer, Packing List and Tip Splitter built at the same time from three phone
sessions: 59-69 s each, 1 approval each (the git save), every app opened with its own title, no side scroll, no
errors, no cross-talk. Round 3 (production-like paths): Habit Tracker 60 s, check passed light and dark; Water Log
60 s, **0 approvals**, check passed, work committed.

Not done (later): chat shows raw markdown (`**bold**`); "Needs you" mixes all projects; a waiting approval in another
project isn't badged live; Stop is easy to miss. `test_render_needs_ok_on_page` is flaky (1 in 3), unrelated.

### How it was verified

| Claim | Evidence |
|---|---|
| New app makes repo, desk.yaml, CLAUDE.md, selects it | `tests/test_starter.py::test_new_project_makes_repo_desk_yaml_and_selects_it` |
| Idea goes to the new project, not the open one | `tests/e2e/test_starter_e2e.py::test_new_app_idea_goes_to_the_new_project_and_open_app_follows`; real: round 2, three at once |
| Open app serves the app, never dot files or short names | `tests/test_starter.py::test_open_app_serves_index_and_files_but_never_dot_files`, `::test_dot_folders_stay_hidden_under_windows_short_names` |
| App pages can't reach the desk API | `tests/test_starter.py::test_a_built_app_page_cannot_reach_the_desk_api` |
| Trusted commands run without a card; chains, pipes, substitution ask | `tests/test_starter.py::test_trusted_commands_run_without_a_card_but_chains_and_pipes_still_ask` |
| Odd and reserved names | `tests/test_starter.py::test_odd_names_make_a_valid_desk_yaml`, `::test_reserved_windows_names_get_a_plain_error_and_no_folder` |
| Whole suite | 348 unit + 48 browser tests pass; views check passes |
