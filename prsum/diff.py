from __future__ import annotations

import re
from dataclasses import dataclass

_GIT_HEADER = re.compile(r"^diff --git ", re.MULTILINE)
_B_PATH = re.compile(r"^diff --git a/.+ b/(.+)$", re.MULTILINE)


@dataclass
class FileDiff:
    path: str
    body: str
    added_lines: int
    removed_lines: int
    changed_lines: int


def _count_lines(body: str) -> tuple[int, int]:
    added = removed = 0
    for line in body.splitlines():
        if line.startswith("+") and not line.startswith("+++"):
            added += 1
        elif line.startswith("-") and not line.startswith("---"):
            removed += 1
    return added, removed


def _make_file_diff(chunk: str) -> FileDiff:
    m = _B_PATH.search(chunk)
    path = m.group(1) if m else "(unknown)"
    added, removed = _count_lines(chunk)
    return FileDiff(
        path=path,
        body=chunk,
        added_lines=added,
        removed_lines=removed,
        changed_lines=added + removed,
    )


def split_by_file(diff_text: str) -> list[FileDiff]:
    """Split a unified diff into one FileDiff per changed file.

    Returns an empty list for empty input. A patch with no `diff --git` header
    is treated as a single unknown-path file so callers can still process it.
    """
    if not diff_text or not diff_text.strip():
        return []

    matches = list(_GIT_HEADER.finditer(diff_text))
    if not matches:
        added, removed = _count_lines(diff_text)
        return [
            FileDiff(
                path="(unknown)",
                body=diff_text,
                added_lines=added,
                removed_lines=removed,
                changed_lines=added + removed,
            )
        ]

    result = []
    for i, match in enumerate(matches):
        start = match.start()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(diff_text)
        result.append(_make_file_diff(diff_text[start:end]))
    return result


def total_changed_lines(files: list[FileDiff]) -> int:
    return sum(f.changed_lines for f in files)
