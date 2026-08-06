# AGENTS.md

Instructions for any coding agent (Codex, and others that read `AGENTS.md`)
working in this repo. Claude Code reads `CLAUDE.md`; the rules are the same, kept
here so tool choice doesn't change behavior. If both files exist, they must agree
— update both together.

## Orientation

Before writing code, read in this order: `SPEC.md` (the contract), this file,
and the specific milestone you were asked to do in `docs/BUILD_PLAN.md`. Follow
the output rules in `.claude/skills/pr-summary-contract/SKILL.md`.

## Rules

1. **Do one milestone, not the whole plan.** Build exactly what the named
   milestone in `docs/BUILD_PLAN.md` specifies. Stop there.
2. **Keep the core pure.** `prsum/` must not import GitHub or CLI code. Adapters
   (`cli.py`, `action/`) depend on the core, never the reverse.
3. **Prompts stay in `prompts/summarize.md`.** Load them at runtime; never paste
   prompt text into `.py` files.
4. **One source of truth for output shape:** `prsum/models.py` / `ReviewResult`.
   Return that, render from it; no ad-hoc result dicts.
5. **Tests:** exact assertions on deterministic code (diff parsing, rendering);
   schema-validity checks only on model output. Use an injected fake client so
   tests need no network or API key. Run the test suite and report results
   before declaring done.
6. **Config via env**, never hardcoded: `ANTHROPIC_API_KEY`, `PRSUM_MODEL`
   (default `claude-sonnet-5`), `PRSUM_MAX_TOKENS` (default `1500`).
7. **No secrets in logs or commits.** `.env` stays gitignored. The Action uses
   the CI-provided `GITHUB_TOKEN` and the REST API — not MCP.
8. **Record non-obvious choices** in `DECISIONS.md` as you go, including any you
   reversed.

## Runtime

Python 3.12, standard library + the `anthropic` SDK only. Adding a dependency
requires a one-line justification in `DECISIONS.md`.
