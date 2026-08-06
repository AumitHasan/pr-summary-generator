#!/usr/bin/env python3
"""GitHub Action entry point: fetch a PR diff, summarize it, upsert a comment.

Reads GITHUB_TOKEN, GITHUB_REPOSITORY, and PR_NUMBER from the environment.
All GitHub REST calls are made with urllib (stdlib) — no extra dependencies.
The token is never written to stdout or stderr.
"""
from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request

from prsum.render import render_markdown
from prsum.summarize import summarize_diff

_MARKER = "<!-- pr-summary-generator -->"
_GH_API = "https://api.github.com"


def _gh(
    path: str,
    *,
    token: str,
    accept: str = "application/vnd.github+json",
    method: str = "GET",
    payload: dict | None = None,
) -> bytes:
    """Make one GitHub REST API call and return the raw response bytes.

    Raises urllib.error.HTTPError on 4xx/5xx. Never logs the token.
    """
    url = f"{_GH_API}{path}" if path.startswith("/") else path
    req = urllib.request.Request(url, method=method)
    req.add_header("Authorization", f"Bearer {token}")
    req.add_header("Accept", accept)
    req.add_header("X-GitHub-Api-Version", "2022-11-28")
    req.add_header("User-Agent", "pr-summary-generator")
    if payload is not None:
        req.data = json.dumps(payload).encode()
        req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req) as resp:
        return resp.read()


def _fetch_diff(repo: str, pr_number: str, token: str) -> str:
    """Return the unified diff for a pull request as a string."""
    raw = _gh(
        f"/repos/{repo}/pulls/{pr_number}",
        token=token,
        accept="application/vnd.github.v3.diff",
    )
    return raw.decode()


def _find_marker_comment(repo: str, pr_number: str, token: str) -> int | None:
    """Return the comment ID of an existing marker comment, or None.

    Scans the first 100 issue comments — enough for all but the most
    heavily-discussed PRs, and avoids unbounded pagination.
    """
    raw = _gh(
        f"/repos/{repo}/issues/{pr_number}/comments?per_page=100",
        token=token,
    )
    for comment in json.loads(raw):
        if _MARKER in comment.get("body", ""):
            return comment["id"]
    return None


def _upsert_comment(repo: str, pr_number: str, token: str, body: str) -> None:
    """PATCH the existing marker comment or POST a new one."""
    comment_id = _find_marker_comment(repo, pr_number, token)
    if comment_id is not None:
        _gh(
            f"/repos/{repo}/issues/comments/{comment_id}",
            token=token,
            method="PATCH",
            payload={"body": body},
        )
    else:
        _gh(
            f"/repos/{repo}/issues/{pr_number}/comments",
            token=token,
            method="POST",
            payload={"body": body},
        )


def main() -> None:
    token = os.environ.get("GITHUB_TOKEN", "")
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    pr_number = os.environ.get("PR_NUMBER", "")

    missing = [
        name
        for name, val in [
            ("GITHUB_TOKEN", token),
            ("GITHUB_REPOSITORY", repo),
            ("PR_NUMBER", pr_number),
        ]
        if not val
    ]
    if missing:
        print(f"Error: missing required env vars: {', '.join(missing)}", file=sys.stderr)
        sys.exit(1)

    try:
        diff_text = _fetch_diff(repo, pr_number, token)
    except urllib.error.HTTPError as exc:
        print(f"Error fetching PR diff: HTTP {exc.code} {exc.reason}", file=sys.stderr)
        sys.exit(1)

    if not diff_text.strip():
        print("PR has no diff — nothing to summarize.", file=sys.stderr)
        sys.exit(0)

    result = summarize_diff(diff_text)
    comment_body = f"{_MARKER}\n{render_markdown(result)}"

    try:
        _upsert_comment(repo, pr_number, token, comment_body)
    except urllib.error.HTTPError as exc:
        print(f"Error posting comment: HTTP {exc.code} {exc.reason}", file=sys.stderr)
        sys.exit(1)

    print(f"PR summary posted on {repo}#{pr_number}.")


if __name__ == "__main__":
    main()
