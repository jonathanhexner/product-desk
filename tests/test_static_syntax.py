"""Every page script parses (a quote slip once broke the whole workspace; spec-009)."""

import shutil
import subprocess
from pathlib import Path

import pytest

STATIC = Path(__file__).resolve().parent.parent / "product_desk" / "static"


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
@pytest.mark.parametrize("script", sorted(p.name for p in STATIC.glob("*.js")))
def test_script_parses(script):
    out = subprocess.run(["node", "--check", str(STATIC / script)], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
