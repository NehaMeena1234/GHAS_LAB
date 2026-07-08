#!/bin/bash
# init_w2_orchestrator.sh
# Initializes Workflow 2 orchestrator: loads config, validates ticket, initializes counters
# Usage: source init_w2_orchestrator.sh <JIRA_TICKET_ID>
# Exports: All config variables + counters + report paths

set -e

JIRA_TICKET_ID="$1"

if [ -z "$JIRA_TICKET_ID" ]; then
  echo "ERROR: Usage: source init_w2_orchestrator.sh <JIRA_TICKET_ID>" >&2
  exit 1
fi

# Detect repo root
export REPO_ROOT=$(git rev-parse --show-toplevel 2>/dev/null || pwd)
export CONFIG_PATH="$REPO_ROOT/.github/config/ghas-w2-config.yml"

echo "🔄 [W2] Step 0/9 — Loading config: $CONFIG_PATH"

# Validate config
python3 "$REPO_ROOT/.github/scripts/validate_config.py" "$CONFIG_PATH"
if [ $? -ne 0 ]; then
  echo "❌ [W2] Config validation failed — aborting."
  exit 1
fi

# Load all config variables
eval "$(python3 "$REPO_ROOT/.github/scripts/load_w2_config.py" "$CONFIG_PATH")"

echo "✅ [W2] Config OK: repo=$REPO_OWNER/$REPO_NAME  service=$SERVICE_NAME  jira=$JIRA_PROJECT"

# Validate ticket ID matches project
if [[ ! "$JIRA_TICKET_ID" =~ ^${JIRA_PROJECT}-[0-9]+$ ]]; then
  echo "❌ [W2] ERROR: Ticket '$JIRA_TICKET_ID' does not match project key '$JIRA_PROJECT' — aborting"
  exit 1
fi

# Fetch and validate ticket
echo "🔄 [W2] Fetching ticket details: $JIRA_TICKET_ID"

TICKET_JSON=$("$PYTHON_CMD" "$JIRA_SCRIPT" get --ticket "$JIRA_TICKET_ID" 2>&1)
if [ $? -ne 0 ]; then
  echo "❌ [W2] ERROR: Cannot fetch ticket $JIRA_TICKET_ID — check ticket ID and Jira auth (.env)"
  echo "$TICKET_JSON"
  exit 1
fi

TICKET_LABELS=$(echo "$TICKET_JSON" | jq -r '.labels | join(", ")')
SERVICE_IN_LABELS=$(echo "$TICKET_JSON" | jq -r --arg svc "$SERVICE_NAME" '.labels[] | select(. == $svc)')

if [ -z "$SERVICE_IN_LABELS" ]; then
  echo "⚠️  [W2] WARNING: '$SERVICE_NAME' not found in ticket labels ($TICKET_LABELS) — continuing"
fi

echo "✅ [W2] Ticket validation passed: $JIRA_TICKET_ID belongs to $JIRA_PROJECT (labels: $TICKET_LABELS)"

# Initialize retry counters
export PLAN_REVISION_ATTEMPTS=0
export BUILD_FAILURE_ATTEMPTS=0
export VERIFY_FIX_ATTEMPTS=0
export REVIEW_FIX_ATTEMPTS=0

# Initialize gate decisions
export GATE4_DECISION=""
export GATE4_FEEDBACK=""
export GATE8_DECISION="N/A — not reached"
export GATE8_REVIEW_COMMENTS=""

# Initialize failure tracking
export BUILD_FAILURE_DETAILS=""
export VERIFY_ISSUES_DETAIL=""

# Initialize report path
RUN_TIMESTAMP=$(date -u +%Y%m%d_%H%M%S)
export FIX_REPORTS_DIR="$REPO_ROOT/fix-reports"
export FIX_REPORT_PATH="$FIX_REPORTS_DIR/SECURITY_FIX_${JIRA_TICKET_ID}_${RUN_TIMESTAMP}.md"

mkdir -p "$FIX_REPORTS_DIR"

echo "✅ [W2] Fix report will be written to: $FIX_REPORT_PATH"
echo "✅ [W2] All sub-agent variables resolved — plan_max=$MAX_PLAN_REVISION  build_max=$MAX_BUILD_FAILURE  verify_max=$MAX_VERIFY_FIX  review_max=$MAX_REVIEW_FIX"
echo "✅ [W2] Step 0/9 — Initialization complete"

# Export JIRA_TICKET_ID for later steps
export JIRA_TICKET_ID
