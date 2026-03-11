#!/bin/bash
# ─────────────────────────────────────────────────────────────────
# release.sh — Bump version, update CHANGELOG, commit & push
#
# Usage:
#   ./release.sh patch "Fix benchmark link"
#   ./release.sh minor "Add maintenance analysis page"
#   ./release.sh major "Breaking: new data model"
#
# If no arguments given, runs interactively.
# ─────────────────────────────────────────────────────────────────

set -e

CHANGELOG="CHANGELOG.md"

# ── Read current version from CHANGELOG ──────────────────────────
CURRENT=$(grep -m1 '## \[v' "$CHANGELOG" | sed 's/.*\[v\([0-9.]*\)\].*/\1/')
if [ -z "$CURRENT" ]; then
  echo "❌ Could not read current version from $CHANGELOG"
  exit 1
fi

MAJOR=$(echo "$CURRENT" | cut -d. -f1)
MINOR=$(echo "$CURRENT" | cut -d. -f2)
PATCH=$(echo "$CURRENT" | cut -d. -f3)

# ── Determine bump type ───────────────────────────────────────────
BUMP_TYPE=${1:-""}
if [ -z "$BUMP_TYPE" ]; then
  echo "Current version: v$CURRENT"
  echo ""
  echo "What type of update?"
  echo "  1) patch  — bug fix / small improvement (v$MAJOR.$MINOR.$((PATCH+1)))"
  echo "  2) minor  — new feature                 (v$MAJOR.$((MINOR+1)).0)"
  echo "  3) major  — breaking change             (v$((MAJOR+1)).0.0)"
  read -rp "Choose [1/2/3]: " CHOICE
  case "$CHOICE" in
    1) BUMP_TYPE="patch" ;;
    2) BUMP_TYPE="minor" ;;
    3) BUMP_TYPE="major" ;;
    *) echo "❌ Invalid choice"; exit 1 ;;
  esac
fi

# ── Compute new version ───────────────────────────────────────────
case "$BUMP_TYPE" in
  patch) NEW="$MAJOR.$MINOR.$((PATCH+1))" ;;
  minor) NEW="$MAJOR.$((MINOR+1)).0" ;;
  major) NEW="$((MAJOR+1)).0.0" ;;
  *) echo "❌ Unknown bump type: $BUMP_TYPE  (use patch / minor / major)"; exit 1 ;;
esac

# ── Collect change description ────────────────────────────────────
DESCRIPTION=${2:-""}
if [ -z "$DESCRIPTION" ]; then
  echo ""
  echo "Describe what changed in v$NEW (one line or multi-line, empty line to finish):"
  DESCRIPTION=""
  while IFS= read -rp "> " LINE; do
    [ -z "$LINE" ] && break
    DESCRIPTION="${DESCRIPTION}- ${LINE}"$'\n'
  done
fi

TODAY=$(date +%Y-%m-%d)

# ── Write new entry to CHANGELOG ─────────────────────────────────
ENTRY="## [v${NEW}] — ${TODAY}\n\n### Changed\n${DESCRIPTION}\n---\n"

# Insert after the first "---" separator line (after the header)
# We replace the first occurrence of "---\n\n##" with the new entry + "---\n\n##"
perl -i -0pe "s/(---\n\n)(## \[v)/${1}${ENTRY}\n${2}/" "$CHANGELOG"

echo ""
echo "✅ CHANGELOG updated  →  v$CURRENT → v$NEW"
echo ""

# ── Git commit & push ─────────────────────────────────────────────
git add "$CHANGELOG"

# Also stage any other already-modified tracked files
git add -u

echo "Files staged for release commit:"
git diff --cached --name-only
echo ""

git commit -m "Release v${NEW}

$(echo -e "$DESCRIPTION")
Co-Authored-By: Claude Sonnet 4.6 <noreply@anthropic.com>"

git push origin main

echo ""
echo "🚀 v${NEW} pushed to GitHub"
