import json

import pytest
from pydantic import ValidationError

from product_desk.prefs import Prefs, PrefsError, PrefsUpdate, page_prefs


def test_prefs_roundtrip(prefs_path):
    prefs = Prefs.load(prefs_path)
    prefs.projects.append("D:/somewhere")
    prefs.layout["chat_width"] = 400
    prefs.save()
    again = Prefs.load(prefs_path)
    assert again.projects == ["D:/somewhere"]
    assert again.layout == {"chat_width": 400}


def test_bypass_in_prefs_refused(prefs_path):
    prefs_path.parent.mkdir(parents=True)
    prefs_path.write_text(json.dumps({"permission_mode": "bypassPermissions"}), encoding="utf-8")
    with pytest.raises(PrefsError, match="bypassPermissions is refused"):
        Prefs.load(prefs_path)


def test_bad_json_is_plain(prefs_path):
    prefs_path.parent.mkdir(parents=True)
    prefs_path.write_text("{not json", encoding="utf-8")
    with pytest.raises(PrefsError, match="not valid JSON"):
        Prefs.load(prefs_path)


def test_prefs_roundtrip_layout_role_pinned(prefs_path):
    prefs = Prefs.load(prefs_path)
    PrefsUpdate.model_validate({"layout": {"nav": False, "chat": False, "chat_width": 500}, "role": "arch",
                                "pinned": {"p1": ["specs/a/brief.html", "specs/a/brief.html", " "]}}).apply(prefs)
    prefs.save()
    again = Prefs.load(prefs_path)
    assert again.layout == {"nav": False, "chat": False, "chat_width": 500}
    assert again.role == "arch"
    assert again.pinned == {"p1": ["specs/a/brief.html"]}             # duplicates and blanks dropped
    assert page_prefs(again) == {"layout": again.layout, "role": "arch", "pinned": again.pinned}


def test_update_keeps_what_it_leaves_out(prefs_path):
    prefs = Prefs.load(prefs_path)
    PrefsUpdate.model_validate({"layout": {"nav": False, "nav_width": 300}, "role": "eng", "pinned": {"p1": ["a.md"]}}).apply(prefs)
    PrefsUpdate.model_validate({"layout": {"chat": True}}).apply(prefs)
    assert prefs.layout == {"nav": False, "nav_width": 300, "chat": True} and prefs.role == "eng"
    PrefsUpdate.model_validate({"layout": {"nav_width": None}, "role": None, "pinned": {"p1": []}}).apply(prefs)
    assert prefs.layout == {"nav": False, "chat": True}                # a null width goes back to the default
    assert prefs.role is None and prefs.pinned == {}


@pytest.mark.parametrize("body", [
    {"permission_mode": "bypassPermissions"},                         # only layout, role and pinned
    {"channel": {"kind": "telegram"}},
    {"layout": {"chat_width": 50}},                                   # too narrow
    {"layout": {"theme": "dark"}},
    {"role": "<script>"},
])
def test_update_refuses_other_keys_and_bad_values(body):
    with pytest.raises(ValidationError):
        PrefsUpdate.model_validate(body)


def test_old_prefs_file_without_role_still_loads(prefs_path):
    prefs_path.parent.mkdir(parents=True)
    prefs_path.write_text(json.dumps({"projects": [], "layout": {"chat_width": 400}}), encoding="utf-8")
    prefs = Prefs.load(prefs_path)
    assert prefs.role is None and prefs.pinned == {}
