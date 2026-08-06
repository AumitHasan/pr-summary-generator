from __future__ import annotations

import json
import os
import re
from pathlib import Path

from prsum.diff import FileDiff, split_by_file, total_changed_lines
from prsum.models import ReviewResult

_PROMPTS_PATH = Path(__file__).parent.parent / "prompts" / "summarize.md"
_FENCE_RE = re.compile(r"```[a-z]*\n(.*?)```", re.DOTALL)

_DEFAULT_MODEL = "llama-3.3-70b-versatile"
_DEFAULT_MAX_TOKENS = 1500
SINGLE_PASS_LINE_LIMIT = 400
MAX_FILES = 40


def _load_prompt_sections(path: Path = _PROMPTS_PATH) -> dict[str, str]:
    """Parse prompts/summarize.md into a dict keyed by ## section name."""
    text = path.read_text()
    sections: dict[str, str] = {}
    current_name: str | None = None
    current_lines: list[str] = []

    for line in text.splitlines():
        if line.startswith("## "):
            if current_name is not None:
                sections[current_name] = "\n".join(current_lines).strip()
            current_name = line[3:].strip()
            current_lines = []
        else:
            current_lines.append(line)

    if current_name is not None:
        sections[current_name] = "\n".join(current_lines).strip()

    return sections


def _parse_json_tolerantly(text: str) -> dict:
    """Strip fences and fall back to outermost {...} if direct parse fails."""
    fence_match = _FENCE_RE.search(text)
    if fence_match:
        text = fence_match.group(1).strip()

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        try:
            return json.loads(text[start : end + 1])
        except json.JSONDecodeError:
            pass

    return {}


def _call_model(
    system: str,
    user: str,
    model: str,
    max_tokens: int,
    client,
) -> str:
    """Single call to the injected provider client."""
    response = client.chat.completions.create(
        model=model,
        max_tokens=max_tokens,
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
    )
    return response.choices[0].message.content


def _map_file(
    file_diff: FileDiff,
    system: str,
    map_template: str,
    model: str,
    max_tokens: int,
    client,
) -> dict:
    """Map a single file diff to per-file review findings.

    Returns a placeholder dict on any API failure so one bad file doesn't
    sink the whole run.
    """
    user = (
        map_template
        .replace("{FILE_PATH}", file_diff.path)
        .replace("{FILE_DIFF}", file_diff.body)
    )
    try:
        raw = _call_model(system, user, model, max_tokens, client)
    except Exception:
        return {
            "summary": [f"Could not analyze {file_diff.path}"],
            "breaking_changes": [],
            "risk": {"level": "low", "rationale": "File analysis failed."},
            "suggested_tests": [],
        }
    return _parse_json_tolerantly(raw)


def summarize_diff(
    diff_text: str,
    *,
    model: str | None = None,
    client=None,
    _single_pass_limit: int = SINGLE_PASS_LINE_LIMIT,
    _max_files: int = MAX_FILES,
) -> ReviewResult:
    """Summarize a unified diff, routing to map-reduce for large diffs.

    Uses environment variables for model and token budget when not supplied.
    The client is injectable so tests can run with a fake and no network.
    _single_pass_limit and _max_files are underscore-prefixed to signal
    they are intended for testing and not part of the stable public API.
    """
    if model is None:
        model = os.environ.get("PRSUM_MODEL", _DEFAULT_MODEL)

    if client is None:
        import groq
        client = groq.Groq()

    max_tokens = int(os.environ.get("PRSUM_MAX_TOKENS", _DEFAULT_MAX_TOKENS))

    sections = _load_prompt_sections()
    system = sections["SYSTEM"]

    files = split_by_file(diff_text)
    truncated = len(files) > _max_files
    active_files = files[:_max_files]

    if total_changed_lines(active_files) <= _single_pass_limit:
        user = sections["USER single-pass"].replace("{DIFF}", diff_text)
        raw = _call_model(system, user, model, max_tokens, client)
        data = _parse_json_tolerantly(raw)
    else:
        map_template = sections["USER map step"]
        per_file_findings = [
            _map_file(f, system, map_template, model, max_tokens, client)
            for f in active_files
        ]
        reduce_user = sections["USER reduce step"].replace(
            "{FILE_FINDINGS_JSON}", json.dumps(per_file_findings, indent=2)
        )
        raw = _call_model(system, reduce_user, model, max_tokens, client)
        data = _parse_json_tolerantly(raw)

    result = ReviewResult.from_model_json(data)
    result.files_reviewed = len(active_files)
    result.truncated = truncated

    return result
