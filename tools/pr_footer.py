#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Removes from the description of a pull request the signature a tool may have pasted at its end.

    python tools/pr_footer.py --pr 312 [--apply]
    python tools/pr_footer.py --all [--apply]

Without --apply nothing is written: the script only says what would change. It reads GITHUB_TOKEN
and GITHUB_REPOSITORY (given by the workflow pr-description.yml) and changes one thing, the text of
a pull request. That text is data: it is read line by line, never run, never handed to a shell.
Standard library only, so the workflow has nothing to install.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.request

_SIGNATURE = re.compile(
    r"\s*[_*]?(?:🤖\s*)?Generated (?:by|with) \[[^\]]+\]\([^)\s]*\)[_*]?\s*", re.IGNORECASE
)
_SESSION = re.compile(r"\s*<?https?://\S+/session_[\w-]+>?\s*", re.IGNORECASE)
_RULE = re.compile(r"\s*-{3,}\s*")


def without_footer(text: str | None) -> str:
    """The text without its signature: only at the very end, with the line that set it apart.

    Any other text comes back exactly as it was, so running this twice changes nothing.
    """
    if not text:
        return ""
    lines = text.split("\n")

    def drop_blank() -> None:
        while lines and not lines[-1].strip():
            lines.pop()

    found = False
    drop_blank()
    while lines and (_SIGNATURE.fullmatch(lines[-1]) or _SESSION.fullmatch(lines[-1])):
        found = True
        lines.pop()
        drop_blank()
    if not found:
        return text
    if lines and _RULE.fullmatch(lines[-1]):
        lines.pop()
    drop_blank()
    return without_footer("\n".join(lines).rstrip())     # two of them can be stacked


def _ask(path: str, body: dict | None = None) -> object:
    request = urllib.request.Request(
        f"https://api.github.com/repos/{os.environ['GITHUB_REPOSITORY']}/pulls{path}",
        data=json.dumps(body).encode() if body is not None else None,
        method="PATCH" if body is not None else "GET",
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "pr-description",
        },
    )
    with urllib.request.urlopen(request, timeout=30) as answer:
        return json.load(answer)


def _every_pull_request() -> list[dict]:
    found: list[dict] = []
    page = 1
    while True:
        some = _ask(f"?state=all&per_page=100&page={page}")
        found += some
        if len(some) < 100:
            return found
        page += 1


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    which = parser.add_mutually_exclusive_group(required=True)
    which.add_argument("--pr", type=int, help="number of one pull request")
    which.add_argument("--all", action="store_true", help="every pull request")
    parser.add_argument("--apply", action="store_true", help="really write")
    args = parser.parse_args(argv)
    if not re.fullmatch(r"[\w.-]+/[\w.-]+", os.environ.get("GITHUB_REPOSITORY", "")) or not os.environ.get("GITHUB_TOKEN"):
        print("GITHUB_TOKEN and GITHUB_REPOSITORY are needed", file=sys.stderr)
        return 2
    pulls = _every_pull_request() if args.all else [_ask(f"/{args.pr}")]
    changed = 0
    for pull in pulls:
        before = pull.get("body") or ""
        after = without_footer(before)
        if after == before:
            continue
        changed += 1
        if args.apply:
            _ask(f"/{pull['number']}", {"body": after})
        print(f"#{pull['number']}: {'cleaned' if args.apply else 'would be cleaned'}")
    print(f"{len(pulls)} read, {changed} {'cleaned' if args.apply else 'to clean (nothing written)'}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
