# Data contracts (generated)

_Generated from the code by `python -m product_desk.views generate`; do not edit by hand._

## FeatureStatus

`product_desk.status:FeatureStatus`

```json
{
  "$defs": {
    "Brief": {
      "description": "The decision brief on top of the feature page (spec-009 R11): what a CEO or head of engineering reads first.",
      "properties": {
        "ask": {
          "default": "",
          "title": "Ask",
          "type": "string"
        },
        "problem": {
          "default": "",
          "title": "Problem",
          "type": "string"
        },
        "background": {
          "items": {
            "type": "string"
          },
          "title": "Background",
          "type": "array"
        },
        "context": {
          "items": {
            "$ref": "#/$defs/Ref"
          },
          "title": "Context",
          "type": "array"
        },
        "numbers": {
          "items": {
            "$ref": "#/$defs/Number"
          },
          "title": "Numbers",
          "type": "array"
        },
        "impact": {
          "$ref": "#/$defs/Impact"
        },
        "risks": {
          "items": {
            "type": "string"
          },
          "title": "Risks",
          "type": "array"
        },
        "key_view": {
          "default": "",
          "title": "Key View",
          "type": "string"
        }
      },
      "title": "Brief",
      "type": "object"
    },
    "Decision": {
      "properties": {
        "id": {
          "pattern": "^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$",
          "title": "Id",
          "type": "string"
        },
        "question": {
          "title": "Question",
          "type": "string"
        },
        "why": {
          "default": "",
          "title": "Why",
          "type": "string"
        },
        "options": {
          "items": {
            "$ref": "#/$defs/Option"
          },
          "title": "Options",
          "type": "array"
        },
        "allow_other": {
          "default": true,
          "title": "Allow Other",
          "type": "boolean"
        },
        "answer": {
          "default": "",
          "title": "Answer",
          "type": "string"
        },
        "asked": {
          "default": "",
          "title": "Asked",
          "type": "string"
        },
        "priority": {
          "default": 2,
          "maximum": 3,
          "minimum": 1,
          "title": "Priority",
          "type": "integer"
        }
      },
      "required": [
        "id",
        "question"
      ],
      "title": "Decision",
      "type": "object"
    },
    "Detail": {
      "properties": {
        "title": {
          "title": "Title",
          "type": "string"
        },
        "summary": {
          "default": "",
          "title": "Summary",
          "type": "string"
        },
        "state": {
          "default": "todo",
          "enum": [
            "done",
            "now",
            "todo",
            "warn",
            "parked"
          ],
          "title": "State",
          "type": "string"
        },
        "items": {
          "items": {
            "$ref": "#/$defs/Item"
          },
          "title": "Items",
          "type": "array"
        }
      },
      "required": [
        "title"
      ],
      "title": "Detail",
      "type": "object"
    },
    "Event": {
      "description": "Something that happened to the feature, for the project timeline (spec-009 R1).",
      "properties": {
        "at": {
          "title": "At",
          "type": "string"
        },
        "what": {
          "title": "What",
          "type": "string"
        }
      },
      "required": [
        "at",
        "what"
      ],
      "title": "Event",
      "type": "object"
    },
    "FeatureView": {
      "description": "One view of a feature (spec-009 R6): a diagram of its own (`new`), or a project view with its parts marked.",
      "properties": {
        "kind": {
          "default": "other",
          "enum": [
            "mock",
            "system",
            "subsystem",
            "flow",
            "sequence",
            "classes",
            "tests",
            "state",
            "data",
            "contract",
            "other"
          ],
          "title": "Kind",
          "type": "string"
        },
        "title": {
          "default": "",
          "title": "Title",
          "type": "string"
        },
        "file": {
          "default": "",
          "title": "File",
          "type": "string"
        },
        "href": {
          "default": "",
          "title": "Href",
          "type": "string"
        },
        "new": {
          "default": true,
          "title": "New",
          "type": "boolean"
        },
        "highlight": {
          "items": {
            "type": "string"
          },
          "title": "Highlight",
          "type": "array"
        }
      },
      "title": "FeatureView",
      "type": "object"
    },
    "Impact": {
      "properties": {
        "product": {
          "default": "",
          "title": "Product",
          "type": "string"
        },
        "engineering": {
          "default": "",
          "title": "Engineering",
          "type": "string"
        },
        "business": {
          "default": "",
          "title": "Business",
          "type": "string"
        }
      },
      "title": "Impact",
      "type": "object"
    },
    "Item": {
      "properties": {
        "text": {
          "title": "Text",
          "type": "string"
        },
        "state": {
          "default": "todo",
          "enum": [
            "done",
            "now",
            "todo",
            "warn",
            "parked"
          ],
          "title": "State",
          "type": "string"
        }
      },
      "required": [
        "text"
      ],
      "title": "Item",
      "type": "object"
    },
    "Link": {
      "properties": {
        "label": {
          "title": "Label",
          "type": "string"
        },
        "href": {
          "title": "Href",
          "type": "string"
        }
      },
      "required": [
        "label",
        "href"
      ],
      "title": "Link",
      "type": "object"
    },
    "NextStep": {
      "properties": {
        "who": {
          "default": "claude",
          "enum": [
            "you",
            "claude",
            "other"
          ],
          "title": "Who",
          "type": "string"
        },
        "what": {
          "title": "What",
          "type": "string"
        },
        "when": {
          "default": "",
          "title": "When",
          "type": "string"
        },
        "ask": {
          "default": "",
          "enum": [
            "",
            "decision",
            "look",
            "try",
            "merge",
            "stuck",
            "prd",
            "other"
          ],
          "title": "Ask",
          "type": "string"
        },
        "asked": {
          "default": "",
          "title": "Asked",
          "type": "string"
        },
        "priority": {
          "default": 2,
          "maximum": 3,
          "minimum": 1,
          "title": "Priority",
          "type": "integer"
        }
      },
      "required": [
        "what"
      ],
      "title": "NextStep",
      "type": "object"
    },
    "Number": {
      "properties": {
        "label": {
          "title": "Label",
          "type": "string"
        },
        "value": {
          "title": "Value",
          "type": "string"
        },
        "note": {
          "default": "",
          "title": "Note",
          "type": "string"
        }
      },
      "required": [
        "label",
        "value"
      ],
      "title": "Number",
      "type": "object"
    },
    "Option": {
      "properties": {
        "id": {
          "pattern": "^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$",
          "title": "Id",
          "type": "string"
        },
        "label": {
          "title": "Label",
          "type": "string"
        },
        "detail": {
          "default": "",
          "title": "Detail",
          "type": "string"
        },
        "recommended": {
          "default": false,
          "title": "Recommended",
          "type": "boolean"
        },
        "implications": {
          "items": {
            "type": "string"
          },
          "title": "Implications",
          "type": "array"
        }
      },
      "required": [
        "id",
        "label"
      ],
      "title": "Option",
      "type": "object"
    },
    "Ref": {
      "properties": {
        "label": {
          "title": "Label",
          "type": "string"
        },
        "file": {
          "default": "",
          "title": "File",
          "type": "string"
        },
        "href": {
          "default": "",
          "title": "Href",
          "type": "string"
        }
      },
      "required": [
        "label"
      ],
      "title": "Ref",
      "type": "object"
    },
    "Shot": {
      "properties": {
        "file": {
          "title": "File",
          "type": "string"
        },
        "caption": {
          "default": "",
          "title": "Caption",
          "type": "string"
        },
        "at": {
          "default": "",
          "title": "At",
          "type": "string"
        }
      },
      "required": [
        "file"
      ],
      "title": "Shot",
      "type": "object"
    },
    "Stage": {
      "properties": {
        "label": {
          "title": "Label",
          "type": "string"
        },
        "state": {
          "default": "todo",
          "enum": [
            "done",
            "now",
            "todo",
            "warn",
            "parked"
          ],
          "title": "State",
          "type": "string"
        },
        "note": {
          "default": "",
          "title": "Note",
          "type": "string"
        }
      },
      "required": [
        "label"
      ],
      "title": "Stage",
      "type": "object"
    }
  },
  "description": "The contract the agent writes (schema version 1).",
  "properties": {
    "id": {
      "default": "",
      "pattern": "^$|^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$",
      "title": "Id",
      "type": "string"
    },
    "title": {
      "title": "Title",
      "type": "string"
    },
    "headline": {
      "default": "",
      "title": "Headline",
      "type": "string"
    },
    "updated": {
      "default": "",
      "title": "Updated",
      "type": "string"
    },
    "step": {
      "anyOf": [
        {
          "type": "integer"
        },
        {
          "type": "null"
        }
      ],
      "default": null,
      "title": "Step"
    },
    "stages": {
      "items": {
        "$ref": "#/$defs/Stage"
      },
      "title": "Stages",
      "type": "array"
    },
    "now": {
      "default": "",
      "title": "Now",
      "type": "string"
    },
    "next": {
      "items": {
        "$ref": "#/$defs/NextStep"
      },
      "title": "Next",
      "type": "array"
    },
    "decisions": {
      "items": {
        "$ref": "#/$defs/Decision"
      },
      "title": "Decisions",
      "type": "array"
    },
    "details": {
      "items": {
        "$ref": "#/$defs/Detail"
      },
      "title": "Details",
      "type": "array"
    },
    "links": {
      "items": {
        "$ref": "#/$defs/Link"
      },
      "title": "Links",
      "type": "array"
    },
    "prd": {
      "default": "",
      "title": "Prd",
      "type": "string"
    },
    "brief": {
      "anyOf": [
        {
          "$ref": "#/$defs/Brief"
        },
        {
          "type": "null"
        }
      ],
      "default": null
    },
    "views": {
      "items": {
        "$ref": "#/$defs/FeatureView"
      },
      "title": "Views",
      "type": "array"
    },
    "shots": {
      "items": {
        "$ref": "#/$defs/Shot"
      },
      "title": "Shots",
      "type": "array"
    },
    "history": {
      "items": {
        "$ref": "#/$defs/Event"
      },
      "title": "History",
      "type": "array"
    }
  },
  "required": [
    "title"
  ],
  "title": "FeatureStatus",
  "type": "object"
}
```

## Answer

`product_desk.status:Answer`

```json
{
  "properties": {
    "choice": {
      "maxLength": 2000,
      "title": "Choice",
      "type": "string"
    },
    "note": {
      "default": "",
      "maxLength": 4000,
      "title": "Note",
      "type": "string"
    },
    "at": {
      "default": "",
      "title": "At",
      "type": "string"
    }
  },
  "required": [
    "choice"
  ],
  "title": "Answer",
  "type": "object"
}
```

## ViewsIndex

`product_desk.views:ViewsIndex`

```json
{
  "$defs": {
    "Generator": {
      "additionalProperties": false,
      "properties": {
        "kind": {
          "enum": [
            "py-classes",
            "py-deps",
            "json-schema"
          ],
          "title": "Kind",
          "type": "string"
        },
        "paths": {
          "items": {
            "type": "string"
          },
          "title": "Paths",
          "type": "array"
        },
        "models": {
          "items": {
            "type": "string"
          },
          "title": "Models",
          "type": "array"
        }
      },
      "required": [
        "kind"
      ],
      "title": "Generator",
      "type": "object"
    },
    "ModuleSpec": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "title": "Id",
          "type": "string"
        },
        "title": {
          "default": "",
          "title": "Title",
          "type": "string"
        },
        "paths": {
          "items": {
            "type": "string"
          },
          "title": "Paths",
          "type": "array"
        },
        "subsystem": {
          "default": "",
          "title": "Subsystem",
          "type": "string"
        }
      },
      "required": [
        "id",
        "paths"
      ],
      "title": "ModuleSpec",
      "type": "object"
    },
    "ViewSpec": {
      "additionalProperties": false,
      "properties": {
        "id": {
          "title": "Id",
          "type": "string"
        },
        "title": {
          "title": "Title",
          "type": "string"
        },
        "kind": {
          "default": "other",
          "enum": [
            "prd",
            "mock",
            "system",
            "subsystem",
            "flow",
            "sequence",
            "class",
            "modules",
            "contract",
            "state",
            "data",
            "deploy",
            "deps",
            "adr",
            "tests",
            "pipeline",
            "results",
            "delta",
            "other"
          ],
          "title": "Kind",
          "type": "string"
        },
        "file": {
          "title": "File",
          "type": "string"
        },
        "modules": {
          "items": {
            "type": "string"
          },
          "title": "Modules",
          "type": "array"
        },
        "features": {
          "items": {
            "type": "string"
          },
          "title": "Features",
          "type": "array"
        },
        "checked": {
          "default": "",
          "title": "Checked",
          "type": "string"
        },
        "generate": {
          "anyOf": [
            {
              "$ref": "#/$defs/Generator"
            },
            {
              "type": "null"
            }
          ],
          "default": null
        }
      },
      "required": [
        "id",
        "title",
        "file"
      ],
      "title": "ViewSpec",
      "type": "object"
    }
  },
  "additionalProperties": false,
  "properties": {
    "modules": {
      "items": {
        "$ref": "#/$defs/ModuleSpec"
      },
      "title": "Modules",
      "type": "array"
    },
    "views": {
      "items": {
        "$ref": "#/$defs/ViewSpec"
      },
      "title": "Views",
      "type": "array"
    }
  },
  "title": "ViewsIndex",
  "type": "object"
}
```
