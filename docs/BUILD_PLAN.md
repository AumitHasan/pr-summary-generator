# Build Plan

How I build this repo, in order. Each milestone is one focused unit of work and
one commit. The sequence is deliberate: the deterministic core (testable with no
API key) comes first, then the model layer, then the adapters, then evals — so
most of the code is provable before a single token is spent.

## Build process

Work one milestone at a time. Don't hand the agent the whole plan at once. For
each milestone:

1. Open the agent (Claude Code or Codex) at the repo root so it reads `CLAUDE.md`
   / `AGENTS.md` and the `pr-summary-contract` skill.
2. Give it that milestone's **Agent prompt**.
3. Review the proposed diff. Run the milestone's **Acceptance check**.
4. When the check passes, commit with the milestone's **Commit** message.
5. If the agent makes a design choice I don't want, correct it and add a note to
   `DECISIONS.md`.

One commit per milestone keeps the history readable and each change reviewable.

---

## M0 — Scaffold

**Intent:** empty, runnable project skeleton with tooling in place.

**Deliverables:** `requirements.txt` (`anthropic`), `.env.example`
(`ANTHROPIC_API_KEY`, optional `PRSUM_MODEL`, `PRSUM_MAX_TOKENS`), `.gitignore`
(`.env`, `__pycache__/`, `.pytest_cache/`, `.venv/`), empty package dir
`prsum/__init__.py`, a `tests/` dir, and `pytest` installed. The planning files
(`SPEC.md`, `DECISIONS.md`, `docs/`, `prompts/`, `.claude/`, `evals/cases/`)
already exist — leave them untouched.

**Acceptance check:** `python -c "import prsum"` succeeds; `pytest` runs (0 tests).

**Agent prompt:**
> Read SPEC.md and CLAUDE.md. Scaffold the project per M0 in docs/BUILD_PLAN.md:
> requirements.txt, .env.example, .gitignore, an empty `prsum/` package, and a
> `tests/` dir. Don't create any application code yet and don't touch the existing
> planning files. Then show me the tree.

**Commit:** `chore: scaffold project structure`

---

## M1 — Diff parser (deterministic)

**Intent:** turn a unified diff into per-file chunks. No model. This is what
makes map-reduce possible later.

**Deliverables:** `prsum/diff.py` with a `FileDiff` type (path + body, plus
`added_lines` / `removed_lines` / `changed_lines`), `split_by_file(diff_text)`,
and `total_changed_lines(files)`. Tests in `tests/test_diff.py`.

**Behavior to nail:** empty input -> empty list. Non-git patch (no `diff --git`
header) -> one chunk with path `(unknown)`. Each chunk keeps its `diff --git`
header so a per-file prompt has context. Prefer the post-change (`b/`) path.

**Acceptance check:** `pytest tests/test_diff.py` green, covering a two-file diff,
empty input, and a non-git patch.

**Agent prompt:**
> Implement `prsum/diff.py` per M1 in docs/BUILD_PLAN.md and SPEC.md. Split a
> unified diff into one FileDiff per changed file, preserving each file's
> `diff --git` header. Handle empty input and non-git patches as specified. Write
> `tests/test_diff.py` covering those cases. No LLM calls. Run pytest.

**Commit:** `feat: parse unified diff into per-file chunks`

---

## M2 — Result model + validation

**Intent:** the single source of truth for output shape.

**Deliverables:** `prsum/models.py` with `BreakingChange`, `Risk`, and
`ReviewResult` dataclasses; a `validate()` that returns a list of schema problems
(empty == valid); `to_dict()`; and `ReviewResult.from_model_json(data)` that
coerces defensively — a `breaking_changes` entry that's a bare string, a risk
level in the wrong case, blank strings dropped. Tests in `tests/test_models.py`.

**Why defensive:** the model can return slightly-off JSON. The tool should render
a near-miss, not crash. Assert this in tests.

**Acceptance check:** `pytest tests/test_models.py` green, including a coercion
case (string breaking-change -> object; `"MEDIUM"` -> `"medium"`; blanks dropped)
and a bad-risk-level case caught by `validate()`.

**Agent prompt:**
> Implement `prsum/models.py` per M2 in docs/BUILD_PLAN.md using the JSON contract
> in SPEC.md and the rules in the pr-summary-contract skill. Include a defensive
> `from_model_json` classmethod that coerces malformed model output instead of
> raising. Write `tests/test_models.py` covering validation and coercion. Run
> pytest.

**Commit:** `feat: structured ReviewResult with validation and coercion`

---

## M3 — Markdown renderer (deterministic)

**Intent:** render a `ReviewResult` to the PR-comment markdown. No model.

**Deliverables:** `prsum/render.py` with `render_markdown(result)` producing
Summary / Breaking changes / Risk / Suggested tests sections, risk badges, a
checkbox list for tests, and a footer noting files reviewed (and a warning when
`truncated`). Empty lists render a graceful "None" line. Tests in
`tests/test_render.py`.

**Acceptance check:** `pytest tests/test_render.py` green; a result with content
renders all sections; an empty-lists result renders the "None" fallbacks.

**Agent prompt:**
> Implement `prsum/render.py` per M3 in docs/BUILD_PLAN.md. Render a ReviewResult
> to markdown with the four sections from SPEC.md, risk badges, and a
> files-reviewed footer. Handle empty lists gracefully. Write
> `tests/test_render.py`. No LLM calls. Run pytest.

**Commit:** `feat: render ReviewResult to markdown`

---

## M4 — Summarize engine, single-pass

**Intent:** first real model call — small diff in, `ReviewResult` out.

**Deliverables:** `prsum/summarize.py` that loads the prompt sections from
`prompts/summarize.md`, exposes `summarize_diff(diff_text, *, model=..., client=None)`,
isolates the Anthropic call in a private `_call_model`, and extracts JSON
tolerantly (strip ``` fences; fall back to the outermost `{...}`). Model ID and
max tokens come from env (`PRSUM_MODEL` default `claude-sonnet-5`,
`PRSUM_MAX_TOKENS` default `1500`). Make `client` injectable so it can be tested
with a fake.

**Acceptance check:** with a fake client returning canned JSON,
`summarize_diff(small_diff, client=fake)` makes exactly one call and returns a
schema-valid result (add this as `tests/test_engine.py`). A real run with a key
on the sample diff produces a sensible summary.

**Agent prompt:**
> Implement `prsum/summarize.py` per M4 in docs/BUILD_PLAN.md and SPEC.md. Load
> prompt text from prompts/summarize.md (don't inline prompts). Expose
> `summarize_diff` with an injectable `client`, isolate the Anthropic call, and
> parse JSON tolerantly. Read model + max_tokens from env. Add
> `tests/test_engine.py` using a fake client to assert a single call and a valid
> result — no network in tests. Run pytest.

**Commit:** `feat: single-pass summarization via Anthropic API`

---

## M5 — Map-reduce for large diffs

**Intent:** scale to big PRs; route by size.

**Deliverables:** in `summarize.py`, a size threshold (`SINGLE_PASS_LINE_LIMIT`,
default 400) and a file cap (`MAX_FILES`, default 40). Above the threshold, MAP
each file with the map prompt, then REDUCE the per-file findings with the reduce
prompt into one result. A single file failing in the map step must not sink the
run (catch, insert a placeholder finding). Set `truncated` when files are
dropped, and always set `files_reviewed`.

**Acceptance check:** extend `tests/test_engine.py` — with the threshold lowered
and a fake client, a two-file diff makes 3 calls (2 map + 1 reduce) and the
result is schema-valid. Single-pass path still makes 1.

**Agent prompt:**
> Extend `prsum/summarize.py` per M5 in docs/BUILD_PLAN.md. Add size-based routing
> and a map-reduce path (map per file, then one reduce) using the map/reduce
> prompt sections. Tolerate a single file's map failure. Set truncated and
> files_reviewed. Extend test_engine.py to assert the 3-call map-reduce path with
> a fake client. Run pytest.

**Commit:** `feat: map-reduce path for large diffs`

---

## M6 — CLI

**Intent:** the dev + eval entry point.

**Deliverables:** `cli.py` reading a diff from stdin or `--file`, with `--json`
for raw structured output and `--model` to override. Empty input -> helpful
message + non-zero exit.

**Acceptance check:** `python cli.py --file evals/cases/login_validation.diff`
prints markdown; `--json` prints valid JSON; no input exits non-zero with a hint.

**Agent prompt:**
> Implement `cli.py` per M6 in docs/BUILD_PLAN.md. Read a diff from stdin or
> --file; support --json and --model; handle empty input with a clear message and
> non-zero exit. Run it against evals/cases/login_validation.diff both ways.

**Commit:** `feat: CLI entry point`

---

## M7 — GitHub Action wrapper

**Intent:** comment on real PRs. No MCP; plain REST + the Actions-provided token.

**Deliverables:** `action/entrypoint.py` that reads `GITHUB_TOKEN`,
`GITHUB_REPOSITORY`, `PR_NUMBER`; fetches the PR diff
(`Accept: application/vnd.github.v3.diff`); summarizes; and upserts a single
sticky comment (find an existing comment carrying a hidden marker and PATCH it,
else POST). Plus `action/pr-summary.yml` (a workflow to copy to
`.github/workflows/`) with `permissions: pull-requests: write`.

**Acceptance check:** code review only (no live PR needed here) — confirm it uses
the REST API, injects no secrets into logs, and updates rather than duplicates
comments. The real end-to-end test is opening a PR once the workflow is in place.

**Agent prompt:**
> Implement `action/entrypoint.py` and `action/pr-summary.yml` per M7 in
> docs/BUILD_PLAN.md. Use the GitHub REST API (not MCP) with the Actions-provided
> GITHUB_TOKEN to fetch the PR diff and upsert a single sticky comment via a
> hidden marker. The workflow must request pull-requests: write. Keep all GitHub
> logic out of the core engine.

**Commit:** `feat: GitHub Action that comments PR summaries`

---

## M8 — Eval harness

**Intent:** verify behaviour on real diffs, not one cherry-picked example.

**Deliverables:** `evals/run.py` that runs the engine over every `*.diff` in
`evals/cases/`, checks each result with `validate()`, prints a rendered preview
for inspection, and exits non-zero on any schema violation. Keep the provided
`login_validation.diff`; add real ones (below).

**Acceptance check:** `python evals/run.py` reports N/N schema-valid and prints
previews.

**Agent prompt:**
> Implement `evals/run.py` per M8 in docs/BUILD_PLAN.md. Run summarize_diff over
> every .diff in evals/cases/, assert schema validity with validate(), print a
> rendered markdown preview per case, and exit non-zero on any violation. Run it.

**Commit:** `test: eval harness over saved diffs`

**Then, by hand:** save a handful of diffs from real merged PRs —
`gh pr diff <N> > evals/cases/<name>.diff` — run the harness, and record in
`DECISIONS.md` where it did well and where it missed.

---

## Milestone commit history

```
chore: scaffold project structure
feat: parse unified diff into per-file chunks
feat: structured ReviewResult with validation and coercion
feat: render ReviewResult to markdown
feat: single-pass summarization via Anthropic API
feat: map-reduce path for large diffs
feat: CLI entry point
feat: GitHub Action that comments PR summaries
test: eval harness over saved diffs
docs: notes from running evals on real PRs
```

Read top to bottom: contract -> provable core -> model layer -> scale -> surfaces
-> evidence.
