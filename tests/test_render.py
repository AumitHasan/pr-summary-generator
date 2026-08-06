from prsum.models import BreakingChange, Risk, ReviewResult
from prsum.render import render_markdown

FULL_RESULT = ReviewResult(
    summary=["Added login validation", "Refactored authentication service"],
    breaking_changes=[
        BreakingChange(description="Renamed auth() -> authenticate()", severity="high"),
    ],
    risk=Risk(level="medium", rationale="Touches auth flow; no tests added."),
    suggested_tests=["Invalid password", "Expired token", "Remember Me persists"],
    files_reviewed=3,
    truncated=False,
)

EMPTY_RESULT = ReviewResult(
    summary=[],
    breaking_changes=[],
    risk=Risk(level="low", rationale="Trivial change."),
    suggested_tests=[],
    files_reviewed=1,
    truncated=False,
)


# --- section headings always present ---

def test_all_four_section_headings_present():
    md = render_markdown(FULL_RESULT)
    assert "## PR Summary" in md
    assert "## Breaking Changes" in md
    assert "## Risk:" in md
    assert "## Suggested Tests" in md


# --- summary section ---

def test_summary_items_rendered_as_bullets():
    md = render_markdown(FULL_RESULT)
    assert "- Added login validation" in md
    assert "- Refactored authentication service" in md


def test_empty_summary_renders_none():
    md = render_markdown(EMPTY_RESULT)
    # "None." must appear in the summary section (before "## Breaking Changes")
    summary_block = md.split("## Breaking Changes")[0]
    assert "None." in summary_block


# --- breaking changes section ---

def test_breaking_change_includes_description():
    md = render_markdown(FULL_RESULT)
    assert "Renamed auth() -> authenticate()" in md


def test_breaking_change_includes_severity_badge():
    md = render_markdown(FULL_RESULT)
    # high severity should show 🔴
    assert "🔴" in md


def test_empty_breaking_changes_renders_none():
    md = render_markdown(EMPTY_RESULT)
    bc_block = md.split("## Risk:")[0].split("## Breaking Changes")[-1]
    assert "None." in bc_block


# --- risk section ---

def test_risk_section_includes_badge():
    md = render_markdown(FULL_RESULT)
    assert "🟡" in md   # medium badge


def test_risk_section_low_badge():
    md = render_markdown(EMPTY_RESULT)
    assert "🟢" in md


def test_risk_section_includes_rationale():
    md = render_markdown(FULL_RESULT)
    assert "Touches auth flow; no tests added." in md


def test_risk_high_badge():
    result = ReviewResult(
        summary=["Delete users table"],
        breaking_changes=[],
        risk=Risk(level="high", rationale="Irreversible data deletion."),
        suggested_tests=[],
        files_reviewed=1,
        truncated=False,
    )
    md = render_markdown(result)
    assert "🔴" in md


# --- suggested tests section ---

def test_suggested_tests_rendered_as_checkboxes():
    md = render_markdown(FULL_RESULT)
    assert "- [ ] Invalid password" in md
    assert "- [ ] Expired token" in md
    assert "- [ ] Remember Me persists" in md


def test_empty_suggested_tests_renders_none():
    md = render_markdown(EMPTY_RESULT)
    tests_block = md.split("---")[0].split("## Suggested Tests")[-1]
    assert "None." in tests_block


# --- footer ---

def test_footer_includes_file_count():
    md = render_markdown(FULL_RESULT)
    assert "3 file(s)" in md


def test_footer_no_truncation_warning_when_not_truncated():
    md = render_markdown(FULL_RESULT)
    assert "dropped" not in md


def test_footer_truncation_warning_when_truncated():
    result = ReviewResult(
        summary=["Large PR"],
        breaking_changes=[],
        risk=Risk(level="low", rationale="Small changes."),
        suggested_tests=[],
        files_reviewed=40,
        truncated=True,
    )
    md = render_markdown(result)
    assert "dropped" in md
    assert "⚠️" in md


def test_footer_has_horizontal_rule():
    md = render_markdown(FULL_RESULT)
    assert "---" in md


# --- output is a string ending with newline ---

def test_output_ends_with_newline():
    assert render_markdown(FULL_RESULT).endswith("\n")
    assert render_markdown(EMPTY_RESULT).endswith("\n")
