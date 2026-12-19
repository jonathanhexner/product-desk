# Documents, navigator and views

```mermaid
flowchart LR
  Y[".desk/desk.yaml navigator:"] --> N["navigator.build"]
  N --> RD["readers: md_table · md_headings ·<br/>checkboxes · spec_glob · runs · views"]
  RD --> NAV["/api/nav items<br/>label · path · status · warning"]
  V["arch/views.yaml"] --> VW["views: index, stale check,<br/>generate: py-classes, py-deps, json-schema"]
  VW --> RD
  D["documents.DocumentService<br/>md rendered, html sandboxed"] --> DOC["/api/doc"]
  W["watcher.FileWatcher<br/>poll 1 s, own-write marks"] --> HUB["hub: files event"]
```
