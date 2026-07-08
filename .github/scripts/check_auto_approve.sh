#!/bin/bash
# check_auto_approve.sh
# Checks if plan should be auto-approved based on config flags
# Usage: check_auto_approve.sh <CHANGE_PLAN> <AUTO_MINOR> <AUTO_CRITICAL>
# Output: "auto-approved" (exit 0) or "manual-review" (exit 1)

CHANGE_PLAN="$1"
AUTO_MINOR="$2"
AUTO_CRITICAL="$3"

ALL_MINOR=true
HAS_CRITICAL=false

if echo "$CHANGE_PLAN" | grep -q '\[MAJOR\]'; then
  ALL_MINOR=false
fi

if echo "$CHANGE_PLAN" | grep -q '\[CRITICAL\]'; then
  HAS_CRITICAL=true
fi

if [ "$AUTO_MINOR" = "true" ] && [ "$ALL_MINOR" = "true" ]; then
  echo "✅ [W2] AUTO-APPROVED: auto_approve_minor=true and all fixes are MINOR — skipping manual review."
  echo "auto-approved"
  exit 0
elif [ "$AUTO_CRITICAL" = "true" ] && [ "$HAS_CRITICAL" = "true" ]; then
  echo "✅ [W2] AUTO-APPROVED: auto_approve_critical=true and CRITICAL fixes present — skipping manual review."
  echo "auto-approved"
  exit 0
else
  echo "Manual plan review required..."
  echo "manual-review"
  exit 1
fi
