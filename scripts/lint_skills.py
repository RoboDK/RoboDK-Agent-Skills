#!/usr/bin/env python3
"""Validate every <dir>/<name>/SKILL.md against the CONTRIBUTING.md schema.

    python scripts/lint_skills.py              # lints skills/
    python scripts/lint_skills.py <dir> ...    # lints the given skill directories instead

Checks, per skill:
  - SKILL.md exists and has YAML frontmatter (--- ... ---)
  - frontmatter `name` is present and matches the directory name
  - frontmatter `description` is present and non-trivial
  - every `related_skills` entry names a skill that exists
  - relative Markdown links ([text](path)) point at a file that exists. Links shown as code
    (inline or in a fenced block) are examples and are not checked, nor are *.template.md
    files, whose links are placeholders by design
  - no hardcoded personal/machine-specific absolute paths (/home/<user>/..., /Users/<user>/...,
    C:\\Users\\<user>\\...)

A folder that holds nothing but build artifacts (__pycache__, *.egg-info) is skipped with a
note: it is what a renamed or moved skill leaves behind, not a broken skill.

Exits non-zero (and prints every failure) if anything is wrong, so this can run as-is in CI.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from urllib.parse import unquote

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DIRS = ["skills"]

FRONTMATTER_RE = re.compile(r"^---\n(.*?)\n---\n", re.DOTALL)
RELATED_RE = re.compile(r"^\s+related_skills:\s*\[(.*?)\]\s*$", re.MULTILINE)
# [text](target) -- target without spaces; images too. External and in-page links are skipped.
MD_LINK_RE = re.compile(r"\]\(([^)\s]+)\)")
INLINE_CODE_RE = re.compile(r"`[^`]*`")
EXTERNAL_LINK_RE = re.compile(r"^(?:[a-z][a-z0-9+.-]*:|#)", re.IGNORECASE)
# A personal home directory: write these `~`-relative instead.
PERSONAL_PATH_RE = re.compile(
    r"/home/[a-zA-Z0-9_.-]+"
    r"|/Users/(?!Shared\b)[a-zA-Z0-9_.-]+"
    r"|[A-Za-z]:[\\/]Users[\\/](?!Public\b)[a-zA-Z0-9_.-]+"
)

ARTIFACT_SUFFIXES = {".pyc", ".pyo"}
ARTIFACT_NAMES = {".DS_Store", "Thumbs.db"}


def is_build_artifact(path: Path, root: Path) -> bool:
    parts = path.relative_to(root).parts
    return (
        any(p == "__pycache__" or p.endswith(".egg-info") for p in parts)
        or path.suffix in ARTIFACT_SUFFIXES
        or path.name in ARTIFACT_NAMES
    )


def only_build_artifacts(skill_dir: Path) -> bool:
    return all(
        is_build_artifact(f, skill_dir) for f in skill_dir.rglob("*") if f.is_file()
    )


def parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    """Return (top-level fields, raw frontmatter block)."""
    match = FRONTMATTER_RE.match(text)
    if not match:
        return {}, ""
    fields: dict[str, str] = {}
    for line in match.group(1).splitlines():
        if ":" in line and not line.startswith((" ", "\t")):
            key, _, value = line.partition(":")
            fields[key.strip()] = value.strip()
    return fields, match.group(1)


def skill_dirs(root: Path) -> list[Path]:
    return sorted(p for p in root.iterdir() if p.is_dir())


def check_skill(skill_dir: Path, known_skills: set[str]) -> list[str]:
    errors: list[str] = []
    skill_md = skill_dir / "SKILL.md"

    if not skill_md.exists():
        return [f"{skill_dir.name}: missing SKILL.md"]

    text = skill_md.read_text(encoding="utf-8")
    fields, raw = parse_frontmatter(text)

    if not fields:
        errors.append(f"{skill_dir.name}: SKILL.md has no YAML frontmatter")
        return errors

    name = fields.get("name")
    if not name:
        errors.append(f"{skill_dir.name}: frontmatter missing `name`")
    elif name != skill_dir.name:
        errors.append(
            f"{skill_dir.name}: frontmatter name '{name}' does not match directory name"
        )

    description = fields.get("description", "")
    if not description or len(description) < 20:
        errors.append(f"{skill_dir.name}: frontmatter `description` is missing or too short")

    related = RELATED_RE.search(raw)
    if related:
        for entry in (e.strip() for e in related.group(1).split(",")):
            if entry and entry not in known_skills:
                errors.append(
                    f"{skill_dir.name}: related_skills names '{entry}', which is not a skill here"
                )

    for md_file in sorted(skill_dir.rglob("*.md")):
        rel = md_file.relative_to(REPO_ROOT)
        content = md_file.read_text(encoding="utf-8", errors="replace")
        check_links = not md_file.name.endswith(".template.md")
        in_fence = False
        for lineno, line in enumerate(content.splitlines(), start=1):
            if PERSONAL_PATH_RE.search(line):
                errors.append(
                    f"{rel}:{lineno}: hardcoded personal path - use `~` "
                    f"(home-relative) instead: {line.strip()[:100]}"
                )
            if line.lstrip().startswith(("```", "~~~")):
                in_fence = not in_fence
                continue
            if in_fence or not check_links:
                continue
            for target in MD_LINK_RE.findall(INLINE_CODE_RE.sub("", line)):
                if EXTERNAL_LINK_RE.match(target):
                    continue
                path = unquote(target.split("#", 1)[0])
                if path and not (md_file.parent / path).exists():
                    errors.append(f"{rel}:{lineno}: link target does not exist: {target}")

    return errors


def main(argv: list[str]) -> int:
    roots: list[Path] = []
    for arg in argv or DEFAULT_DIRS:
        root = Path(arg)
        if not root.is_absolute():
            root = REPO_ROOT / root
        if not root.is_dir():
            print(f"No skill directory found at {root}", file=sys.stderr)
            return 1
        roots.append(root)

    # A skill may relate to one in skills/ whichever directory is being linted.
    known_roots = list(roots)
    default_root = REPO_ROOT / DEFAULT_DIRS[0]
    if default_root.is_dir() and default_root not in known_roots:
        known_roots.append(default_root)
    known_skills = {
        d.name for root in known_roots for d in skill_dirs(root) if (d / "SKILL.md").exists()
    }

    all_errors: list[str] = []
    checked = 0
    for root in roots:
        for skill_dir in skill_dirs(root):
            if not (skill_dir / "SKILL.md").exists() and only_build_artifacts(skill_dir):
                print(
                    f"note: skipping {skill_dir.relative_to(REPO_ROOT)} - only build "
                    "artifacts, left behind by a moved or renamed skill; safe to delete"
                )
                continue
            checked += 1
            all_errors.extend(check_skill(skill_dir, known_skills))

    if all_errors:
        print(f"skill-lint: {len(all_errors)} issue(s) found\n")
        for error in all_errors:
            print(f"  - {error}")
        return 1

    print(f"skill-lint: all {checked} skills OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
