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
        ("views", "arch/views.yaml"),                     # spec-005; empty when the project has no views yet
        ("spec_glob", "specs/*/spec.md"),
        ("md_headings", "README.md"),
        ("runs", ".desk/runs/*/run.yaml"),
    ]


def test_bad_persona_is_named(tmp_path):
    """spec-002 R2: a persona mapping that isn't a plain agent name, or has an unknown key, names the key."""
    write_config(tmp_path, "personas:\n  architect: {agent: ../../etc/passwd}\n")
    with pytest.raises(DeskConfigError, match=r"'personas\.architect\.agent'"):
        DeskConfig.load(tmp_path)
    write_config(tmp_path, "personas:\n  architect: {agent: architect, tab: arch}\n")
    with pytest.raises(DeskConfigError, match=r"'personas\.architect\.tab'"):
        DeskConfig.load(tmp_path)
    write_config(tmp_path, "personas:\n  security: {agent: sec-reviewer, anchor: sec}\n")
    assert {k: v.agent for k, v in DeskConfig.load(tmp_path).personas.items()} == {"security": "sec-reviewer"}
    assert list(DeskConfig.load(tmp_path / "nowhere").personas) == ["ceo", "user", "product-designer", "architect", "qa", "ui-expert", "data-engineer"]
