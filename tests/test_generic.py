import re
from pathlib import Path

import product_desk

PROJECT_NAMES = re.compile(r"sim-bench|sim_bench|albumify|trip-notebook", re.I)


def test_no_project_names_in_package():
    package = Path(product_desk.__file__).parent
    hits = [
        f"{path.relative_to(package)}:{n}"
        for path in package.rglob("*")
        if path.is_file() and path.suffix in {".py", ".html", ".js", ".css", ".md", ".yaml"}
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
        if PROJECT_NAMES.search(line)
    ]
    assert hits == []
