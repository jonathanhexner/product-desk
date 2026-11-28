import shutil

import pytest

from product_desk.prefs import Prefs
from product_desk.projects import ProjectError, ProjectRegistry


class FakeSession:
    def __init__(self, project):
        self.project = project
        self.waiting = 0

    def pending_count(self):
        return self.waiting


@pytest.fixture
def two_projects(sample_project, tmp_path):
    other = tmp_path / "other_project"
    shutil.copytree(sample_project, other)
    return sample_project, other


def test_switch_keeps_sessions_apart(two_projects, prefs_path):
    a, b = two_projects
    registry = ProjectRegistry(Prefs.load(prefs_path), session_factory=FakeSession)
    pa, pb = registry.add(a), registry.add(b)
    registry.select(pa.id)
    sa = registry.session_for(pa.id)
    registry.select(pb.id)
    sb = registry.session_for(pb.id)
    assert sa is not sb
    assert sa.project.root == a.resolve() and sb.project.root == b.resolve()
    registry.select(pa.id)
    assert registry.session_for(pa.id) is sa


def test_pending_badge_other_project(two_projects, prefs_path):
    a, b = two_projects
    registry = ProjectRegistry(Prefs.load(prefs_path), session_factory=FakeSession)
    pa, pb = registry.add(a), registry.add(b)
    registry.session_for(pb.id).waiting = 1
    registry.select(pa.id)
    assert registry.pending_count(pb.id) == 1
    assert registry.pending_count(pa.id) == 0


def test_projects_survive_restart(sample_project, prefs_path):
    first = ProjectRegistry(Prefs.load(prefs_path))
    pid = first.select(first.add(sample_project).id).id
    again = ProjectRegistry(Prefs.load(prefs_path))
    assert [p.id for p in again.all()] == [pid]
    assert again.selected.id == pid


def test_missing_folder_is_plain(tmp_path, prefs_path):
    registry = ProjectRegistry(Prefs.load(prefs_path))
    with pytest.raises(ProjectError, match="project folder not found"):
        registry.add(tmp_path / "nope")


def test_folder_gone_after_add_is_plain(sample_project, prefs_path):
    registry = ProjectRegistry(Prefs.load(prefs_path))
    pid = registry.add(sample_project).id
    shutil.rmtree(sample_project)
    with pytest.raises(ProjectError, match="project folder is gone"):
        registry.get(pid)
