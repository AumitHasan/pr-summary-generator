from __future__ import annotations

import json

from prsum.summarize import _parse_json_tolerantly, summarize_diff

CANNED_JSON = {
    "summary": ["Added input validation", "Updated error handling"],
    "breaking_changes": [],
    "risk": {"level": "low", "rationale": "Validation only; no interface changes."},
    "suggested_tests": ["Empty input is rejected", "Valid input passes through"],
}

SAMPLE_DIFF = """\
diff --git a/src/login.py b/src/login.py
index abc1234..def5678 100644
--- a/src/login.py
+++ b/src/login.py
@@ -1,5 +1,8 @@
 def login(username, password):
-    return authenticate(username, password)
+    if not username or not password:
+        raise ValueError("username and password required")
+    return authenticate(username, password)
"""


class _FakeContent:
    def __init__(self, text: str) -> None:
        self.text = text


class _FakeResponse:
    def __init__(self, text: str) -> None:
        self.content = [_FakeContent(text)]


class _FakeMessages:
    def __init__(self, response_text: str) -> None:
        self._text = response_text
        self.calls: list[dict] = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        return _FakeResponse(self._text)


class _FakeClient:
    def __init__(self, response_text: str) -> None:
        self.messages = _FakeMessages(response_text)


def _make_client(data: dict | None = None) -> _FakeClient:
    payload = data if data is not None else CANNED_JSON
    return _FakeClient(json.dumps(payload))


# --- summarize_diff: call count and schema validity ---

def test_summarize_diff_makes_exactly_one_call():
    fake = _make_client()
    summarize_diff(SAMPLE_DIFF, client=fake)
    assert len(fake.messages.calls) == 1


def test_summarize_diff_returns_valid_result():
    fake = _make_client()
    result = summarize_diff(SAMPLE_DIFF, client=fake)
    assert result.validate() == []


def test_summarize_diff_sets_files_reviewed():
    fake = _make_client()
    result = summarize_diff(SAMPLE_DIFF, client=fake)
    assert result.files_reviewed == 1


def test_summarize_diff_sets_truncated_false():
    fake = _make_client()
    result = summarize_diff(SAMPLE_DIFF, client=fake)
    assert result.truncated is False


def test_summarize_diff_result_has_summary():
    fake = _make_client()
    result = summarize_diff(SAMPLE_DIFF, client=fake)
    assert len(result.summary) >= 1


# --- model and max_tokens wiring ---

def test_summarize_diff_uses_model_kwarg(monkeypatch):
    monkeypatch.delenv("PRSUM_MODEL", raising=False)
    fake = _make_client()
    summarize_diff(SAMPLE_DIFF, model="claude-haiku-4-5", client=fake)
    assert fake.messages.calls[0]["model"] == "claude-haiku-4-5"


def test_summarize_diff_uses_env_model(monkeypatch):
    monkeypatch.setenv("PRSUM_MODEL", "claude-haiku-4-5")
    fake = _make_client()
    summarize_diff(SAMPLE_DIFF, client=fake)
    assert fake.messages.calls[0]["model"] == "claude-haiku-4-5"


def test_summarize_diff_default_model(monkeypatch):
    monkeypatch.delenv("PRSUM_MODEL", raising=False)
    fake = _make_client()
    summarize_diff(SAMPLE_DIFF, client=fake)
    assert fake.messages.calls[0]["model"] == "claude-sonnet-5"


def test_summarize_diff_env_max_tokens(monkeypatch):
    monkeypatch.setenv("PRSUM_MAX_TOKENS", "512")
    fake = _make_client()
    summarize_diff(SAMPLE_DIFF, client=fake)
    assert fake.messages.calls[0]["max_tokens"] == 512


def test_summarize_diff_diff_appears_in_user_message():
    fake = _make_client()
    summarize_diff(SAMPLE_DIFF, client=fake)
    user_content = fake.messages.calls[0]["messages"][0]["content"]
    assert "diff --git" in user_content


def test_summarize_diff_system_prompt_present():
    fake = _make_client()
    summarize_diff(SAMPLE_DIFF, client=fake)
    assert fake.messages.calls[0]["system"]


# --- tolerant JSON parsing ---

def test_parse_json_strips_json_fence():
    text = '```json\n{"risk": {"level": "low", "rationale": "ok"}}\n```'
    data = _parse_json_tolerantly(text)
    assert data["risk"]["level"] == "low"


def test_parse_json_strips_bare_fence():
    text = '```\n{"summary": ["a"]}\n```'
    data = _parse_json_tolerantly(text)
    assert data["summary"] == ["a"]


def test_parse_json_valid_json_no_fences():
    text = '{"summary": ["clean"], "risk": {"level": "low", "rationale": "fine"}}'
    data = _parse_json_tolerantly(text)
    assert data["summary"] == ["clean"]


def test_parse_json_fallback_to_outermost_braces():
    text = 'Some prose before {"summary": ["x"]} and after'
    data = _parse_json_tolerantly(text)
    assert data["summary"] == ["x"]


def test_parse_json_invalid_returns_empty_dict():
    data = _parse_json_tolerantly("this is not json at all")
    assert data == {}


# --- coercion survives into summarize_diff ---

def test_summarize_diff_coerces_wrong_case_risk():
    fake = _make_client({**CANNED_JSON, "risk": {"level": "LOW", "rationale": "fine"}})
    result = summarize_diff(SAMPLE_DIFF, client=fake)
    assert result.risk.level == "low"
    assert result.validate() == []


def test_summarize_diff_coerces_bare_string_breaking_change():
    data = {**CANNED_JSON, "breaking_changes": ["Renamed foo() -> bar()"]}
    fake = _make_client(data)
    result = summarize_diff(SAMPLE_DIFF, client=fake)
    assert len(result.breaking_changes) == 1
    assert result.breaking_changes[0].description == "Renamed foo() -> bar()"
    assert result.validate() == []


def test_summarize_diff_tolerates_fenced_response():
    raw = '```json\n' + json.dumps(CANNED_JSON) + '\n```'
    fake = _FakeClient(raw)
    result = summarize_diff(SAMPLE_DIFF, client=fake)
    assert result.validate() == []
