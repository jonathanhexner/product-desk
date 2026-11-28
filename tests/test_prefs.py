import json

import pytest

from product_desk.prefs import Prefs, PrefsError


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
