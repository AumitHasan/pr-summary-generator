---
name: pr-summary-contract
description: >
  The output contract and house rules for the PR Summary Generator. Use this
  skill whenever you write, edit, or review any code, prompt, or test that
  produces, parses, validates, or renders a PR review result — including the
  summarization engine, the JSON schema, the prompt templates, the renderer, and
  the eval harness. Trigger it any time a change touches what the tool outputs or
  how that output is shaped, even if the request doesn't name "the contract"
  explicitly.
---

# PR summary output contract

Every summarization path in this project returns the same structured object. Get
this shape right and the CLI, the GitHub Action, and the evals all work from one
source of truth. Deviate and something downstream breaks silently.

## The schema

```json
{
  "summary": ["string", "..."],
  "breaking_changes": [
    {"description": "string", "severity": "low | medium | high"}
  ],
  "risk": {"level": "low | medium | high", "rationale": "string"},
  "suggested_tests": ["string", "..."],
  "files_reviewed": 0,
  "truncated": false
}
```

- `risk.level` and `breaking_changes[].severity` are exactly one of
  `low`, `medium`, `high` — lowercase.
- `summary` and `suggested_tests` are arrays of non-empty strings.
- `files_reviewed` (int) and `truncated` (bool) are set by the engine, not the
  model.

In code, this shape is defined once in `prsum/models.py` as `ReviewResult`.
Never assemble a result as a loose dict elsewhere — build a `ReviewResult` and
render or serialize from it.

## Content rules (what goes in each field)

- **summary** — 2–6 plain-language points: what changed and why. Name the
  specific function, endpoint, or file rather than saying "various changes".
- **breaking_changes** — only genuine public-contract changes: API shape,
  function signature, exported/renamed/removed symbol, DB schema, config key.
  An internal refactor with no external effect is *not* a breaking change.
  Empty list when there are none.
- **risk** — weigh blast radius and test coverage. Auth, payments, data
  migrations, and deletions push risk up; absent tests push it up. The rationale
  is one line and must reference *why*, not just restate the level.
- **suggested_tests** — concrete scenarios a reviewer should confirm exist
  ("Expired token is rejected"), not process instructions ("write a unit test").

## Robustness rules

The model sometimes returns slightly-off JSON. The engine must degrade, not
crash:

- Parse tolerantly: strip ``` fences, and fall back to the outermost `{...}`
  span if a direct `json.loads` fails.
- Coerce in `ReviewResult.from_model_json`: a bare-string breaking change becomes
  an object; a wrong-case level (`"MEDIUM"`) is lowercased; blank strings are
  dropped.
- `validate()` returns a list of problems (empty == valid). Evals assert it's
  empty; they do **not** assert exact text — generated wording varies and
  exact-match tests would be brittle.

## Prompt rules

- The prompt templates live in `prompts/summarize.md` and are loaded at runtime.
  Do not inline prompt text in `.py` files.
- The system prompt must instruct the model to return **only** the JSON object —
  no prose, no markdown fences. (The parser tolerates fences anyway, as a belt-
  and-braces measure.)
- There are three user templates — single-pass, map (one file), and reduce
  (synthesis). Keep all three in sync with this schema when you change it.

## When you change the schema

Changing the shape touches five places — update them together in one milestone:
`prsum/models.py`, `prompts/summarize.md` (all three templates), `prsum/render.py`,
the tests, and this skill. Then note the change in `DECISIONS.md`.
