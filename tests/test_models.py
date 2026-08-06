from prsum.models import BreakingChange, Risk, ReviewResult

VALID_DATA = {
    "summary": ["Added login validation", "Refactored authentication service"],
    "breaking_changes": [
        {"description": "Renamed auth() -> authenticate()", "severity": "high"}
    ],
    "risk": {"level": "medium", "rationale": "Touches auth flow; no tests added."},
    "suggested_tests": ["Invalid password", "Expired token", "Remember Me persists"],
    "files_reviewed": 3,
    "truncated": False,
}


# --- from_model_json: well-formed input ---

def test_valid_data_parses_correctly():
    r = ReviewResult.from_model_json(VALID_DATA)
    assert r.summary == ["Added login validation", "Refactored authentication service"]
    assert len(r.breaking_changes) == 1
    assert r.breaking_changes[0].description == "Renamed auth() -> authenticate()"
    assert r.breaking_changes[0].severity == "high"
    assert r.risk.level == "medium"
    assert r.risk.rationale == "Touches auth flow; no tests added."
    assert r.suggested_tests == ["Invalid password", "Expired token", "Remember Me persists"]
    assert r.files_reviewed == 3
    assert r.truncated is False


# --- from_model_json: coercion cases ---

def test_bare_string_breaking_change_becomes_object():
    data = {**VALID_DATA, "breaking_changes": ["Renamed auth() -> authenticate()"]}
    r = ReviewResult.from_model_json(data)
    assert len(r.breaking_changes) == 1
    assert r.breaking_changes[0].description == "Renamed auth() -> authenticate()"
    assert r.breaking_changes[0].severity == "medium"


def test_wrong_case_breaking_change_severity_is_lowercased():
    data = {
        **VALID_DATA,
        "breaking_changes": [{"description": "Renamed auth()", "severity": "HIGH"}],
    }
    r = ReviewResult.from_model_json(data)
    assert r.breaking_changes[0].severity == "high"


def test_mixed_case_risk_level_is_lowercased():
    data = {**VALID_DATA, "risk": {"level": "MEDIUM", "rationale": "some reason"}}
    r = ReviewResult.from_model_json(data)
    assert r.risk.level == "medium"


def test_title_case_risk_level_is_lowercased():
    data = {**VALID_DATA, "risk": {"level": "Low", "rationale": "minimal blast radius"}}
    r = ReviewResult.from_model_json(data)
    assert r.risk.level == "low"


def test_blank_summary_strings_are_dropped():
    data = {**VALID_DATA, "summary": ["Good change", "", "  ", "Another point"]}
    r = ReviewResult.from_model_json(data)
    assert r.summary == ["Good change", "Another point"]


def test_blank_suggested_tests_are_dropped():
    data = {**VALID_DATA, "suggested_tests": ["Valid test", "", "  ", "Another test"]}
    r = ReviewResult.from_model_json(data)
    assert r.suggested_tests == ["Valid test", "Another test"]


def test_blank_breaking_change_description_is_dropped():
    data = {**VALID_DATA, "breaking_changes": [{"description": "  ", "severity": "low"}]}
    r = ReviewResult.from_model_json(data)
    assert r.breaking_changes == []


def test_missing_fields_get_safe_defaults():
    r = ReviewResult.from_model_json({"risk": {"level": "low", "rationale": "safe"}})
    assert r.summary == []
    assert r.breaking_changes == []
    assert r.suggested_tests == []
    assert r.files_reviewed == 0
    assert r.truncated is False


def test_entirely_empty_dict_does_not_raise():
    r = ReviewResult.from_model_json({})
    assert r.risk.level == "low"
    assert r.files_reviewed == 0


# --- validate ---

def test_valid_result_has_no_problems():
    r = ReviewResult.from_model_json(VALID_DATA)
    assert r.validate() == []


def test_bad_risk_level_is_flagged():
    r = ReviewResult.from_model_json(VALID_DATA)
    r.risk.level = "critical"  # bypass coercion to test validate() directly
    problems = r.validate()
    assert any("risk.level" in p for p in problems)


def test_bad_breaking_change_severity_is_flagged():
    r = ReviewResult.from_model_json(VALID_DATA)
    r.breaking_changes[0].severity = "critical"
    problems = r.validate()
    assert any("severity" in p for p in problems)


def test_multiple_problems_all_reported():
    r = ReviewResult.from_model_json(VALID_DATA)
    r.risk.level = "critical"
    r.breaking_changes[0].severity = "extreme"
    problems = r.validate()
    assert len(problems) >= 2


def test_valid_risk_levels_all_pass():
    for level in ("low", "medium", "high"):
        data = {**VALID_DATA, "risk": {**VALID_DATA["risk"], "level": level}}
        r = ReviewResult.from_model_json(data)
        assert r.validate() == [], f"level '{level}' should be valid"


# --- to_dict ---

def test_to_dict_has_all_required_keys():
    r = ReviewResult.from_model_json(VALID_DATA)
    d = r.to_dict()
    assert set(d.keys()) == {
        "summary", "breaking_changes", "risk", "suggested_tests",
        "files_reviewed", "truncated",
    }


def test_to_dict_breaking_changes_are_dicts():
    r = ReviewResult.from_model_json(VALID_DATA)
    bc = r.to_dict()["breaking_changes"][0]
    assert isinstance(bc, dict)
    assert set(bc.keys()) == {"description", "severity"}


def test_to_dict_risk_shape():
    r = ReviewResult.from_model_json(VALID_DATA)
    risk = r.to_dict()["risk"]
    assert set(risk.keys()) == {"level", "rationale"}
    assert risk["level"] == "medium"


def test_to_dict_round_trips_through_from_model_json():
    r1 = ReviewResult.from_model_json(VALID_DATA)
    r2 = ReviewResult.from_model_json(r1.to_dict())
    assert r1.to_dict() == r2.to_dict()
