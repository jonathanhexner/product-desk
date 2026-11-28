import asyncio
import os
import time

from product_desk.config import DeskConfig
from product_desk.watcher import FileWatcher, patterns_for


def touch(path, text="changed"):
    path.write_text(text, encoding="utf-8")
    later = time.time() + 5                        # mtime resolution differs per file system
    os.utime(path, (later, later))


def test_change_reported_within_3s(sample_project):
    watcher = FileWatcher(sample_project, ["ROADMAP.md", "specs/*/spec.md"])
    seen = []

    async def scenario():
        async def on_changes(batch):
            seen.extend(batch)
            task.cancel()
        task = asyncio.ensure_future(watcher.run(on_changes, interval=0.1))
        start = time.monotonic()
        touch(sample_project / "specs" / "002-beta" / "spec.md")
        try:
            await asyncio.wait_for(task, timeout=3)
        except asyncio.CancelledError:
            pass
        return time.monotonic() - start

    elapsed = asyncio.run(scenario())
    assert elapsed < 3
    assert [(c.path, c.kind, c.origin) for c in seen] == [("specs/002-beta/spec.md", "modified", "outside")]


def test_own_edit_is_not_flagged(sample_project):
    watcher = FileWatcher(sample_project, ["ROADMAP.md"])
    watcher.mark_own(sample_project / "ROADMAP.md")
    touch(sample_project / "ROADMAP.md")
    assert [c.origin for c in watcher.changes()] == ["own"]
    touch(sample_project / "ROADMAP.md", "again")      # the mark is used up by the first change
    assert [c.origin for c in watcher.changes()] == ["outside"]


def test_bash_change_marked_during_turn(sample_project):
    watcher = FileWatcher(sample_project, ["TODO.md"])
    watcher.bash_started()
    touch(sample_project / "TODO.md")
    assert [c.origin for c in watcher.changes()] == ["turn"]
    watcher.bash_finished()
    touch(sample_project / "TODO.md", "later")
    assert [c.origin for c in watcher.changes()] == ["outside"]


def test_created_and_deleted_under_glob(sample_project):
    watcher = FileWatcher(sample_project, ["specs/*/spec.md"])
    new = sample_project / "specs" / "003-gamma" / "spec.md"
    new.parent.mkdir()
    new.write_text("# Gamma", encoding="utf-8")
    (sample_project / "specs" / "001-alpha" / "spec.md").unlink()
    assert [(c.path, c.kind) for c in watcher.changes()] == [
        ("specs/001-alpha/spec.md", "deleted"), ("specs/003-gamma/spec.md", "created")]
    assert watcher.changes() == []


def test_watch_adds_open_document_quietly(sample_project):
    watcher = FileWatcher(sample_project, [])
    watcher.watch("README.md")
    assert watcher.changes() == []
    touch(sample_project / "README.md")
    assert [c.path for c in watcher.changes()] == ["README.md"]


def test_patterns_follow_desk_yaml(sample_project):
    patterns = patterns_for(DeskConfig.load(sample_project).navigator, render=True)
    assert patterns[0] == ".desk/desk.yaml"
    assert {"ROADMAP.md", "ROADMAP.html", "specs/*/spec.md", "specs/*/spec.html"} <= set(patterns)
