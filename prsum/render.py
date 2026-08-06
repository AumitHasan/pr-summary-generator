from __future__ import annotations

from prsum.models import ReviewResult

_RISK_BADGE = {"low": "🟢 low", "medium": "🟡 medium", "high": "🔴 high"}


def render_markdown(result: ReviewResult) -> str:
    """Render a ReviewResult as GitHub-flavoured markdown for a PR comment or CLI print."""
    parts: list[str] = []

    # Summary
    parts.append("## PR Summary\n")
    if result.summary:
        parts.extend(f"- {line}" for line in result.summary)
    else:
        parts.append("None.")
    parts.append("")

    # Breaking changes
    parts.append("## Breaking Changes\n")
    if result.breaking_changes:
        for bc in result.breaking_changes:
            badge = _RISK_BADGE.get(bc.severity, bc.severity)
            parts.append(f"- **[{badge}]** {bc.description}")
    else:
        parts.append("None.")
    parts.append("")

    # Risk
    badge = _RISK_BADGE.get(result.risk.level, result.risk.level)
    parts.append(f"## Risk: {badge}\n")
    parts.append(result.risk.rationale or "_No rationale provided._")
    parts.append("")

    # Suggested tests
    parts.append("## Suggested Tests\n")
    if result.suggested_tests:
        parts.extend(f"- [ ] {t}" for t in result.suggested_tests)
    else:
        parts.append("None.")
    parts.append("")

    # Footer
    footer = f"_Reviewed {result.files_reviewed} file(s)._"
    if result.truncated:
        footer += " ⚠️ _Some files were dropped due to diff size limits._"
    parts.append("---")
    parts.append(footer)

    return "\n".join(parts) + "\n"
