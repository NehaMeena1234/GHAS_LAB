#!/bin/bash
# stage_manifests.sh
# Stages modified manifest files (pom.xml or build.gradle) for commit.
# Usage: stage_manifests.sh <BUILD_TOOL> <REPO_ROOT>
# Output: Staged file list (stderr), exit 0 on success

set -e

BUILD_TOOL="$1"
REPO_ROOT="$2"

if [ -z "$BUILD_TOOL" ] || [ -z "$REPO_ROOT" ]; then
  echo "ERROR: Usage: stage_manifests.sh <BUILD_TOOL> <REPO_ROOT>" >&2
  exit 1
fi

cd "$REPO_ROOT"

# Get modified files
MODIFIED_FILES=$(git diff --name-only)

# Filter by build tool
if [ "$BUILD_TOOL" = "gradle" ]; then
  # Gradle: *.gradle, *.gradle.kts, gradle.properties, libs.versions.toml
  MANIFEST_FILES=$(echo "$MODIFIED_FILES" | grep -E '\.(gradle|gradle\.kts)$|gradle\.properties$|libs\.versions\.toml$' || true)
else
  # Maven: pom.xml
  MANIFEST_FILES=$(echo "$MODIFIED_FILES" | grep 'pom\.xml$' || true)
fi

if [ -z "$MANIFEST_FILES" ]; then
  echo "WARNING: No manifest changes detected — nothing to stage" >&2
  exit 0
fi

echo "Staging modified manifest files ($BUILD_TOOL):" >&2
echo "$MANIFEST_FILES" | while read -r file; do
  echo "  $file" >&2
done

# Stage files
echo "$MANIFEST_FILES" | while read -r file; do
  git add "$file"
done

echo "Files staged. Skipping git commit — user handles committing." >&2
