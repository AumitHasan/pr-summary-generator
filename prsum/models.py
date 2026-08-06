from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

_VALID_LEVELS = {"low", "medium", "high"}


@dataclass
class BreakingChange:
    description: str
    severity: str  # low | medium | high


@dataclass
class Risk:
    level: str  # low | medium | high
    rationale: str


@dataclass
class ReviewResult:
    summary: list[str]
    breaking_changes: list[BreakingChange]
    risk: Risk
    suggested_tests: list[str]
    files_reviewed: int
    truncated: bool

    @classmethod
    def from_model_json(cls, data: dict[str, Any]) -> ReviewResult:
        """Build a ReviewResult from raw model output, coercing common malformations.

        Doesn't raise on near-misses: bare-string breaking changes are wrapped,
        wrong-case levels are lowercased, and blank strings are dropped.
        """
        summary = [
            s for s in data.get("summary", [])
            if isinstance(s, str) and s.strip()
        ]

        breaking_changes: list[BreakingChange] = []
        for bc in data.get("breaking_changes", []):
            if isinstance(bc, str):
                bc = {"description": bc, "severity": "medium"}
            if isinstance(bc, dict):
                desc = bc.get("description", "")
                sev = str(bc.get("severity", "medium")).lower()
                if desc.strip():
                    breaking_changes.append(BreakingChange(description=desc, severity=sev))

        raw_risk = data.get("risk", {})
        risk = Risk(
            level=str(raw_risk.get("level", "low")).lower(),
            rationale=raw_risk.get("rationale", ""),
        )

        suggested_tests = [
            s for s in data.get("suggested_tests", [])
            if isinstance(s, str) and s.strip()
        ]

        return cls(
            summary=summary,
            breaking_changes=breaking_changes,
            risk=risk,
            suggested_tests=suggested_tests,
            files_reviewed=int(data.get("files_reviewed", 0)),
            truncated=bool(data.get("truncated", False)),
        )

    def validate(self) -> list[str]:
        """Return a list of schema violations; empty list means valid."""
        problems: list[str] = []

        if not isinstance(self.summary, list):
            problems.append("summary must be a list")
        else:
            for i, s in enumerate(self.summary):
                if not isinstance(s, str) or not s.strip():
                    problems.append(f"summary[{i}] is blank or not a string")

        if not isinstance(self.breaking_changes, list):
            problems.append("breaking_changes must be a list")
        else:
            for i, bc in enumerate(self.breaking_changes):
                if bc.severity not in _VALID_LEVELS:
                    problems.append(
                        f"breaking_changes[{i}].severity '{bc.severity}' is not low|medium|high"
                    )

        if self.risk.level not in _VALID_LEVELS:
            problems.append(f"risk.level '{self.risk.level}' is not low|medium|high")

        if not isinstance(self.suggested_tests, list):
            problems.append("suggested_tests must be a list")
        else:
            for i, s in enumerate(self.suggested_tests):
                if not isinstance(s, str) or not s.strip():
                    problems.append(f"suggested_tests[{i}] is blank or not a string")

        if not isinstance(self.files_reviewed, int) or isinstance(self.files_reviewed, bool):
            problems.append("files_reviewed must be an int")

        if not isinstance(self.truncated, bool):
            problems.append("truncated must be a bool")

        return problems

    def to_dict(self) -> dict[str, Any]:
        return {
            "summary": self.summary,
            "breaking_changes": [
                {"description": bc.description, "severity": bc.severity}
                for bc in self.breaking_changes
            ],
            "risk": {"level": self.risk.level, "rationale": self.risk.rationale},
            "suggested_tests": self.suggested_tests,
            "files_reviewed": self.files_reviewed,
            "truncated": self.truncated,
        }
