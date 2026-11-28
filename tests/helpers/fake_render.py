"""Stand-in for a project's render command: writes <name>.html next to the .md it is given."""

import sys
from pathlib import Path

md = Path(sys.argv[-1])
if "--fail" in sys.argv:
    print("boom: bad markdown", file=sys.stderr)
    sys.exit(3)
md.with_suffix(".html").write_text(f"<html><body><p>rendered {md.name}</p></body></html>", encoding="utf-8")
