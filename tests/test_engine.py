from __future__ import annotations

import json

from prsum.summarize import SINGLE_PASS_LINE_LIMIT, _parse_json_tolerantly, summarize_diff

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


# ===== M5: map-reduce path =====

TWO_FILE_DIFF = """\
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
diff --git a/src/auth.py b/src/auth.py
index 111aaaa..222bbbb 100644
--- a/src/auth.py
+++ b/src/auth.py
@@ -1,3 +1,5 @@
 def authenticate(username, password):
-    return check_db(username, password)
+    user = get_user(username)
+    if user is None:
+        return False
+    return verify_password(user, password)
"""


class _MultiMessages:
    """Fake messages that returns different canned text per call (or raises)."""

    def __init__(self, responses: list) -> None:
        self._responses = responses
        self.calls: list[dict] = []

    def create(self, **kwargs):
        idx = len(self.calls)
        self.calls.append(kwargs)
        r = self._responses[idx]
        if isinstance(r, BaseException):
            raise r
        return _FakeResponse(r)


class _MultiClient:
    def __init__(self, responses: list) -> None:
        self.messages = _MultiMessages(responses)


def _multi_client(*responses) -> _MultiClient:
    """Build a _MultiClient where each positional arg is a raw response string."""
    return _MultiClient(list(responses))


_CANNED = json.dumps(CANNED_JSON)


# --- routing ---

def test_map_reduce_makes_three_calls():
    fake = _multi_client(_CANNED, _CANNED, _CANNED)
    summarize_diff(TWO_FILE_DIFF, client=fake, _single_pass_limit=0)
    assert len(fake.messages.calls) == 3


def test_map_reduce_result_is_schema_valid():
    fake = _multi_client(_CANNED, _CANNED, _CANNED)
    result = summarize_diff(TWO_FILE_DIFF, client=fake, _single_pass_limit=0)
    assert result.validate() == []


def test_map_reduce_sets_files_reviewed():
    fake = _multi_client(_CANNED, _CANNED, _CANNED)
    result = summarize_diff(TWO_FILE_DIFF, client=fake, _single_pass_limit=0)
    assert result.files_reviewed == 2


def test_map_reduce_sets_truncated_false():
    fake = _multi_client(_CANNED, _CANNED, _CANNED)
    result = summarize_diff(TWO_FILE_DIFF, client=fake, _single_pass_limit=0)
    assert result.truncated is False


def test_single_pass_still_one_call_on_two_file_diff():
    fake = _make_client()
    summarize_diff(TWO_FILE_DIFF, client=fake, _single_pass_limit=9999)
    assert len(fake.messages.calls) == 1


def test_map_reduce_file_paths_in_map_calls():
    fake = _multi_client(_CANNED, _CANNED, _CANNED)
    summarize_diff(TWO_FILE_DIFF, client=fake, _single_pass_limit=0)
    assert "src/login.py" in fake.messages.calls[0]["messages"][0]["content"]
    assert "src/auth.py" in fake.messages.calls[1]["messages"][0]["content"]


def test_map_reduce_reduce_call_contains_per_file_findings():
    fake = _multi_client(_CANNED, _CANNED, _CANNED)
    summarize_diff(TWO_FILE_DIFF, client=fake, _single_pass_limit=0)
    # Third call is reduce — its user message must contain the JSON findings
    reduce_content = fake.messages.calls[2]["messages"][0]["content"]
    assert "Added input validation" in reduce_content


# --- failure tolerance ---

def test_map_reduce_tolerates_single_file_map_failure():
    # First map call raises; second map and reduce succeed
    fake = _multi_client(RuntimeError("API error"), _CANNED, _CANNED)
    result = summarize_diff(TWO_FILE_DIFF, client=fake, _single_pass_limit=0)
    assert len(fake.messages.calls) == 3
    assert result.validate() == []


def test_map_failure_placeholder_reaches_reduce():
    # When map raises, reduce still gets a non-empty findings list
    fake = _multi_client(RuntimeError("fail"), _CANNED, _CANNED)
    summarize_diff(TWO_FILE_DIFF, client=fake, _single_pass_limit=0)
    reduce_content = fake.messages.calls[2]["messages"][0]["content"]
    assert "Could not analyze" in reduce_content


# --- truncation ---

def test_truncated_when_files_exceed_max_files():
    fake = _make_client()
    result = summarize_diff(TWO_FILE_DIFF, client=fake, _single_pass_limit=9999, _max_files=1)
    assert result.truncated is True
    assert result.files_reviewed == 1


def test_not_truncated_when_files_within_max_files():
    fake = _make_client()
    result = summarize_diff(TWO_FILE_DIFF, client=fake, _single_pass_limit=9999)
    assert result.truncated is False


def test_truncated_single_pass_makes_one_call():
    # Truncation on single-pass path doesn't add extra calls
    fake = _make_client()
    summarize_diff(TWO_FILE_DIFF, client=fake, _single_pass_limit=9999, _max_files=1)
    assert len(fake.messages.calls) == 1


# --- default threshold is sane ---

def test_default_single_pass_limit_is_400():
    assert SINGLE_PASS_LINE_LIMIT == 400
