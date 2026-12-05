from pathlib import Path

import pytest

from product_desk.config import DeskConfig, DeskConfigError


def write_config(root: Path, text: str) -> Path:
    path = root / ".desk" / "desk.yaml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def test_valid_config_loads(sample_project):
    config = DeskConfig.load(sample_project)
    assert config.name == "Sample"
    assert [s.reader for s in config.navigator] == ["md_table", "md_headings", "checkboxes", "spec_glob"]
    assert config.actions[0].prompt == "/code-review"


def test_bad_key_is_named(tmp_path):
    path = write_config(tmp_path, "name: X\nnavigater: []\n")
    with pytest.raises(DeskConfigError) as err:
        DeskConfig.load(tmp_path)
    assert str(path) in str(err.value)
    assert "'navigater'" in str(err.value)


def test_bad_nested_key_is_named(tmp_path):
    write_config(tmp_path, "navigator:\n  - {title: T, reader: no_such_reader, file: a.md}\n")
    with pytest.raises(DeskConfigError) as err:
        DeskConfig.load(tmp_path)
    assert "'navigator.0.reader'" in str(err.value)


def test_bad_yaml_is_plain(tmp_path):
    write_config(tmp_path, "name: [unclosed\n")
    with pytest.raises(DeskConfigError, match="not valid YAML"):
        DeskConfig.load(tmp_path)


def test_missing_config_uses_defaults(tmp_path):
    config = DeskConfig.load(tmp_path)
    assert config.name == tmp_path.name
    assert [(s.reader, s.glob or s.file) for s in config.navigator] == [
        ("spec_glob", "specs/*/spec.md"),
        ("md_headings", "README.md"),
        ("runs", ".desk/runs/*/run.yaml"),
    ]
