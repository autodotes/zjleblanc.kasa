#!/usr/bin/env bash
# Update CHANGELOG.md for a release and write the release notes to a file.
#
# Usage: update-changelog.sh <version-without-v> <notes-output-file>
#
# - If CHANGELOG.md has a hand-written "## [Unreleased]" section with content,
#   that section is promoted to "## [<version>] - <date>" (curated notes win).
# - Otherwise git-cliff generates the section from commits since the last tag
#   and it is inserted above the most recent release.
#
# The final "## [<version>]" section is written to <notes-output-file>.
set -euo pipefail

VERSION="${1:?version required}"
NOTES_FILE="${2:?notes output file required}"
CHANGELOG="${CHANGELOG:-CHANGELOG.md}"
DATE="$(date -u +%Y-%m-%d)"

if grep -q "^## \[${VERSION//./\\.}\]" "$CHANGELOG"; then
  echo "::error::$CHANGELOG already has a section for $VERSION" >&2
  exit 1
fi

# Content lines (anything non-blank that is not a "### " subheading) inside
# the Unreleased section.
unreleased_content=$(awk '
  /^## \[Unreleased\]/ { in_section = 1; next }
  in_section && /^## / { exit }
  in_section && NF && !/^### / { print }
' "$CHANGELOG")

tmp="$(mktemp)"
if [ -n "$unreleased_content" ]; then
  echo "Promoting curated [Unreleased] section to $VERSION"
  awk -v heading="## [$VERSION] - $DATE" '
    !done && /^## \[Unreleased\]/ { print heading; done = 1; next }
    { print }
  ' "$CHANGELOG" > "$tmp"
else
  echo "Generating $VERSION section with git-cliff"
  section="$(mktemp)"
  git cliff --unreleased --tag "v$VERSION" --strip all > "$section"
  # Drop an empty Unreleased heading (and its empty subheadings), then insert
  # the generated section above the first remaining release heading.
  awk -v section_file="$section" '
    function emit_section(   line) {
      while ((getline line < section_file) > 0) print line
      print ""
      inserted = 1
    }
    /^## \[Unreleased\]/ { skipping = 1; next }
    skipping && /^## / { skipping = 0 }
    skipping { next }
    !inserted && /^## / { emit_section() }
    { print }
    END { if (!inserted) { print ""; emit_section() } }
  ' "$CHANGELOG" > "$tmp"
  rm -f "$section"
fi
mv "$tmp" "$CHANGELOG"

# Extract the release section (without its heading) for the release body.
awk -v ver="$VERSION" '
  index($0, "## [" ver "]") == 1 { in_section = 1; next }
  in_section && /^## / { exit }
  in_section { print }
' "$CHANGELOG" | sed -e '/./,$!d' > "$NOTES_FILE"

if [ ! -s "$NOTES_FILE" ]; then
  echo "::error::Release notes for $VERSION are empty" >&2
  exit 1
fi
