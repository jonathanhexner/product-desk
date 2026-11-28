"""Run each configured navigator source through its reader (R3)."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import List

from pydantic import BaseModel

from product_desk.config import DeskConfig
from product_desk.readers import READERS, NavItem, ReaderError

logger = logging.getLogger(__name__)


class NavSection(BaseModel):
    title: str
    items: List[NavItem] = []
    error: str = ""


class NavResult(BaseModel):
    project: str
    sections: List[NavSection]


class NavigatorIndex:
    def __init__(self, config: DeskConfig) -> None:
        self.config = config

    def build(self, project_root: Path) -> NavResult:
        """One result for the page; a broken source shows its error instead of failing the rest."""
        sections = []
        for source in self.config.navigator:
            try:
                items = READERS[source.reader].read(project_root, source)
                sections.append(NavSection(title=source.title, items=items))
            except (ReaderError, OSError, UnicodeDecodeError) as exc:
                logger.warning("navigator source %r: %s", source.title, exc)
                sections.append(NavSection(title=source.title, error=str(exc)))
        return NavResult(project=self.config.name, sections=sections)
