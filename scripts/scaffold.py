#!/usr/bin/env python3
"""Scaffold a new renewvan/driver-<entity> repo from this repo's tokenized
`template/` tree. Used by the `renewvan-create-driver` skill (renewvan/skills),
which runs it after collecting entity-slug, entity-title, description and
target-dir from the user; don't hand-copy template files yourself.

Usage: scaffold.py [--owner <github-owner>] <entity-slug> <entity-title> <description> <target-dir>

--owner is the GitHub user or org the repo lives under (default: renewvan); it
only sets the manifest's source URL.
"""

from __future__ import annotations

import re
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
TEMPLATE_DIR = SCRIPT_DIR.parent / "template"

ENTITY_RE = re.compile(r"^[a-z][a-z0-9_]*$")
# GitHub's rule for user and org names: alphanumerics and single inner hyphens, max 39.
OWNER_RE = re.compile(r"^(?=.{1,39}$)[A-Za-z0-9]+(-[A-Za-z0-9]+)*$")
USAGE = "Usage: scaffold.py [--owner <github-owner>] <entity-slug> <entity-title> <description> <target-dir>"
DESCRIPTION_BAD_RE = re.compile(r'["\\\x00-\x1f]')
TOKEN_RE = re.compile(r"__(?:ENTITY|ENTITY_TITLE|PACKAGE|REPO|DRIVER|DESCRIPTION|YEAR|OWNER)__")


def main() -> None:
    args = sys.argv[1:]
    owner = "renewvan"
    if args[:1] == ["--owner"] and len(args) > 1:
        owner, args = args[1], args[2:]
    if len(args) != 4:
        print(USAGE, file=sys.stderr)
        raise SystemExit(1)
    if not OWNER_RE.match(owner):
        print(f"owner must be a GitHub user or org name (got: {owner!r})", file=sys.stderr)
        raise SystemExit(1)

    entity, entity_title, description, target_dir = args
    if not ENTITY_RE.match(entity):
        print(
            f"entity-slug must be lowercase alphanumeric/underscore, starting "
            f"with a letter (got: {entity!r})",
            file=sys.stderr,
        )
        raise SystemExit(1)

    package = f"driver_{entity}"
    repo = f"driver-{entity.replace('_', '-')}"
    tokens = {
        "__ENTITY__": entity,
        "__ENTITY_TITLE__": entity_title,
        "__PACKAGE__": package,
        "__REPO__": repo,
        "__DRIVER__": repo.removeprefix("driver-"),
        "__DESCRIPTION__": description,
        "__YEAR__": str(datetime.now(tz=timezone.utc).year),
        "__OWNER__": owner,
    }

    if DESCRIPTION_BAD_RE.search(description) or DESCRIPTION_BAD_RE.search(entity_title):
        print(
            'description and entity-title must not contain ", \\ or control characters '
            "(they are written into TOML and INI files)",
            file=sys.stderr,
        )
        raise SystemExit(1)

    target = Path(target_dir).expanduser().resolve()
    if target.exists():
        print(f"Target already exists: {target}", file=sys.stderr)
        raise SystemExit(1)

    if not TEMPLATE_DIR.is_dir():
        print(f"Template directory missing: {TEMPLATE_DIR}", file=sys.stderr)
        raise SystemExit(1)

    try:
        render(tokens, target)
    except BaseException:
        shutil.rmtree(target, ignore_errors=True)  # never leave a half-built repo behind
        raise

    print(f"Scaffolded {repo} at {target}")
    print(f"REPO={repo}  PACKAGE={package}")


def render(tokens: dict[str, str], target: Path) -> None:
    for src in sorted(TEMPLATE_DIR.rglob("*")):
        rel_str = str(src.relative_to(TEMPLATE_DIR))
        for token, value in tokens.items():
            rel_str = rel_str.replace(token, value)
        rel_str = rel_str.removesuffix(".tmpl")
        dest = target / rel_str

        if src.is_dir():
            dest.mkdir(parents=True, exist_ok=True)
            continue

        dest.parent.mkdir(parents=True, exist_ok=True)
        try:
            text = src.read_text()
        except UnicodeDecodeError:
            dest.write_bytes(src.read_bytes())
            continue
        for token, value in tokens.items():
            text = text.replace(token, value)
        dest.write_text(text)

    leftovers = [
        str(p.relative_to(target))
        for p in target.rglob("*")
        if p.is_file() and TOKEN_RE.search(p.name + _safe_text(p))
    ]
    if leftovers:
        raise RuntimeError(f"unreplaced __TOKEN__ placeholders in: {', '.join(leftovers)}")


def _safe_text(path: Path) -> str:
    try:
        return path.read_text()
    except UnicodeDecodeError:
        return ""


if __name__ == "__main__":
    main()
