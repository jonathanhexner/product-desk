# Classes of the new modules (generated)

_Generated from the code by `python -m product_desk.views generate`; do not edit by hand._

```mermaid
classDiagram
  direction TB
  class StatusError {
  }
  class Stage {
    +label
    +state
    +note
  }
  class NextStep {
    +who
    +what
    +when
    +ask
    +asked
    +priority
  }
  class Option {
    +id
    +label
    +detail
    +recommended
    +implications
  }
  class Decision {
    +id
    +question
    +why
    +options
    +allow_other
    +answer
    +asked
    +priority
  }
  class Item {
    +text
    +state
  }
  class Detail {
    +title
    +summary
    +state
    +items
  }
  class Link {
    +label
    +href
  }
  class FeatureView {
    +kind
    +title
    +file
    +href
    +new
    +highlight
  }
  class Shot {
    +file
    +caption
    +at
  }
  class Event {
    +at
    +what
  }
  class Ref {
    +label
    +file
    +href
  }
  class Number {
    +label
    +value
    +note
  }
  class Impact {
    +product
    +engineering
    +business
  }
  class Brief {
    +ask
    +problem
    +background
    +context
    +numbers
    +impact
    +risks
    +key_view
  }
  class FeatureStatus {
    +id
    +title
    +headline
    +updated
    +step
    +stages
    +now
    +next
    +decisions
    +details
    +links
    +prd
    +brief
    +views
    +shots
    +history
  }
  class Answer {
    +choice
    +note
    +at
  }
  class AnswerIn {
    +project
    +decision
    +choice
    +note
  }
  class StatusStore {
    +__init__(root, status_dir)
    +ids()
    +load(fid)
    +answers(fid)
    +answered(fid, status)
    +answer(fid, decision, choice, note)
  }
  class FeatureSummary {
    +id
    +title
    +headline
    +updated
    +step
    +waiting
    +error
  }
  class StatusList {
    +features
    +lifecycle
  }
  class FeaturePage {
    +status
    +answers
    +lifecycle
  }
  class ViewsError {
  }
  class ModuleSpec {
    +id
    +title
    +paths
    +subsystem
  }
  class Generator {
    +kind
    +paths
    +models
  }
  class ViewSpec {
    +id
    +title
    +kind
    +file
    +modules
    +features
    +checked
    +generate
  }
  class ViewsIndex {
    +modules
    +views
    +load(root, index)
    +save(root, index)
    +module(mid)
  }
  class PhoneError {
  }
  class Tailnet {
    +host
    +login
  }
```
