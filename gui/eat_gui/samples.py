"""Discovery of the demonstration programs in samples/."""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from . import config


@dataclass(frozen=True)
class Sample:
    title: str
    path: Path


def _title(path: Path) -> str:
    # first line looks like:  // Sample: Lexical errors
    try:
        first = path.read_text(encoding="utf-8", errors="replace").splitlines()[0]
    except (OSError, IndexError):
        first = ""
    match = re.match(r"\s*//\s*Sample:\s*(.+)", first)
    if match:
        return match.group(1).strip()
    return re.sub(r"^\d+_", "", path.stem).replace("_", " ").capitalize()


def list_samples(directory: Path = config.SAMPLES_DIR) -> list[Sample]:
    if not directory.is_dir():
        return []
    return [Sample(_title(p), p) for p in sorted(directory.glob("*.c"))]
