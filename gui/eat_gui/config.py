"""Application-wide constants: paths, names, categories and timings."""
from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

APP_NAME = "Error Analysis Tool"
APP_SHORT = "EAT"
APP_TAGLINE = "Mini C analyzer  ·  Lex & Yacc"
VERSION = "1.0.0"

ROOT_DIR = Path(__file__).resolve().parents[2]
BUILD_DIR = ROOT_DIR / "build"
ANALYZER_PATH = BUILD_DIR / ("eat.exe" if sys.platform == "win32" else "eat")
SAMPLES_DIR = ROOT_DIR / "samples"

IS_MAC = sys.platform == "darwin"
MOD = "Command" if IS_MAC else "Control"          # modifier key for shortcuts
MOD_LABEL = "⌘" if IS_MAC else "Ctrl+"

LIVE_ANALYSIS_DELAY_MS = 650     # pause after typing before live analysis
ANALYZER_TIMEOUT_S = 10
INDENT = "    "

FILE_TYPES = [("C source files", "*.c"), ("Header files", "*.h"), ("All files", "*.*")]


@dataclass(frozen=True)
class Category:
    key: str            # as printed by the analyzer
    label: str
    description: str
    severity: str       # "error" or "warning"


CATEGORIES: tuple[Category, ...] = (
    Category("LEXICAL", "Lexical", "Invalid tokens", "error"),
    Category("SYNTAX", "Syntax", "Grammar errors", "error"),
    Category("SEMANTIC", "Semantic", "Meaning & types", "error"),
    Category("LOGICAL", "Logical", "Likely mistakes", "warning"),
)
CATEGORY_BY_KEY = {c.key: c for c in CATEGORIES}
CATEGORY_ORDER = {c.key: i for i, c in enumerate(CATEGORIES)}
