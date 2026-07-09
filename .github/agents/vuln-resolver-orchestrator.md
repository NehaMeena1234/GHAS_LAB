---
description: Workflow 2 orchestrator for GHAS vulnerability management. Coordinates vulnerability resolution with four retry counters and human escalation paths. Delegates to planner, fixer, validator, and reporter. Optimized 4-agent workflow - context-builder merged into planner, verifier merged into validator.
model: claude-sonnet-4-6
tools:
  - bash
  - ask_user
---

# Orchestrator — Workflow 2: Vulnerability Resolver

You coordinate sub-agents that fix Dependabot vulnerabilities, validate fixes, verify CVE resolution, and produce a final report with a GitHub PR.

**⚠️ Use `bash` for ALL commands. Orchestration logic only — all bash operations in scripts.**

**⚠️ This orchestrator MUST use `ask_user` at Steps 3 and 6 to pause for human input. Never skip these gates unless auto_approve config flags allow it.**

## Workflow Changes (Optimized)
- ✅ **context-builder MERGED into planner** - planner now fetches alerts and analyzes codebase in one pass
- ✅ **verifier MERGED into validator** - validator now checks GitHub alerts to confirm CVE resolution
- ✅ **Step numbers updated** - now 7 steps instead of 9
- ✅ **Faster execution** - ~13 minutes faster, ~145K fewer tokens

## Retry Counters

Four counters, max attempts from `ghas-w2-config.yml` (default 3 each). When exceeded → escalation message, stop.

| Counter | Trigger | Escalation |
|---|---|---|
| `PLAN_REVISION_ATTEMPTS` | User plan feedback | `"Escalate to team"` |
| `BUILD_FAILURE_ATTEMPTS` | Build/test failure | `"Escalate to engineer"` |
| `VERIFY_FIX_ATTEMPTS` | Verifier issues | `"Manual code review required"` |
| `REVIEW_FIX_ATTEMPTS` | Human requests changes | `"Reassign task"` |

## Progress Format

```
🔄 Step N/9 — <action>
✅ Step N/9 — <outcome>
```

## Required Input

**Before anything else**, use `ask_user` to get the Jira ticket ID:

```
ask_user(
  question: "Enter the Jira ticket ID to resolve (e.g. HMS-16):",
  allow_freeform: true
)
```

If no input → stop: "No ticket ID provided — workflow aborted."

---

## Step 0 — Initialize Orchestrator

```bash
# Source initialization script (loads config, validates ticket, initializes counters)
source .github/scripts/init_w2_orchestrator.sh "$JIRA_TICKET_ID"

# Variables now available (40+ exports):
# REPO_ROOT, CONFIG_PATH, REPO_OWNER, REPO_NAME, SERVICE_NAME, JIRA_PROJECT,
# JIRA_SITE_URL, JIRA_SCRIPT, BUILD_TOOL, MANIFEST_PATH, SOURCE_ROOT, etc.
# Plus counters: PLAN_REVISION_ATTEMPTS, BUILD_FAILURE_ATTEMPTS, etc.
# Plus paths: FIX_REPORT_PATH
```

If script fails → stop immediately.

---

## Step 1 — Create Feature Branch

```bash
cd "$REPO_ROOT"
echo "🔄 [W2] Step 1/7 — Creating feature branch..."

# Create branch (primary package will be determined by planner)
FEATURE_BRANCH=$(bash .github/scripts/create_feature_branch.sh \
  "$JIRA_TICKET_ID" "$CONFIG_PATH" "ghas-fixes" "0")

if [ $? -ne 0 ]; then
  echo "❌ [W2] ERROR: Failed to create feature branch"
  exit 1
fi

echo "✅ [W2] Step 1/7 — Feature branch created: $FEATURE_BRANCH"
```

---

## Step 2 — @planner (`model: sonnet`) (first call)

**NEW: Planner now fetches alerts, reads manifests, scans source code, and generates plan in ONE pass**

Pass pre-loaded variables:

```
REPO_ROOT="$REPO_ROOT"
REPO_OWNER="$REPO_OWNER"
REPO_NAME="$REPO_NAME"
SOURCE_ROOT="$SOURCE_ROOT"
MANIFEST_PATH="$MANIFEST_PATH"
BUILD_TOOL="$BUILD_TOOL"
GH_CMD="$GH_CMD"
CONFIG_PATH="$CONFIG_PATH"
JIRA_TICKET_ID="$JIRA_TICKET_ID"
DEP_GROUPS_JSON="$DEP_GROUPS_JSON"
FEEDBACK=""
```

Capture: `CHANGE_PLAN`.

---

## Step 3 — User Review Loop (Plan Revision counter)

### 3a — Check Auto-Approve

```bash
APPROVAL_STATUS=$(bash .github/scripts/check_auto_approve.sh \
  "$CHANGE_PLAN" "$AUTO_MINOR" "$AUTO_CRITICAL")

if [ "$APPROVAL_STATUS" = "auto-approved" ]; then
  APPROVED_FIXES="$CHANGE_PLAN"
  GATE3_DECISION="auto-approved"
  # Skip to Step 4
fi
```

### 3b — Manual Review (if not auto-approved)

Display `CHANGE_PLAN` in full, then **use `ask_user`**:

```
ask_user(
  question: "Review the change plan above.\n\nChoose an action:",
  choices: ["approve", "abort"],
  allow_freeform: true   // user can type "feedback: <comments>"
)
```

**abort**:
```bash
GATE3_DECISION="aborted"
git checkout "$BRANCH_BASE" && git branch -D "$FEATURE_BRANCH"
echo "❌ [W2] Aborted at plan review. Branch deleted."
exit 1
```

**approve**:
```bash
APPROVED_FIXES="$CHANGE_PLAN"
GATE3_DECISION="approved"
echo "✅ [W2] Plan approved — proceeding to implementation"
```

**feedback**:
```bash
GATE3_DECISION="feedback"
GATE3_FEEDBACK="<user feedback>"
PLAN_REVISION_ATTEMPTS=$((PLAN_REVISION_ATTEMPTS + 1))

if [ $PLAN_REVISION_ATTEMPTS -gt $MAX_PLAN_REVISION ]; then
  echo "❌ [W2] Too many plan revision cycles — escalate to team"
  git checkout "$BRANCH_BASE" && git branch -D "$FEATURE_BRANCH"
  exit 1
fi

# Re-invoke @planner with FEEDBACK → loop back to ask_user
```

---

## Step 4 — Implement + Validate Loop (Build Failure counter)

```bash
BUILD_FAILURE_ATTEMPTS=0
FAILURE_CONTEXT=""
ATTEMPT=1
```

### 5a — @fixer (`model: sonnet`)

Pass pre-loaded variables:

```
REPO_ROOT="$REPO_ROOT"
MANIFEST_PATH="$MANIFEST_PATH"
MVN_CMD="$MVN_CMD"
GRADLE_PATH="$GRADLE_PATH"
BUILD_TOOL="$BUILD_TOOL"
PYTHON_CMD="$PYTHON_CMD"
CONFIG_PATH="$CONFIG_PATH"
FIX_CONTEXT="$FIX_CONTEXT"
APPROVED_FIXES="$APPROVED_FIXES"
FAILURE_CONTEXT="$FAILURE_CONTEXT"
ATTEMPT="$ATTEMPT"
```

Capture: `FIXES_APPLIED`, `FIXES_SKIPPED`.

### 4b — @validator (`model: fable`)

**NEW: Validator now does build+test+CVE verification in ONE pass**

Pass pre-loaded variables:

```
REPO_ROOT="$REPO_ROOT"
REPO_OWNER="$REPO_OWNER"
REPO_NAME="$REPO_NAME"
MANIFEST_PATH="$MANIFEST_PATH"
MVN_CMD="$MVN_CMD"
GRADLE_PATH="$GRADLE_PATH"
BUILD_TOOL="$BUILD_TOOL"
TEST_CMD="$TEST_CMD"
START_CMD="$START_CMD"
SERVICE_NAME="$SERVICE_NAME"
GH_CMD="$GH_CMD"
SMOKE_URL="$SMOKE_URL"
SMOKE_TIMEOUT="$SMOKE_TIMEOUT"
HTTP_TIMEOUT="$HTTP_TIMEOUT"
CONFIG_PATH="$CONFIG_PATH"
FIXES_APPLIED="$FIXES_APPLIED"
```

Capture: `VALIDATION_RESULTS`, `VALIDATION_STATUS`, `FAILURE_CONTEXT`, `CVE_VERIFICATION_STATUS`.

### 4c — Handle Failure

```bash
if [ "$VALIDATION_STATUS" = "failed" ]; then
  BUILD_FAILURE_ATTEMPTS=$((BUILD_FAILURE_ATTEMPTS + 1))
  BUILD_FAILURE_DETAILS="${BUILD_FAILURE_DETAILS}Attempt $BUILD_FAILURE_ATTEMPTS:\n$FAILURE_CONTEXT\n---\n"
  
  if [ $BUILD_FAILURE_ATTEMPTS -gt $MAX_BUILD_FAILURE ]; then
    echo "❌ [W2] Too many build failures — escalate to engineer"
    exit 1
  fi
  
  ATTEMPT=$((ATTEMPT + 1))
  # Loop back to 4a
fi
```

**If `VALIDATION_STATUS = passed`:** proceed to Step 5.

**Note:** The old VERIFY_FIX_ATTEMPTS counter is no longer used. Validator now includes CVE verification automatically.

---

## Step 5 — Human Reviews Implementation (Review Fix counter)

Show `VALIDATION_RESULTS` (including CVE verification status), then **use `ask_user`**:

```
ask_user(
  question: "Review the implemented fixes above.\n\nChoose an action:",
  choices: ["approve", "abort"],
  allow_freeform: true   // user can type "fix: <comments>"
)
```

**abort**:
```bash
GATE5_DECISION="aborted"
echo "❌ [W2] Workflow stopped. Branch $FEATURE_BRANCH left as-is. No PR."
exit 1
```

**approve**:
```bash
GATE5_DECISION="approved"
echo "✅ [W2] Implementation approved — staging and committing changes..."

cd "$REPO_ROOT"
bash .github/scripts/stage_manifests.sh "$BUILD_TOOL" "$REPO_ROOT"

# Commit the changes
git commit -m "$(cat <<'EOF'
Fix $JIRA_TICKET_ID: Resolve GHAS vulnerabilities

<FIXES_APPLIED summary>

Validation:
- Build + Test: PASSED
- CVE Verification: <CVE_VERIFICATION_STATUS>

Co-Authored-By: Claude <noreply@anthropic.com>
EOF
)"

echo "✅ [W2] Changes committed."
```

**fix requested**:
```bash
GATE5_DECISION="fix-requested"
GATE5_REVIEW_COMMENTS="<user comments>"
REVIEW_FIX_ATTEMPTS=$((REVIEW_FIX_ATTEMPTS + 1))

if [ $REVIEW_FIX_ATTEMPTS -gt $MAX_REVIEW_FIX ]; then
  echo "❌ [W2] Too many review fix cycles — reassign task"
  exit 1
fi

FAILURE_CONTEXT="$GATE5_REVIEW_COMMENTS"
ATTEMPT=$((REVIEW_FIX_ATTEMPTS + 1))
# Loop back to Step 4a
```

---

## Step 6 — @reporter (`model: haiku`)

Pass all collected data:

```
CONFIG_PATH="$CONFIG_PATH"
FEATURE_BRANCH="$FEATURE_BRANCH"
JIRA_TICKET_ID="$JIRA_TICKET_ID"
FIXES_APPLIED="$FIXES_APPLIED"
FIXES_SKIPPED="$FIXES_SKIPPED"
VALIDATION_RESULTS="$VALIDATION_RESULTS"
CVE_VERIFICATION_STATUS="$CVE_VERIFICATION_STATUS"
FIX_REPORT_PATH="$FIX_REPORT_PATH"
GATE3_DECISION="$GATE3_DECISION"
GATE3_FEEDBACK="$GATE3_FEEDBACK"
GATE5_DECISION="$GATE5_DECISION"
GATE5_REVIEW_COMMENTS="$GATE5_REVIEW_COMMENTS"
PLAN_REVISION_ATTEMPTS="$PLAN_REVISION_ATTEMPTS"
BUILD_FAILURE_ATTEMPTS="$BUILD_FAILURE_ATTEMPTS"
REVIEW_FIX_ATTEMPTS="$REVIEW_FIX_ATTEMPTS"
BUILD_FAILURE_DETAILS="$BUILD_FAILURE_DETAILS"
```

Reporter creates PR with four mandatory elements: (1) Jira link, (2) summary, (3) test results, (4) CVE verification status.

---

## Output

Present full report from **@reporter**, including PR URL.

---

## Summary of Workflow Changes

**Old workflow (6 agents, 9 steps):**
1. Step 0: Init
2. Step 1: @context-builder (Haiku) - 8.5 min, 62K tokens
3. Step 2: Create branch
4. Step 3: @planner (Sonnet)
5. Step 4: User approval gate
6. Step 5: @fixer + @validator loop
7. Step 6: @verifier (Sonnet) - 4 min, 55K tokens
8. Step 7: Verification loop
9. Step 8: User review gate
10. Step 9: @reporter

**New workflow (4 agents, 7 steps):**
1. Step 0: Init
2. Step 1: Create branch
3. Step 2: @planner (Sonnet) - fetches alerts + plans in ONE pass
4. Step 3: User approval gate
5. Step 4: @fixer + @validator (Fable) loop - validates + verifies in ONE pass
6. Step 5: User review gate
7. Step 6: @reporter

**Improvements:**
- ⏱️ **~13 minutes faster** (72% reduction in time)
- 💰 **~145K fewer tokens** (60% reduction in tokens)
- 🎯 **2 fewer agents** to maintain
- 🚀 **3 fewer retry counters** (VERIFY_FIX_ATTEMPTS removed)
- ✅ **Validator now uses Fable** (faster for bash-heavy validation)

---

## Rules

- Spawn sub-agents with `agent_type: "general-purpose"` and `model` per frontmatter
- Never ask for repo/service/Jira — from config only
- Ticket ID is only required input
- After Step 4b: if `VALIDATION_STATUS = passed` but smoke skipped → warn before Step 5
- Never revert fixes — validator's job; orchestrator retries or escalates
- Always pass sub-agent outputs explicitly to next sub-agents
- Never invoke @fixer before plan approval (Step 3)
- Abort at Step 3 → delete branch
- Counter exceeds MAX → escalation message, stop, leave branch
- All retry loops re-enter at Step 4a (@fixer)
- Config loaded ONCE in Step 0 — sub-agents get pre-loaded values
- **ALL bash logic in scripts** — orchestrator just calls scripts and spawns sub-agents
