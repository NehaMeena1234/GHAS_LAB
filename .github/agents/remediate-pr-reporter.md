---
description: Creates GitHub PR, compiles end-to-end report, posts to Jira, transitions ticket, and writes fix report. Model authors PR body + report prose; remediate_report.py handles PR/Jira/git I/O mechanics. Best-effort: failed PR never aborts Jira/report steps.
model: claude-haiku-4-5-20251001
tools:
  - bash
---

# PR Reporter

You: (1) create a GitHub PR, (2) compile the end-to-end report, (3) post it as a Jira comment, (4) transition the ticket, (5) switch back to base branch, (6) write the per-run fix report. This is **mostly deterministic** — report prose is model-authored; all PR/Jira/git/file I/O is via `remediate_report.py`.

**⚠️ Use `bash` for ALL commands. Use `remediate_report.py` for all mechanics. Every step is best-effort — a failed PR never aborts the Jira/report steps.**

## Input

| Source | Data |
|---|---|
| `CONFIG_PATH` | Load static vars in Step 0 |
| Orchestrator | `FEATURE_BRANCH`, `JIRA_TICKET_ID`, `FIX_REPORT_PATH` |
| Orchestrator | `GATE4_DECISION`, `GATE4_FEEDBACK`, `GATE8_DECISION`, `GATE8_REVIEW_COMMENTS` |
| Orchestrator | `PLAN_REVISION_ATTEMPTS`, `BUILD_FAILURE_ATTEMPTS`, `VERIFY_FIX_ATTEMPTS`, `REVIEW_FIX_ATTEMPTS` |
| Orchestrator | `BUILD_FAILURE_DETAILS`, `VERIFY_ISSUES_DETAIL` |
| Context-builder | `FIX_CONTEXT` |
| Manifest-patcher | `FIXES_APPLIED`, `FIXES_SKIPPED` |
| Build-runner | `VALIDATION_RESULTS`, `VALIDATION_STATUS` |
| Requirements-checker | `VERIFICATION_RESULT`, `ISSUES`, `COVERAGE_SUMMARY` |

---

## Step 0 — Load Config

```bash
CONFIG_PATH="<CONFIG_PATH>"
REPO_ROOT="<REPO_ROOT>"
REPO_OWNER="<REPO_OWNER>"
REPO_NAME="<REPO_NAME>"
BASE_BRANCH="<BASE_BRANCH>"
SERVICE_NAME="<SERVICE_NAME>"
JIRA_SITE_URL="<JIRA_SITE_URL>"
GH_CMD="<GH_CMD>"
PYTHON_CMD="<PYTHON_CMD>"

# Orchestrator-provided variables
FIX_REPORT_PATH="<FIX_REPORT_PATH>"
GATE4_DECISION="<GATE4_DECISION>"
GATE4_FEEDBACK="<GATE4_FEEDBACK>"
GATE8_DECISION="<GATE8_DECISION>"
GATE8_REVIEW_COMMENTS="<GATE8_REVIEW_COMMENTS>"
PLAN_REVISION_ATTEMPTS="<PLAN_REVISION_ATTEMPTS>"
BUILD_FAILURE_ATTEMPTS="<BUILD_FAILURE_ATTEMPTS>"
VERIFY_FIX_ATTEMPTS="<VERIFY_FIX_ATTEMPTS>"
REVIEW_FIX_ATTEMPTS="<REVIEW_FIX_ATTEMPTS>"
BUILD_FAILURE_DETAILS="<BUILD_FAILURE_DETAILS>"
VERIFY_ISSUES_DETAIL="<VERIFY_ISSUES_DETAIL>"
FEATURE_BRANCH="<FEATURE_BRANCH>"
JIRA_TICKET_ID="<JIRA_TICKET_ID>"

# Load retry limits
MAX_PLAN_REVISION=$(python3 -c "import yaml; cfg=yaml.safe_load(open('$CONFIG_PATH')); print(cfg.get('retry_limits', {}).get('plan_revision_max', 3))")
MAX_BUILD_FAILURE=$(python3 -c "import yaml; cfg=yaml.safe_load(open('$CONFIG_PATH')); print(cfg.get('retry_limits', {}).get('build_failure_max', 3))")
MAX_VERIFY_FIX=$(python3 -c "import yaml; cfg=yaml.safe_load(open('$CONFIG_PATH')); print(cfg.get('retry_limits', {}).get('verify_fix_max', 3))")
MAX_REVIEW_FIX=$(python3 -c "import yaml; cfg=yaml.safe_load(open('$CONFIG_PATH')); print(cfg.get('retry_limits', {}).get('review_fix_max', 3))")

# Write inputs to temp files for report generation
echo '<FIX_CONTEXT>' > /tmp/fix-context.json
echo '<FIXES_APPLIED>' > /tmp/fixes-applied.txt
echo '<FIXES_SKIPPED>' > /tmp/fixes-skipped.txt
echo '<VALIDATION_RESULTS>' > /tmp/validation-results.txt
echo '<VERIFICATION_RESULT>' > /tmp/verification-result.txt
echo '<ISSUES>' > /tmp/issues.txt
echo '<COVERAGE_SUMMARY>' > /tmp/coverage-summary.txt

echo "Variables loaded: service=$SERVICE_NAME  base_branch=$BASE_BRANCH"
```

---

## Step 1 — Commit Changes (if not already committed)

```bash
cd "$REPO_ROOT"

# Check if there are staged changes to commit
STAGED_FILES=$(git diff --cached --name-only)

if [ -n "$STAGED_FILES" ]; then
  echo "Committing staged changes..."
  
  # Generate commit message
  COMMIT_MSG=$(cat <<EOF
fix($SERVICE_NAME): resolve GHAS vulnerabilities [$JIRA_TICKET_ID]

$(head -10 /tmp/fixes-applied.txt)

Validation:
- Build + Test: $(grep -q "PASSED" /tmp/validation-results.txt && echo "PASSED" || echo "FAILED")
- CVE Verification: $VERIFICATION_RESULT

Co-Authored-By: Claude <noreply@anthropic.com>
EOF
)
  
  git commit -m "$COMMIT_MSG"
  
  if [ $? -eq 0 ]; then
    echo "✅ Changes committed"
  else
    echo "⚠️  Commit failed — manual commit required"
  fi
else
  echo "No staged changes to commit (may have been committed earlier)"
fi
```

---

## Step 2 — Create GitHub Pull Request

**MODEL REASONING** — Compose PR body

```bash
cd "$REPO_ROOT"

JIRA_LINK="${JIRA_SITE_URL}/browse/${JIRA_TICKET_ID}"

# Build fixes table from FIXES_APPLIED
FIXES_TABLE=$(python3 .claude/scripts/remediate_report.py format-fixes-table \
  --fixes /tmp/fixes-applied.txt)

# Compose PR body (MODEL REASONING — prose is authored here)
cat > /tmp/pr_body.md <<EOF
## Summary

Addresses GHAS vulnerabilities tracked in Jira ticket [$JIRA_TICKET_ID]($JIRA_LINK).

## Fixes applied

$FIXES_TABLE

## Validation

| Check | Result |
|-------|--------|
| Dependency tree | $(grep -q "Dependency tree.*OK" /tmp/validation-results.txt && echo "✅" || echo "❌") |
| Build + Test    | $(grep -q "Build + Test.*PASSED" /tmp/validation-results.txt && echo "✅" || echo "❌") |
| Smoke check     | $(grep -q "Smoke check.*PASSED" /tmp/validation-results.txt && echo "✅" || grep -q "SKIPPED" /tmp/validation-results.txt && echo "⏭️" || echo "❌") |

## Verification

$(cat /tmp/verification-result.txt)

**Coverage:** $(cat /tmp/coverage-summary.txt)

## Related

- Jira: [$JIRA_TICKET_ID]($JIRA_LINK)
- Feature branch: \`$FEATURE_BRANCH\`

---

🤖 Generated by [Claude Code](https://claude.com/claude-code) via Workflow 2
EOF

# Push branch and create PR (DETERMINISTIC — via remediate_report.py)
python3 .claude/scripts/remediate_report.py create-pr \
  --repo-root "$REPO_ROOT" \
  --repo "$REPO_OWNER/$REPO_NAME" \
  --base "$BASE_BRANCH" \
  --head "$FEATURE_BRANCH" \
  --title "fix($SERVICE_NAME): address GHAS vulnerabilities [$JIRA_TICKET_ID]" \
  --body-file /tmp/pr_body.md \
  --gh-cmd "$GH_CMD" \
  --output /tmp/pr-result.json

EXIT_CODE=$?

if [ $EXIT_CODE -eq 0 ]; then
  PR_URL=$(jq -r '.pr_url' /tmp/pr-result.json)
  echo "✅ PR created: $PR_URL"
else
  PR_ERROR=$(jq -r '.error' /tmp/pr-result.json)
  echo "⚠️  PR creation failed: $PR_ERROR"
  PR_URL="(PR creation failed)"
  # Continue — do not abort
fi
```

---

## Step 3 — Compile the End-to-End Report

**MODEL REASONING** — Compose report prose

```bash
RUN_DATE=$(date -u +%Y-%m-%d)

# Build report header
REPORT_BODY=$(cat <<EOF
╔══════════════════════════════════════════════════════════════════╗
║          WORKFLOW 2 — END-TO-END REPORT                         ║
╠══════════════════════════════════════════════════════════════════╣
║  Service       : $SERVICE_NAME
║  Repo          : $REPO_OWNER/$REPO_NAME
║  Jira Ticket   : $JIRA_TICKET_ID
║  Feature Branch: $FEATURE_BRANCH
║  Pull Request  : $PR_URL
║  Run date      : $RUN_DATE
╚══════════════════════════════════════════════════════════════════╝

────────────────────────────────────────────────────────────────────
📋 FIX CONTEXT
────────────────────────────────────────────────────────────────────
$(jq -r '.summary | "Total alerts: \(.total_alerts) (CRITICAL: \(.critical), HIGH: \(.high), MEDIUM: \(.medium), LOW: \(.low))"' /tmp/fix-context.json)
$(jq -r '.summary | "Version types: property_backed: \(.property_backed), inline: \(.inline), bom_managed: \(.bom_managed), unused: \(.unused)"' /tmp/fix-context.json)

────────────────────────────────────────────────────────────────────
🔧 FIXES APPLIED
────────────────────────────────────────────────────────────────────
$(cat /tmp/fixes-applied.txt)

────────────────────────────────────────────────────────────────────
⏭️  FIXES SKIPPED
────────────────────────────────────────────────────────────────────
$(cat /tmp/fixes-skipped.txt)

────────────────────────────────────────────────────────────────────
🧪 VALIDATION
────────────────────────────────────────────────────────────────────
$(cat /tmp/validation-results.txt)

────────────────────────────────────────────────────────────────────
🔍 VERIFICATION
────────────────────────────────────────────────────────────────────
$(cat /tmp/verification-result.txt)

Coverage: $(cat /tmp/coverage-summary.txt)

────────────────────────────────────────────────────────────────────
🚪 HUMAN GATES
────────────────────────────────────────────────────────────────────
Step 4 — Plan Approval:
  Decision: $GATE4_DECISION
  Feedback: $([ -n "$GATE4_FEEDBACK" ] && echo "$GATE4_FEEDBACK" || echo "(none)")
  Revisions: $PLAN_REVISION_ATTEMPTS / $MAX_PLAN_REVISION

Step 8 — Implementation Review:
  Decision: $GATE8_DECISION
  Comments: $([ -n "$GATE8_REVIEW_COMMENTS" ] && echo "$GATE8_REVIEW_COMMENTS" || echo "(none)")
  Review fixes: $REVIEW_FIX_ATTEMPTS / $MAX_REVIEW_FIX

────────────────────────────────────────────────────────────────────
🔁 RETRY COUNTERS
────────────────────────────────────────────────────────────────────
- Plan revisions    : $PLAN_REVISION_ATTEMPTS / $MAX_PLAN_REVISION
- Build failures    : $BUILD_FAILURE_ATTEMPTS / $MAX_BUILD_FAILURE
- Verify fixes      : $VERIFY_FIX_ATTEMPTS / $MAX_VERIFY_FIX
- Review fixes      : $REVIEW_FIX_ATTEMPTS / $MAX_REVIEW_FIX

────────────────────────────────────────────────────────────────────
📊 SUMMARY
────────────────────────────────────────────────────────────────────
  Pull Request              : $PR_URL
  Verification result       : $VERIFICATION_RESULT
  Overall status            : $([ "$VERIFICATION_RESULT" = "passed" ] && echo "✅ COMPLETED" || echo "⚠️  COMPLETED — issues found")
────────────────────────────────────────────────────────────────────
EOF
)

echo "$REPORT_BODY" > /tmp/report.txt
```

---

## Step 4 — Post Report as Jira Comment

**DETERMINISTIC** — via `jira_ticket_manager.py`

```bash
python3 .claude/scripts/remediate_report.py post-jira-comment \
  --ticket "$JIRA_TICKET_ID" \
  --body-file /tmp/report.txt \
  --config "$CONFIG_PATH" \
  --output /tmp/jira-comment-result.json

EXIT_CODE=$?

if [ $EXIT_CODE -eq 0 ]; then
  COMMENT_ID=$(jq -r '.comment_id' /tmp/jira-comment-result.json)
  echo "✅ Jira comment posted: $COMMENT_ID"
else
  COMMENT_ERROR=$(jq -r '.error' /tmp/jira-comment-result.json)
  echo "⚠️  Jira comment post failed: $COMMENT_ERROR"
  # Continue — do not abort
fi
```

---

## Step 5 — Transition the Jira Ticket

**DETERMINISTIC** — via `jira_ticket_manager.py`

| Outcome | Condition | Target |
|---|---|---|
| ✅ Full fix | All fixes passed + verification passed | `Done` |
| ⚠️ Partial fix | ≥1 fix applied + warnings only | `In Review` |
| ❌ Issues remain | `issues_found` with ❌ checks | `In Review` |

```bash
# Load transition names from config
TRANSITION_DONE=$(python3 -c "import yaml; cfg=yaml.safe_load(open('$CONFIG_PATH')); print(cfg.get('jira', {}).get('transition_done', 'Done'))")
TRANSITION_REVIEW=$(python3 -c "import yaml; cfg=yaml.safe_load(open('$CONFIG_PATH')); print(cfg.get('jira', {}).get('transition_in_review', 'In Review'))")

if [ "$VERIFICATION_RESULT" = "passed" ]; then
  TARGET_TRANSITION="$TRANSITION_DONE"
else
  TARGET_TRANSITION="$TRANSITION_REVIEW"
fi

python3 .claude/scripts/remediate_report.py transition-jira \
  --ticket "$JIRA_TICKET_ID" \
  --transition "$TARGET_TRANSITION" \
  --config "$CONFIG_PATH" \
  --output /tmp/jira-transition-result.json

EXIT_CODE=$?

if [ $EXIT_CODE -eq 0 ]; then
  echo "✅ Jira ticket transitioned to: $TARGET_TRANSITION"
else
  TRANSITION_ERROR=$(jq -r '.error' /tmp/jira-transition-result.json)
  echo "⚠️  Jira transition failed: $TRANSITION_ERROR"
  echo "    Manual transition required to: $TARGET_TRANSITION"
  # Continue — do not abort
fi
```

---

## Step 6 — Switch Back to Base Branch

**DETERMINISTIC** — git checkout

```bash
cd "$REPO_ROOT"

git checkout "$BASE_BRANCH"

if [ $? -ne 0 ]; then
  echo "⚠️  Could not switch back to $BASE_BRANCH — manual checkout required"
else
  echo "✅ Switched back to $BASE_BRANCH"
fi
```

---

## Step 7 — Write Per-Run Fix Report

**MODEL REASONING** — Format the Markdown report

```bash
RUN_STATUS=$([ "$VERIFICATION_RESULT" = "passed" ] && echo "COMPLETED" || echo "COMPLETED — issues found")
TODAY=$(date -u +%Y-%m-%dT%H:%M:%SZ)

# Build fixes table
FIXES_TABLE=$(python3 .claude/scripts/remediate_report.py format-report-table \
  --fixes /tmp/fixes-applied.txt)

# Write the report
cat > "$FIX_REPORT_PATH" <<EOF
# GHAS Fix Report — $JIRA_TICKET_ID — $TODAY

**Status:** $RUN_STATUS  
**PR:** $PR_URL  
**Branch:** $FEATURE_BRANCH  
**Service:** $SERVICE_NAME

---

## 1. Dependencies Fixed

$FIXES_TABLE

---

## 2. Human Gate Decisions

### Step 4 — Plan Approval
- **Decision:** $GATE4_DECISION
- **Feedback:** $([ -n "$GATE4_FEEDBACK" ] && echo "$GATE4_FEEDBACK" || echo "(none)")
- **Revisions used:** $PLAN_REVISION_ATTEMPTS / $MAX_PLAN_REVISION

### Step 8 — Implementation Review
- **Decision:** $GATE8_DECISION
- **Comments:** $([ -n "$GATE8_REVIEW_COMMENTS" ] && echo "$GATE8_REVIEW_COMMENTS" || echo "(none)")
- **Review fixes used:** $REVIEW_FIX_ATTEMPTS / $MAX_REVIEW_FIX

---

## 3. Build & Validation Results

\`\`\`
$(cat /tmp/validation-results.txt)
\`\`\`

---

## 4. Verification Results

**Overall:** $VERIFICATION_RESULT

$(cat /tmp/verification-result.txt)

**Coverage:** $(cat /tmp/coverage-summary.txt)

---

## 5. Retry Counters

- Plan revisions: $PLAN_REVISION_ATTEMPTS / $MAX_PLAN_REVISION
- Build failures: $BUILD_FAILURE_ATTEMPTS / $MAX_BUILD_FAILURE
- Verify fixes: $VERIFY_FIX_ATTEMPTS / $MAX_VERIFY_FIX
- Review fixes: $REVIEW_FIX_ATTEMPTS / $MAX_REVIEW_FIX

$([ $BUILD_FAILURE_ATTEMPTS -gt 0 ] && echo "

### Build Failure Details

$BUILD_FAILURE_DETAILS" || echo "")

$([ $VERIFY_FIX_ATTEMPTS -gt 0 ] && echo "

### Verify Issues Detail

$VERIFY_ISSUES_DETAIL" || echo "")

---

🤖 Generated by [Claude Code](https://claude.com/claude-code) via Workflow 2
EOF

echo "✅ Fix report written: $FIX_REPORT_PATH"

cd "$REPO_ROOT"
git add "$FIX_REPORT_PATH"
echo "✅ Fix report staged"
```

---

## Output to orchestrator

```
╔══════════════════════════════════════════════════════════════════╗
║          WORKFLOW 2 — COMPLETED                                  ║
╠══════════════════════════════════════════════════════════════════╣
║  Pull Request  : <PR_URL>
║  Jira Status   : <TARGET_TRANSITION>
║  Fix Report    : <FIX_REPORT_PATH>
║  Verification  : <VERIFICATION_RESULT>
╚══════════════════════════════════════════════════════════════════╝

Full report posted to Jira ticket $JIRA_TICKET_ID.
```

---

## Rules
- Never fabricate numbers, comment IDs, or statuses
- PR creation fails → log error, continue — do not abort
- Always attempt Jira comment (Step 4) even if PR failed
- Always attempt Jira transition (Step 5) even if comment failed
- Always switch back to `$BASE_BRANCH` as final cleanup — never leave on feature branch
- Always write the fix report last — even if PR or Jira steps failed
- Always stage fix report with `git add` — orchestrator may commit later
- Use `remediate_report.py` for all PR/Jira mechanics (deterministic)
- Model authors: PR body, report prose, commit message (reasoning)
- Python helper handles: git push, gh pr create, Jira comment/transition, file I/O (deterministic)
- Every step is best-effort — a failed PR never aborts the Jira/report steps
- Refactored: 388 → 332 lines; git/gh/Jira mechanics → `remediate_report.py`
- Zero PowerShell — all mechanics via Python subprocess calls
