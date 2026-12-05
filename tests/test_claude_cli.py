"""Which Claude Code CLI runs the agent: installed (default), bundled, or a path."""

import asyncio
from pathlib import Path

import pytest

from product_desk import claude_cli
from product_desk.agent_session import AgentSession
from product_desk.claude_cli import exe_behind_wrapper, resolve
from product_desk.pipeline.agent import ClaudeAgent
from product_desk.pipeline.config import Stage
from product_desk.prefs import Prefs
from tests.helpers.fake_sdk import FakeClient

NPM_WRAPPER = '@ECHO off\r\nGOTO start\r\n:start\r\nSETLOCAL\r\nCALL :find_dp0\r\n' \
              '"%dp0%\\node_modules\\@anthropic-ai\\claude-code\\bin\\claude.exe"   %*\r\n'


def npm_install(tmp_path: Path) -> Path:
    exe = tmp_path / "node_modules" / "@anthropic-ai" / "claude-code" / "bin" / "claude.exe"
    exe.parent.mkdir(parents=True)
    exe.write_bytes(b"MZ")
    (tmp_path / "claude.cmd").write_text(NPM_WRAPPER, encoding="utf-8")
    (tmp_path / "claude").write_text("#!/bin/sh\n", encoding="utf-8")       # npm's Git Bash shim
    return exe


def which_in(folder: Path):
    return lambda name: str(folder / name) if (folder / name).is_file() else None


def test_installed_resolves_npm_wrapper_to_its_exe(tmp_path, monkeypatch):
    exe = npm_install(tmp_path)
    monkeypatch.setattr(claude_cli.shutil, "which", which_in(tmp_path))
    path, described = resolve("installed")
    assert path == str(exe) and described.startswith("installed:")


def test_installed_prefers_exe_on_path(tmp_path, monkeypatch):
    npm_install(tmp_path)
    (tmp_path / "claude.exe").write_bytes(b"MZ")
    monkeypatch.setattr(claude_cli.shutil, "which", which_in(tmp_path))
    assert resolve("installed")[0] == str(tmp_path / "claude.exe")


def test_installed_missing_falls_back_to_bundled(monkeypatch):
    monkeypatch.setattr(claude_cli.shutil, "which", lambda _name: None)
    path, described = resolve("installed")
    assert path is None and "no installed CLI" in described


def test_bundled_and_explicit_paths(tmp_path):
    exe = npm_install(tmp_path)
    assert resolve("bundled") == (None, "bundled with the SDK")
    assert resolve(str(exe))[0] == str(exe)
    assert resolve(str(tmp_path / "claude.cmd"))[0] == str(exe)                 # a wrapper path is resolved too
    with pytest.raises(ValueError, match="no such file"):
        resolve(str(tmp_path / "nope.exe"))


def test_wrapper_without_exe_is_none(tmp_path):
    (tmp_path / "claude.cmd").write_text("@echo off\r\nnode cli.js %*\r\n", encoding="utf-8")
    assert exe_behind_wrapper(tmp_path / "claude.cmd") is None


def test_prefs_default_to_installed(tmp_path):
    assert Prefs.load(tmp_path / "prefs.json").cli == "installed"


def test_desk_session_passes_cli_path(tmp_path):
    session = AgentSession(tmp_path, "p", emit=lambda _e: asyncio.sleep(0), cli_path="C:/x/claude.exe",
                           client_factory=FakeClient.factory([]))
    assert session.options().cli_path == "C:/x/claude.exe"


def test_pipeline_agent_passes_cli_path(tmp_path):
    opts = ClaudeAgent("C:/x/claude.exe").options(Stage(id="map", skill="desk-cartographer"), "sys", tmp_path)
    assert opts.cli_path == "C:/x/claude.exe" and ClaudeAgent().options(Stage(id="map", skill="s"), "s", tmp_path).cli_path is None
