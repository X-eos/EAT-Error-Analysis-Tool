"""Bridge between the GUI and the C analyzer executable.

The analyzer is a separate program (see analyzer/); the GUI only sends it
source code on standard input and reads its JSON output, so either side can
change independently.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import time
from pathlib import Path

from . import config
from .models import AnalysisResult


class AnalyzerError(RuntimeError):
    """The analyzer is missing, failed to build, or crashed."""


class Analyzer:
    def __init__(self, binary: Path = config.ANALYZER_PATH, project_root: Path = config.ROOT_DIR):
        self.binary = binary
        self.project_root = project_root

    @property
    def available(self) -> bool:
        return self.binary.is_file()

    def build(self) -> None:
        """Compile the analyzer with `make` (needs flex, bison and gcc)."""
        make = shutil.which("make") or shutil.which("mingw32-make")
        if not make:
            raise AnalyzerError("The analyzer is not built and 'make' was not found.\n"
                                f"Build it manually in:\n{self.project_root}")
        proc = subprocess.run([make, "-C", str(self.project_root)], capture_output=True, text=True)
        if proc.returncode != 0 or not self.available:
            output = (proc.stderr or proc.stdout).strip()[-1500:]
            raise AnalyzerError(f"Building the analyzer failed:\n\n{output}")

    def ensure_ready(self) -> None:
        if not self.available:
            self.build()

    def _run(self, args: list[str], source: str) -> subprocess.CompletedProcess:
        self.ensure_ready()
        try:
            proc = subprocess.run([str(self.binary), *args, "-"],
                                  input=source.encode("utf-8", errors="replace"),
                                  capture_output=True, timeout=config.ANALYZER_TIMEOUT_S)
        except subprocess.TimeoutExpired as exc:
            raise AnalyzerError("The analyzer took too long and was stopped.") from exc
        except OSError as exc:
            raise AnalyzerError(f"Could not start the analyzer: {exc}") from exc

        # exit status 1 only means "errors were found"
        if proc.returncode not in (0, 1):
            message = proc.stderr.decode("utf-8", errors="replace").strip()
            raise AnalyzerError(message or f"The analyzer exited with status {proc.returncode}.")
        return proc

    def analyze(self, source: str, name: str = "untitled.c") -> AnalysisResult:
        started = time.perf_counter()
        proc = self._run(["--json", "--tokens", "--symbols", f"--name={name}"], source)
        elapsed = (time.perf_counter() - started) * 1000
        try:
            data = json.loads(proc.stdout.decode("utf-8", errors="replace"))
        except json.JSONDecodeError as exc:
            raise AnalyzerError(f"Unexpected analyzer output: {exc}") from exc
        return AnalysisResult.from_json(data, elapsed)

    def report(self, source: str) -> str:
        """The plain-text report in the proposal's TYPE | LINE | MESSAGE format."""
        proc = self._run(["--format=table"], source)
        return proc.stdout.decode("utf-8", errors="replace")
