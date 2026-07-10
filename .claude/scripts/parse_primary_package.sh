#!/bin/bash
# parse_primary_package.sh
# Parses FIX_CONTEXT to extract primary package name and count for branch naming
# Usage: parse_primary_package.sh <FIX_CONTEXT_FILE>
# Output: Two lines: PRIMARY_PACKAGE, EXTRA_COUNT

FIX_CONTEXT_FILE="$1"

if [ -z "$FIX_CONTEXT_FILE" ] || [ ! -f "$FIX_CONTEXT_FILE" ]; then
  echo "ERROR: Usage: parse_primary_package.sh <FIX_CONTEXT_FILE>" >&2
  exit 1
fi

# Extract packages from fix plan section
# Look for lines like: "1. [CRITICAL] log4j-core: 2.14.1 → 2.17.2"
PACKAGES=$(grep -E '^\s*[0-9]+\.\s+\[' "$FIX_CONTEXT_FILE" | \
           sed -E 's/^\s*[0-9]+\.\s+\[[^]]+\]\s+([^:]+):.*/\1/' | \
           head -20)

if [ -z "$PACKAGES" ]; then
  # Fallback: try to find from alert table
  PACKAGES=$(grep -E 'Package.*:' "$FIX_CONTEXT_FILE" | \
             sed -E 's/.*Package[^:]*:\s*([^ ]+).*/\1/' | \
             head -20)
fi

PACKAGE_COUNT=$(echo "$PACKAGES" | wc -l | tr -d ' ')

if [ "$PACKAGE_COUNT" -eq 0 ]; then
  echo "unknown-package"
  echo "0"
  exit 0
fi

# Primary package = first CRITICAL, or first HIGH, or first in list
PRIMARY=$(echo "$PACKAGES" | head -1 | tr '[:upper:]' '[:lower:]' | sed 's/\./-/g')

# Extra count = total - 1
EXTRA=$((PACKAGE_COUNT - 1))

echo "$PRIMARY"
echo "$EXTRA"
