"""Data classes for the analyzer's JSON output."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Diagnostic:
    category: str       # LEXICAL | SYNTAX | SEMANTIC | LOGICAL
    severity: str       # error | warning
    line: int
    column: int
    message: str
    hint: str = ""

    @classmethod
    def from_json(cls, d: dict) -> "Diagnostic":
        return cls(d["type"], d["severity"], int(d["line"]), int(d.get("column", 0)),
                   d["message"], d.get("hint") or "")


@dataclass(frozen=True)
class Symbol:
    name: str
    kind: str
    type: str
    scope: str
    depth: int
    line: int
    column: int
    reads: int
    writes: int

    @classmethod
    def from_json(cls, d: dict) -> "Symbol":
        return cls(d["name"], d["kind"], d["type"], d["scope"], int(d["depth"]),
                   int(d["line"]), int(d["column"]), int(d["reads"]), int(d["writes"]))

    @property
    def status(self) -> str:
        if self.kind == "function":
            return "function"
        if self.reads:
            return "used"
        return "set, unused" if self.writes else "unused"


@dataclass(frozen=True)
class Token:
    line: int
    column: int
    kind: str
    lexeme: str

    @classmethod
    def from_json(cls, d: dict) -> "Token":
        return cls(int(d["line"]), int(d["column"]), d["kind"], d["lexeme"])


@dataclass
class AnalysisResult:
    diagnostics: list[Diagnostic] = field(default_factory=list)
    symbols: list[Symbol] = field(default_factory=list)
    tokens: list[Token] = field(default_factory=list)
    counts: dict[str, int] = field(default_factory=dict)
    elapsed_ms: float = 0.0

    @property
    def errors(self) -> int:
        return sum(1 for d in self.diagnostics if d.severity == "error")

    @property
    def warnings(self) -> int:
        return sum(1 for d in self.diagnostics if d.severity == "warning")

    @classmethod
    def from_json(cls, data: dict, elapsed_ms: float) -> "AnalysisResult":
        summary = data.get("summary", {})
        return cls(
            diagnostics=[Diagnostic.from_json(d) for d in data.get("diagnostics", [])],
            symbols=[Symbol.from_json(s) for s in data.get("symbols", [])],
            tokens=[Token.from_json(t) for t in data.get("tokens", [])],
            counts={k.upper(): int(summary.get(k, 0))
                    for k in ("lexical", "syntax", "semantic", "logical")},
            elapsed_ms=elapsed_ms,
        )
