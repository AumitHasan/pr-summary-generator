#!/usr/bin/env python3
"""Eval harness: run summarize_diff over every *.diff in evals/cases/.

For each case: validate the schema, print a rendered markdown preview.
Exits non-zero if any case produces a schema violation.

Usage:
  python evals/run.py
"""
from __future__ import annotations

import sys
from pathlib import Path

# Allow running from the project root or from evals/
_PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(_PROJECT_ROOT))

from prsum.models import ReviewResult  # noqa: E402
from prsum.render import render_markdown  # noqa: E402
from prsum.summarize import summarize_diff  # noqa: E402

_CASES_DIR = _PROJECT_ROOT / "evals" / "cases"
_SEP = "─" * 60


def _run_case(diff_path: Path) -> list[str]:
    """Summarize one diff, print a preview, and return any schema violations."""
    diff_text = diff_path.read_text()
    result: ReviewResult = summarize_diff(diff_text)
    problems = result.validate()

    status = "PASS" if not problems else "FAIL"
    print(f"\n{_SEP}")
    print(f"Case: {diff_path.name}  [{status}]")
    print(_SEP)
    print(render_markdown(result))

    if problems:
        print("Schema violations:")
        for p in problems:
            print(f"  • {p}")

    return problems


def main() -> None:
    diff_files = sorted(_CASES_DIR.glob("*.diff"))
    if not diff_files:
        print(f"No *.diff files found in {_CASES_DIR}", file=sys.stderr)
        sys.exit(1)

    total = len(diff_files)
    failures: list[str] = []

    for path in diff_files:
        problems = _run_case(path)
        if problems:
            failures.append(path.name)

    passed = total - len(failures)
    print(f"\n{_SEP}")
    print(f"Results: {passed}/{total} schema-valid")

    if failures:
        print("Failed cases:")
        for name in failures:
            print(f"  • {name}")
        sys.exit(1)


if __name__ == "__main__":
    main()
