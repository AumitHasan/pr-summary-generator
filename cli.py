#!/usr/bin/env python3
"""Generate a structured review aid from a Git diff.

Usage:
  git diff main | python cli.py
  python cli.py --file changes.diff [--json] [--model MODEL]
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from prsum.render import render_markdown
from prsum.summarize import summarize_diff


def _load_dotenv() -> None:
    """Load key=value pairs from a .env file next to this script into os.environ.

    Skips keys already set in the environment so shell exports always win.
    Silently does nothing if the file is absent.
    """
    env_path = Path(__file__).parent / ".env"
    try:
        with open(env_path) as fh:
            for line in fh:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, _, value = line.partition("=")
                key = key.strip()
                value = value.strip().strip('"').strip("'")
                if key and key not in os.environ:
                    os.environ[key] = value
    except FileNotFoundError:
        pass


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Generate a structured review aid from a Git diff.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "examples:\n"
            "  git diff main | python cli.py\n"
            "  python cli.py --file changes.diff\n"
            "  python cli.py --file changes.diff --json\n"
            "  python cli.py --file changes.diff --model llama-3.1-8b-instant\n"
        ),
    )
    parser.add_argument(
        "--file", metavar="PATH",
        help="read diff from FILE instead of stdin",
    )
    parser.add_argument(
        "--json", action="store_true", dest="as_json",
        help="output raw JSON instead of markdown",
    )
    parser.add_argument(
        "--model", metavar="MODEL",
        help="model to use (overrides $PRSUM_MODEL)",
    )
    return parser


def main() -> None:
    _load_dotenv()
    args = _build_parser().parse_args()

    if args.file:
        try:
            with open(args.file) as fh:
                diff_text = fh.read()
        except OSError as exc:
            print(f"Error: cannot read '{args.file}': {exc}", file=sys.stderr)
            sys.exit(1)
    else:
        diff_text = sys.stdin.read()

    if not diff_text.strip():
        print(
            "Error: no diff provided.\n"
            "\n"
            "Supply a diff via stdin or --file:\n"
            "  git diff main | python cli.py\n"
            "  python cli.py --file changes.diff",
            file=sys.stderr,
        )
        sys.exit(1)

    kwargs: dict = {}
    if args.model:
        kwargs["model"] = args.model

    result = summarize_diff(diff_text, **kwargs)

    if args.as_json:
        print(json.dumps(result.to_dict(), indent=2))
    else:
        sys.stdout.write(render_markdown(result))


if __name__ == "__main__":
    main()
