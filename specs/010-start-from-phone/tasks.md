# spec-010 tasks

- [x] T1 `starter.py`: create_project (folder, git, desk.yaml, CLAUDE.md), slug, apps_root (R1, R2)
- [x] T2 `/app/<id>/` serves the app folder; no dot files, no short-name tricks, nothing outside (R4)
- [x] T3 desk.yaml `app`, `permission_mode`, `allow_commands`; project mode wins over prefs (R5)
- [x] T4 workspace: + New app card, Open app (only when built), 💬 Chat; DeskChat waits for the new project's socket (R1, R3, R6)
- [x] T5 `PRODUCT_DESK_HOME`, `PRODUCT_DESK_APPS` for test copies (R7)
- [x] T6 guard: a built app's page can't call the desk's API or documents (risk from the security tester)
- [x] T7 `check_app`: one command Claude runs to check a new app at phone size, light and dark; trusted so it needs no card
- [x] T8 shell cards lead with Claude's plain sentence; the command behind "Show command"
- [x] T9 three apps built by the owner script; ten testers; fixes from their findings (R8, R9)
- [x] T10 round 2 on the fixed code; restart the live desk
- [ ] T11 owner tries it from the phone
