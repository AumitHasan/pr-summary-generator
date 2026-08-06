# PR Summary Generator — Specification

> The contract, fixed before any code. The implementation (built per
> `docs/BUILD_PLAN.md`) must satisfy it; where the code and this document
> disagree, this document wins.

## Problem

Reviewing long pull requests takes time. Reviewers rebuild context from a raw
diff before they can give useful feedback. This tool does that first pass.

## What it produces

Given a Git diff (or a PR), a review aid with four parts:

1. **Summary** — concise, plain-language list of what changed and why.
2. **Breaking changes** — changes to a public contract: API shape, function
   signature, exported name, DB schema, config key, removed/renamed export.
3. **Risk** — one rating of `low | medium | high` with a one-line rationale.
4. **Suggested tests** — concrete cases a reviewer should confirm exist.

## Inputs

- A unified diff on **stdin** (dev/eval path): `git diff main | prsum`
- A **PR number + repo** (production path, via the GitHub Action).

Out of scope for v1: reading the full repository for cross-file context. The
tool reasons over the diff only (see DECISIONS.md D3).

## Output contract

The engine returns **structured JSON first**; human-readable markdown is rendered
*from* that structure. This separation is what makes the tool testable and lets
one result drive a CLI print, a PR comment, or a dashboard later.

```json
{
  "summary": ["Added login validation", "Refactored authentication service"],
  "breaking_changes": [
    {"description": "Renamed auth() -> authenticate()", "severity": "high"}
  ],
  "risk": {"level": "medium", "rationale": "Touches auth flow; no tests added."},
  "suggested_tests": ["Invalid password", "Expired token", "Remember Me persists"],
  "files_reviewed": 3,
  "truncated": false
}
```

- `risk.level` ∈ {`low`, `medium`, `high`}
- `breaking_changes[].severity` ∈ {`low`, `medium`, `high`}
- `summary` and `suggested_tests` are arrays of non-empty strings.
- `files_reviewed` is an int; `truncated` is a bool.

## The one hard problem: large diffs

A 4,000-line PR will not fit sensibly in one prompt, and one call skimming
everything produces weaker findings than focused calls. The engine handles this
with **map-reduce**:

- **Map:** summarize each changed file independently → per-file findings.
- **Reduce:** synthesize the per-file findings into one PR-level result,
  deduping and rolling risk up to the highest justified level.

Diffs under a size threshold skip the map step and use a single call.
`truncated` is set true if the diff exceeds hard limits and files were dropped.

## Non-goals for v1

- Gating merges (it comments; it does not approve or block).
- Writing the tests it suggests.
- Semantic analysis beyond what the model infers from the diff text.

## Definition of done

- Structured output validates against the schema above on every eval case.
- The map-reduce path yields one coherent result on a multi-file diff.
- CLI prints readable markdown from a piped `git diff`.
- The Action posts that markdown as a single (updated-in-place) PR comment.
- The eval harness runs the tool over saved real diffs and flags any schema
  violation.
