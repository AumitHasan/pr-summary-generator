# PR Summary Generator

Reads a Git diff or pull request and produces a review aid: a concise summary,
flagged breaking changes, a risk rating, and suggested test cases.

I build this from a written spec rather than ad hoc: the contract and design are
fixed up front in these documents, and the implementation is generated against
them one milestone at a time (I drive Claude Code / Codex, reviewing each step
before it lands). This README is the index to the planning docs; the code is
produced by following them.

## Planning documents

| File | Role |
|------|------|
| `SPEC.md` | The contract — inputs, output schema, behaviour. Fixed before code. |
| `DECISIONS.md` | Why the design is the way it is. Updated as the build proceeds. |
| `docs/BUILD_PLAN.md` | The build, broken into ordered milestones. Each milestone has its acceptance check, the prompt to drive the agent, and its commit. **Start here to build.** |
| `CLAUDE.md` | Repo rules Claude Code loads automatically. |
| `AGENTS.md` | The same rules for Codex and other agents. |
| `.claude/skills/pr-summary-contract/SKILL.md` | Skill pinning the output contract and house rules for any summarization work. |
| `prompts/summarize.md` | The versioned prompt — system, single-pass, map, and reduce templates. Loaded at runtime. |
| `evals/cases/login_validation.diff` | A sample diff so the eval harness has something to run. |

## Build process

1. Commit these planning files first.
2. Open the agent at the repo root so it loads `CLAUDE.md` / `AGENTS.md` and the skill.
3. Work through `docs/BUILD_PLAN.md` in order — one milestone per prompt, review
   the diff, run the acceptance check, commit.
4. After the eval milestone, add a few real merged-PR diffs to `evals/cases/`,
   run the harness, and record what it got right and wrong in `DECISIONS.md`.

## Design in one line

A small core engine that knows nothing about where a diff comes from, wrapped by
two thin adapters (a CLI and a GitHub Action). Structured JSON is produced first;
every surface renders from it. Large diffs are handled by map-reduce. See
`SPEC.md` and `DECISIONS.md` for the reasoning.
