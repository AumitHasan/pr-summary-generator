# Decisions Log

Short record of *why*, not *what*. The what is in the code; this is the
reasoning behind it, kept so each choice can be revisited. Updated as the build
proceeds rather than written after the fact.

## D1 — Structured JSON output, markdown rendered from it
The example output is prose, but emitting structured data first means we can
(a) validate it in evals, (b) render the same result as a CLI print, a PR
comment, or a future dashboard, and (c) detect regressions objectively.
Prose-only output is not testable. Cost: one schema to maintain.

## D2 — Map-reduce for large diffs, single-pass for small ones
A big PR blows the context budget *and* dilutes attention across files.
Summarizing per-file then synthesizing keeps each call focused and scales. The
map-reduce interface exists from the first version even where behavior is
simple, because retrofitting it later would touch every call site. Not "just use
a bigger context window": the win is focus, not only capacity.

## D3 — Diff-only context in v1 (no repo checkout)
Reading the full repo for cross-file context is valuable but expensive and slow,
and not needed to prove the concept. v1 reasons over the diff alone and says so
in the risk rationale when a change's safety depends on unseen code. Documented
as a known limit rather than hidden.

## D4 — Python
For an LLM tool the Python SDK and eval tooling are cleanest, and Python is the
expected lingua franca for this kind of work. If the org standardizes on
TypeScript, matching the house language would be the better call and Actions
have tighter TS support; that trade-off was considered and Python won on tooling.

## D5 — Core engine + two thin entry points (CLI + Action)
The summarization logic has no knowledge of *where* the diff came from. `cli.py`
and `action/` are thin adapters. This keeps the core unit-testable without a
network or a webhook, and lets one engine back multiple surfaces (a future MCP
server included).

## D6 — Model choice: Sonnet by default, configurable
Summarization is a fast, high-volume task where Sonnet's speed/cost fits better
than a frontier model, with quality more than sufficient for a review aid. The
model ID is read from an env var so it can be swapped without a code change
(e.g. a heavier model for a harder audit pass).

## D7 — Deterministic parts unit-tested; the model call checked structurally
Diff parsing and rendering are deterministic and covered by exact-match unit
tests. Generated text is checked for schema validity in evals rather than
asserted exact, because exact-match assertions on model output are brittle.

## D8 — Switched to Groq for eval (free tier, no Anthropic credits needed)
Using Groq (`llama-3.3-70b-versatile`) for evaluation runs. Engine design is
model-agnostic by D6 — swapping required one file change (`prsum/summarize.py`):
`_call_model` now uses `client.chat.completions.create` with system/user as
separate message dicts (OpenAI-compatible shape), and the default client is
`groq.Groq()`. `groq` replaces `anthropic` in `requirements.txt`.
Will switch back to Claude Sonnet once org API key is available — only the
`client` object and `_DEFAULT_MODEL` need updating at that point.
