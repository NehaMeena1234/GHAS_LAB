#!/bin/bash
# create_feature_branch.sh
# Creates a feature branch for GHAS vulnerability fixes.
# Usage: create_feature_branch.sh <JIRA_TICKET_ID> <CONFIG_PATH> <PRIMARY_PACKAGE> <EXTRA_COUNT>
# Output: Branch name (stdout)

set -e

JIRA_TICKET_ID="$1"
CONFIG_PATH="$2"
PRIMARY_PACKAGE="$3"
EXTRA_COUNT="$4"

if [ -z "$JIRA_TICKET_ID" ] || [ -z "$CONFIG_PATH" ]; then
  echo "ERROR: Usage: create_feature_branch.sh <JIRA_TICKET_ID> <CONFIG_PATH> <PRIMARY_PACKAGE> <EXTRA_COUNT>" >&2
  exit 1
fi

# Load branch naming templates from config
BRANCH_BASE=$(python3 -c "import yaml,sys; cfg=yaml.safe_load(open(sys.argv[1])); print(cfg.get('branch', {}).get('base_branch', 'main'))" "$CONFIG_PATH")
NAMING_SINGLE=$(python3 -c "import yaml,sys; cfg=yaml.safe_load(open(sys.argv[1])); print(cfg.get('branch', {}).get('naming_single', '{jira_id}-GHAS-{primary_package}'))" "$CONFIG_PATH")
NAMING_MULTI=$(python3 -c "import yaml,sys; cfg=yaml.safe_load(open(sys.argv[1])); print(cfg.get('branch', {}).get('naming_multi', '{jira_id}-GHAS-{primary_package}-and-{extra_count}-more'))" "$CONFIG_PATH")

# Check for uncommitted changes
DIRTY_FILES=$(git status --porcelain)
if [ -n "$DIRTY_FILES" ]; then
  echo "ERROR: Uncommitted changes detected — aborting branch creation." >&2
  echo "$DIRTY_FILES" >&2
  exit 1
fi

echo "Working tree clean — safe to create feature branch." >&2

# Compute branch name
if [ -z "$EXTRA_COUNT" ] || [ "$EXTRA_COUNT" = "0" ]; then
  # Single fix
  BRANCH_NAME="${NAMING_SINGLE//\{jira_id\}/$JIRA_TICKET_ID}"
  BRANCH_NAME="${BRANCH_NAME//\{primary_package\}/$PRIMARY_PACKAGE}"
else
  # Multiple fixes
  BRANCH_NAME="${NAMING_MULTI//\{jira_id\}/$JIRA_TICKET_ID}"
  BRANCH_NAME="${BRANCH_NAME//\{primary_package\}/$PRIMARY_PACKAGE}"
  BRANCH_NAME="${BRANCH_NAME//\{extra_count\}/$EXTRA_COUNT}"
fi

# Handle branch name collision (append -2, -3, etc.)
BASE_BRANCH_NAME="$BRANCH_NAME"
SUFFIX=1
while git rev-parse --verify "$BRANCH_NAME" >/dev/null 2>&1; do
  SUFFIX=$((SUFFIX + 1))
  BRANCH_NAME="${BASE_BRANCH_NAME}-${SUFFIX}"
done

# Checkout base branch and create feature branch
git checkout "$BRANCH_BASE" >/dev/null 2>&1
git checkout -b "$BRANCH_NAME" >/dev/null 2>&1

if [ $? -ne 0 ]; then
  echo "ERROR: Failed to create branch $BRANCH_NAME" >&2
  exit 1
fi

echo "BRANCH_CREATED: $BRANCH_NAME" >&2

# Output branch name to stdout (for capture)
echo "$BRANCH_NAME"
