"""`python -m product_desk [project]`: start the desk on 127.0.0.1 and open the browser (R1)."""

from __future__ import annotations

import argparse
import logging
import secrets
import sys
import threading
import webbrowser
from pathlib import Path

import uvicorn

from product_desk.app import create_app
from product_desk.claude_cli import resolve as resolve_cli
from product_desk.config import DeskConfigError
from product_desk.prefs import Prefs, PrefsError
from product_desk.projects import ProjectError, ProjectRegistry

logger = logging.getLogger("product_desk")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="product_desk", description="Start the product desk on this PC.")
    parser.add_argument("project", nargs="?", help="project folder to add and open")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-browser", action="store_true", help="don't open the browser")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

    try:
        registry = ProjectRegistry(Prefs.load())
        if args.project:
            registry.select(registry.add(Path(args.project)).id)
    except (PrefsError, ProjectError, DeskConfigError) as exc:
        logger.error("%s", exc)
        return 2

    try:
        logger.info("Claude Code CLI: %s", resolve_cli(registry.prefs.cli)[1])
    except ValueError as exc:
        logger.error("prefs.json %s", exc)
        return 2
    token = secrets.token_urlsafe(24)
    url = f"http://127.0.0.1:{args.port}/?t={token}"
    logger.info("desk at %s", url)
    if not args.no_browser:
        threading.Timer(1.0, webbrowser.open, args=(url,)).start()
    uvicorn.run(create_app(registry, token), host="127.0.0.1", port=args.port, log_level="warning")
    return 0


if __name__ == "__main__":
    sys.exit(main())
