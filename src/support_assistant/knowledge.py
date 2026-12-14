"""Loads the authorized knowledge base: every '## <id>' section of the Markdown files."""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

from .config import KNOWLEDGE_DIR

_HEADING_RE = re.compile(r"^## +([a-z0-9-]+)\s*$", re.MULTILINE)


def parse_sections(markdown: str) -> dict[str, str]:
    parts = _HEADING_RE.split(markdown)
    # parts = [preamble, id1, body1, id2, body2, ...]
    return {parts[i]: parts[i + 1].strip() for i in range(1, len(parts), 2)}


@lru_cache(maxsize=8)
def load_sections(directory: Path = KNOWLEDGE_DIR) -> dict[str, str]:
    sections: dict[str, str] = {}
    for path in sorted(Path(directory).glob("*.md")):
        sections.update(parse_sections(path.read_text(encoding="utf-8")))
    return sections
