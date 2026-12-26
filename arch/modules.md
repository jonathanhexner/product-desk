# Module dependencies (generated)

_Generated from the code by `python -m product_desk.views generate`; do not edit by hand._

```mermaid
flowchart LR
  server["Server and guard"]
  phone["Phone access"]
  config["Projects, desk.yaml and prefs"]
  navigator["Navigator and readers"]
  documents["Documents and file watch"]
  chat["Chat with the agent"]
  actions["One-click actions"]
  personas["Personas"]
  review["Feedback and code review"]
  status["Feature pages"]
  views["Architecture views"]
  channels["Telegram channel"]
  voice["Voice door (ChatGPT)"]
  workspace["Owner's workspace"]
  pipeline["Persona pipeline"]
  page["The desk page"]
  actions --> chat
  actions --> config
  channels --> config
  chat --> channels
  chat --> config
  chat --> documents
  chat --> review
  chat --> server
  chat --> status
  chat --> views
  chat --> workspace
  documents --> chat
  documents --> config
  documents --> navigator
  documents --> review
  documents --> server
  navigator --> config
  navigator --> views
  personas --> chat
  personas --> config
  personas --> documents
  pipeline --> chat
  pipeline --> config
  review --> chat
  review --> config
  review --> documents
  review --> navigator
  server --> actions
  server --> channels
  server --> chat
  server --> config
  server --> documents
  server --> personas
  server --> phone
  server --> review
  server --> status
  server --> workspace
  status --> config
  voice --> config
  voice --> phone
  voice --> status
  workspace --> chat
  workspace --> config
  workspace --> personas
  workspace --> status
  workspace --> views
```
