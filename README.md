# PR Summary Generator

Reads a Git diff and produces a structured review aid: a concise summary, flagged
breaking changes, a risk rating, and concrete suggested test cases. Works as a
local CLI tool and as a GitHub Action that comments on pull requests automatically.

---

## What it produces

Given any unified diff, the tool returns four things:

| Section | Description |
|---|---|
| **Summary** | 2–6 plain-language points — what changed and why |
| **Breaking Changes** | Public-contract changes only (renamed exports, changed signatures, schema edits) with severity |
| **Risk** | `low / medium / high` with a one-line rationale |
| **Suggested Tests** | Concrete scenarios a reviewer should confirm exist |

Output is JSON first; the markdown comment and CLI print are both rendered from that
structure, so the same result drives every surface.

---

## Architecture

```
git diff ───► cli.py ──────────────────┐
                                       ▼
GitHub PR ──► action/entrypoint.py ──► prsum/summarize.py ──► LLM (Groq)
                                               │
                                       prsum/models.py
                                       (ReviewResult)
                                               │
                                       prsum/render.py
                                               │
                                    markdown / JSON output
```

### Module map

| Path | Role |
|---|---|
| `prsum/diff.py` | Splits a unified diff into one `FileDiff` per changed file |
| `prsum/summarize.py` | Routes single-pass or map-reduce; loads prompts at runtime from `prompts/summarize.md`; injectable client for testing |
| `prsum/models.py` | `ReviewResult` dataclass; `from_model_json()` coerces malformed model output; `validate()` checks schema |
| `prsum/render.py` | Renders a `ReviewResult` to GitHub-flavoured markdown with risk badges |
| `cli.py` | Thin adapter: reads diff from stdin or `--file`, calls the engine, prints markdown or JSON |
| `action/entrypoint.py` | Fetches the PR diff via GitHub REST API; calls the engine; upserts a single sticky comment |
| `prompts/summarize.md` | All prompt text — system, single-pass, map, and reduce templates. Never inlined in code |
| `evals/run.py` | Batch eval harness: runs the engine over every `*.diff` in `evals/cases/` and validates schema |

### Size-based routing

Diffs under 400 changed lines → one single-pass call.
Diffs over 400 lines → map-reduce: each file is summarised independently, then
the per-file findings are synthesised into one result. Files beyond 40 are
dropped and `truncated` is set `true`.

---

## Setup

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
# open .env and set GROQ_API_KEY
# free key at console.groq.com
```

### Environment variables

| Variable | Default | Required |
|---|---|---|
| `GROQ_API_KEY` | — | Yes |
| `PRSUM_MODEL` | `llama-3.3-70b-versatile` | No |
| `PRSUM_MAX_TOKENS` | `1500` | No |

---

## CLI usage

```bash
# pipe a diff from git
git diff main | python cli.py

# read from a file
python cli.py --file changes.diff

# output raw JSON instead of markdown
python cli.py --file changes.diff --json

# override the model for one run
python cli.py --file changes.diff --model llama-3.1-8b-instant
```

Empty input exits 1 with a usage hint. Missing file exits 1 with the OS error.

### Example output

```
## PR Summary

- Renamed auth function to authenticate
- Added password complexity validation using a regex
- Updated make_token to include configurable token expiry

## Breaking Changes

- **[🔴 high]** Renamed auth() -> authenticate(); all callers must update

## Risk: 🟡 medium

Touches authentication flow; verify_hash replaces plaintext comparison but
depends on code not visible in this diff.

## Suggested Tests

- [ ] Valid credentials issue a token
- [ ] Expired token is rejected
- [ ] Password below complexity threshold raises ValueError
- [ ] remember_me=True produces a 30-day token

---
_Reviewed 2 file(s)._
```

---

## Running tests

No API key needed — the engine tests use a fake client.

```bash
pytest
# 79 passed
```

The test suite covers:
- `tests/test_diff.py` — diff parser (exact-match)
- `tests/test_models.py` — `ReviewResult` validation and coercion
- `tests/test_render.py` — markdown renderer (exact-match)
- `tests/test_engine.py` — engine routing (single-pass vs map-reduce), JSON tolerance, env-var wiring, failure handling

---

## Eval harness

Runs the engine over saved real diffs, validates each result against the schema,
and prints a rendered markdown preview per case.

```bash
python evals/run.py
```

Add more cases from real merged PRs:

```bash
gh pr diff <NUMBER> > evals/cases/<name>.diff
python evals/run.py
```

Exit 0 = all cases schema-valid. Exit 1 = a violation was found (details printed
inline) or the `evals/cases/` directory has no `.diff` files.

---

## GitHub Action

Copy the workflow template to your repository:

```bash
cp action/pr-summary.yml .github/workflows/pr-summary.yml
```

Add `GROQ_API_KEY` to your repository secrets (Settings → Secrets → Actions).
`GITHUB_TOKEN` is provided automatically by GitHub — no configuration needed.

The action fires on every PR open, push, and reopen. It posts a comment the first
time and updates that same comment on every subsequent push, identified by a hidden
HTML marker (`<!-- pr-summary-generator -->`), so it never duplicates.

---

## Switching LLM provider

The engine is provider-agnostic. Any client with a `.chat.completions.create()`
method works (OpenAI-compatible shape). To switch back to Anthropic Claude:

1. `prsum/summarize.py` — change `_DEFAULT_MODEL` and `client = groq.Groq()` to
   `client = anthropic.Anthropic()` (uses `client.messages.create` shape — also
   update `_call_model` accordingly)
2. `requirements.txt` — swap `groq` for `anthropic`
3. Rename `GROQ_API_KEY` → `ANTHROPIC_API_KEY` in `.env`, `.env.example`, and the
   Action workflow

---

## Project structure

```
prsum/              core engine (no GitHub or CLI imports)
cli.py              local entry point
action/
  entrypoint.py     GitHub Action entry point
  pr-summary.yml    workflow template to copy to .github/workflows/
prompts/
  summarize.md      all prompt templates (loaded at runtime)
evals/
  run.py            eval harness
  cases/            *.diff files for batch eval
tests/              unit tests (pytest)
SPEC.md             output contract (source of truth)
DECISIONS.md        design decisions log
docs/BUILD_PLAN.md  milestone-by-milestone build plan
```
