#!/usr/bin/env python3
"""
Regression tests for the EAT analyzer.

Every .c file in samples/ and tests/cases/ is analyzed and its output
(table format, no header) is compared with tests/expected/<name>.txt.

    python3 tests/run_tests.py            run all tests
    python3 tests/run_tests.py --update   rewrite the expected files
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BINARY = ROOT / "build" / ("eat.exe" if sys.platform == "win32" else "eat")
EXPECTED = ROOT / "tests" / "expected"
INPUTS = sorted((ROOT / "samples").glob("*.c")) + sorted((ROOT / "tests" / "cases").glob("*.c"))


def analyze(path: Path) -> str:
    result = subprocess.run([str(BINARY), "-q", str(path)], capture_output=True, text=True, timeout=10)
    if result.returncode not in (0, 1):
        raise RuntimeError(f"analyzer failed on {path.name}: {result.stderr.strip()}")
    return result.stdout


def main() -> int:
    if not BINARY.exists():
        print(f"analyzer not built: run 'make' first ({BINARY})")
        return 2

    update = "--update" in sys.argv
    EXPECTED.mkdir(parents=True, exist_ok=True)
    failed = 0

    for path in INPUTS:
        expected_file = EXPECTED / (path.stem + ".txt")
        actual = analyze(path)
        if update:
            expected_file.write_text(actual)
            print(f"  updated  {path.name}")
            continue
        if not expected_file.exists():
            print(f"  MISSING  {path.name} (run with --update)")
            failed += 1
        elif expected_file.read_text() != actual:
            failed += 1
            print(f"  FAIL     {path.name}")
            print("    expected:\n      " + "\n      ".join(expected_file.read_text().splitlines()))
            print("    actual:\n      " + "\n      ".join(actual.splitlines()))
        else:
            print(f"  ok       {path.name}")

    if update:
        return 0
    print(f"\n{len(INPUTS) - failed}/{len(INPUTS)} passed")

    # The correct program must not produce any diagnostics.
    clean = analyze(ROOT / "samples" / "01_correct_program.c")
    if clean.strip():
        print("FAIL: 01_correct_program.c reported problems (false positives)")
        return 1
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
