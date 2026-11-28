import shutil
from pathlib import Path

import pytest

FIXTURE = Path(__file__).parent / "fixtures" / "sample_project"


@pytest.fixture
def sample_project(tmp_path: Path) -> Path:
    """A fresh copy of the sample project, so tests may change it."""
    target = tmp_path / "sample_project"
    shutil.copytree(FIXTURE, target)
    return target


@pytest.fixture
def prefs_path(tmp_path: Path) -> Path:
    """Prefs outside the owner's real home folder."""
    return tmp_path / "home" / ".product_desk" / "prefs.json"
