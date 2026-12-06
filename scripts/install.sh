#!/usr/bin/env bash
# Link every <source>/<name> skill in this repo into a local agent's skill directory,
# so edits made here are picked up immediately without copying files around.
#
# Usage:
#   ./scripts/install.sh                       # links skills/ into ~/.claude/skills (Claude Code)
#   ./scripts/install.sh --target ~/.other-agent/skills
#   ./scripts/install.sh --copy                # copy instead of symlink (e.g. read-only home dirs)
#   ./scripts/install.sh --source <dir>        # link the skills in <dir> instead of skills/
#                                              # (relative to the repo root; repeatable)
#   ./scripts/install.sh --prune               # also remove stale links (see below)
#
# A link in the target that points into this repo but no longer leads to a skill -- the skill
# was renamed, moved or deleted -- is reported on every run and removed with --prune. Links
# that point anywhere else are never touched.

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
TARGET="${HOME}/.claude/skills"
MODE="link"
PRUNE=0
SOURCES=()

while [[ $# -gt 0 ]]; do
  case "$1" in
    --target) TARGET="$2"; shift 2 ;;
    --source) SOURCES+=("$2"); shift 2 ;;
    --copy) MODE="copy"; shift ;;
    --prune) PRUNE=1; shift ;;
    *) echo "Unknown argument: $1" >&2; exit 1 ;;
  esac
done

if [[ ${#SOURCES[@]} -eq 0 ]]; then
  SOURCES=("skills")
fi

mkdir -p "$TARGET"

for source in "${SOURCES[@]}"; do
  case "$source" in
    /*) source_dir="$source" ;;
    *) source_dir="$REPO_ROOT/$source" ;;
  esac
  if [[ ! -d "$source_dir" ]]; then
    echo "No such skill directory: $source_dir" >&2
    exit 1
  fi

  for skill_dir in "$source_dir"/*/; do
    skill_dir="${skill_dir%/}"
    name="$(basename "$skill_dir")"
    dest="$TARGET/$name"

    if [[ ! -f "$skill_dir/SKILL.md" ]]; then
      echo "skip (no SKILL.md): $name"
      continue
    fi

    if [[ -e "$dest" || -L "$dest" ]]; then
      echo "skip (exists): $name"
      continue
    fi

    if [[ "$MODE" == "copy" ]]; then
      cp -r "$skill_dir" "$dest"
      echo "copied: $name"
    else
      ln -s "$skill_dir" "$dest"
      echo "linked: $name -> $skill_dir"
    fi
  done
done

# Stale links: point into this repo, but there is no skill at the other end any more.
stale=0
for entry in "$TARGET"/*; do
  [[ -L "$entry" ]] || continue
  link_target="$(readlink "$entry")"
  case "$link_target" in
    "$REPO_ROOT"/*) ;;
    *) continue ;;
  esac
  [[ -f "$entry/SKILL.md" ]] && continue

  if [[ "$PRUNE" -eq 1 ]]; then
    rm "$entry"
    echo "pruned: $(basename "$entry") -> $link_target"
  else
    echo "stale: $(basename "$entry") -> $link_target"
    stale=1
  fi
done
if [[ "$stale" -eq 1 ]]; then
  echo "Stale links found (skills renamed, moved or removed). Re-run with --prune to remove them."
fi

echo "Done. Skills available under: $TARGET"
