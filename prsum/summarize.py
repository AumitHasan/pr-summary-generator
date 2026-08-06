from __future__ import annotations

import json
import os
import re
from pathlib import Path

from prsum.diff import split_by_file
from prsum.models import ReviewResult

_PROMPTS_PATH = Path(__file__).parent.parent / "prompts" / "summarize.md"
_FENCE_RE = re.compile(r"```[a-z]*\n(.*?)```", re.DOTALL)

_DEFAULT_MODEL = "claude-sonnet-5"
_DEFAULT_MAX_TOKENS = 1500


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
    """Isolated Anthropic call — the only place that touches the API."""
    response = client.messages.create(
        model=model,
        max_tokens=max_tokens,
        system=system,
        messages=[{"role": "user", "content": user}],
    )
    return response.content[0].text


def summarize_diff(
    diff_text: str,
    *,
    model: str | None = None,
    client=None,
) -> ReviewResult:
    """Summarize a unified diff via a single Anthropic API call.

    Uses environment variables for model and token budget when not supplied.
    The client is injectable so tests can run with a fake and no network.
    """
    if client is None:
        import anthropic
        client = anthropic.Anthropic()

    if model is None:
        model = os.environ.get("PRSUM_MODEL", _DEFAULT_MODEL)

    max_tokens = int(os.environ.get("PRSUM_MAX_TOKENS", _DEFAULT_MAX_TOKENS))

    sections = _load_prompt_sections()
    system = sections["SYSTEM"]
    user = sections["USER single-pass"].replace("{DIFF}", diff_text)

    raw = _call_model(system, user, model, max_tokens, client)
    data = _parse_json_tolerantly(raw)

    files = split_by_file(diff_text)
    result = ReviewResult.from_model_json(data)
    result.files_reviewed = len(files)
    result.truncated = False

    return result
