"""`python -m product_desk.check_app [folder]`: load a desk-made app the way the phone sees it (spec-010).

Opens `<folder>/index.html` in headless Chromium at 390x844, light and dark, and reports script errors, failed
requests, side scroll and the title. Saves `.desk/shots/phone.png` and `.desk/shots/phone-dark.png`. Exit code 1
when something is wrong, so Claude can check its work with one command the desk lets run without a card.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import List

__all__ = ["check", "main"]


def check(folder: Path) -> List[str]:
    from playwright.sync_api import sync_playwright

    index = folder / "index.html"
    if not index.is_file():
        return [f"no index.html in {folder}"]
    shots = folder / ".desk" / "shots"
    shots.mkdir(parents=True, exist_ok=True)
    problems: List[str] = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for scheme in ("light", "dark"):
            page = browser.new_page(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True,
                                    color_scheme=scheme)
            page.on("pageerror", lambda e, s=scheme: problems.append(f"{s}: script error: {e}"))
            page.on("requestfailed", lambda r, s=scheme: problems.append(f"{s}: failed to load {r.url}"))
            page.goto(index.as_uri(), wait_until="networkidle")
            page.wait_for_timeout(300)
            wide = page.evaluate("document.documentElement.scrollWidth")
            if wide > 390:
                problems.append(f"{scheme}: the page is {wide}px wide on a 390px phone (side scroll)")
            if scheme == "light":
                print(f"title: {page.title() or '(none)'}")
                bg_light = page.evaluate("getComputedStyle(document.body).backgroundColor")
            else:
                bg_dark = page.evaluate("getComputedStyle(document.body).backgroundColor")
            page.screenshot(path=str(shots / ("phone.png" if scheme == "light" else "phone-dark.png")))
            page.close()
        browser.close()
    if bg_light == bg_dark:
        problems.append("no dark mode: the page looks the same with the phone in dark mode")
    return problems


def main(argv: List[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="check_app", description="Check a desk-made web app at phone size.")
    parser.add_argument("folder", nargs="?", default=".")
    args = parser.parse_args(argv)
    problems = check(Path(args.folder).resolve())
    for p in problems:
        print("PROBLEM: " + p)
    print("OK: loads without errors at 390px, light and dark; shots in .desk/shots/" if not problems
          else f"{len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
