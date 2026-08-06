# CLAUDE.md

Guidance for coding agents working in this repo. Read this, `SPEC.md`, and the
current milestone in `docs/BUILD_PLAN.md` before writing code.

## What this project is

A PR Summary Generator: reads a Git diff or PR and produces a structured review
aid (summary, breaking changes, risk, suggested tests). A small core engine with
two thin entry points — a CLI and a GitHub Action. Full contract in `SPEC.md`.

## How we build here

- **One milestone at a time.** Do exactly the milestone the user names in
  `docs/BUILD_PLAN.md`. Don't jump ahead or scaffold future milestones.
- **Deterministic parts get exact unit tests. Model output does not.** Diff
  parsing and rendering are asserted precisely; generated text is only checked
  for schema validity (see `DECISIONS.md` D7).
- **Run `pytest` before you say a milestone is done.** Report the result.
- **Prompts live in `prompts/summarize.md`, never inline in code.** Load and
  template them at runtime.
- **The core never imports GitHub or CLI concerns.** `prsum/` knows nothing about
  where a diff came from. Adapters (`cli.py`, `action/`) depend on the core, not
  the reverse.

## Conventions

- Python 3.12, standard library plus the `anthropic` SDK. No other runtime deps
  without a note in `DECISIONS.md`.
- Config via env: `ANTHROPIC_API_KEY` (required), `PRSUM_MODEL` (default
  `claude-sonnet-5`), `PRSUM_MAX_TOKENS` (default `1500`). Never hardcode the
  model ID.
- The Anthropic client is injectable (`summarize_diff(..., client=None)`) so
  tests run with a fake and no network.
- Output shape is defined once in `prsum/models.py`. Everything renders from a
  `ReviewResult`; don't build ad-hoc dicts elsewhere.
- Type hints on public functions. Docstrings say *why*, not *what*.

## The output contract

Every summarization path must return JSON matching the schema in `SPEC.md` and
the `pr-summary-contract` skill in `.claude/skills/`. When generating or editing
any summarization logic or prompt, follow that skill.

## Security

- Never write secrets to logs or commits. `.env` is gitignored; keep it that way.
- The GitHub Action uses the Actions-provided `GITHUB_TOKEN` and the REST API —
  no MCP, no personal tokens in code.

## Definition of done for a milestone

Acceptance check in the milestone passes, `pytest` is green, the diff does only
what the milestone asked, and any non-obvious choice is noted in `DECISIONS.md`.
