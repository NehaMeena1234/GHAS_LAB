# Workflow 2 — Vulnerability Resolver: Scripts Reference

**Purpose:** Takes a Jira ticket ID → fixes vulnerabilities → validates → verifies → creates PR

**Runs:** Orchestrator + 6 sub-agents

**Total Scripts Used:** 13 (6 in orchestrator, 7 in sub-agents)

---

## 📋 Workflow 2 Overview

```
┌──────────────────────────────────────────────────────────────────┐
│              WORKFLOW 2 — VULNERABILITY RESOLVER                  │
├──────────────────────────────────────────────────────────────────┤
│  Input:  Jira ticket ID (e.g., HMS-16)                           │
│  Output: GitHub PR with fixes + Jira comment + ticket transition │
│  Mode:   Orchestrator + 6 sub-agents                             │
│  Gates:  2 human approval gates (Step 4, Step 8)                 │
└──────────────────────────────────────────────────────────────────┘
```

---

## 🎯 Orchestrator Script Usage (6 scripts)

### **Step 0 — Initialization**

**Script:** `init_w2_orchestrator.sh` (which calls 3 sub-scripts)

**Purpose:** Complete W2 startup — loads config, validates ticket, initializes counters

**Execution:**
```bash
source .github/scripts/init_w2_orchestrator.sh "$JIRA_TICKET_ID"
```

**What It Does (95 lines):**

**0a. Detect Repo Root:**
```bash
export REPO_ROOT=$(git rev-parse --show-toplevel 2>/dev/null || pwd)
export CONFIG_PATH="$REPO_ROOT/.github/config/ghas-w2-config.yml"
```

**0b. Validate Config** (calls `validate_config.py`):
```bash
python3 "$REPO_ROOT/.github/scripts/validate_config.py" "$CONFIG_PATH"
if [ $? -ne 0 ]; then
  echo "❌ [W2] Config validation failed — aborting."
  exit 1
fi
```

**0c. Load ALL Config Variables** (calls `load_w2_config.py`):
```bash
eval "$(python3 "$REPO_ROOT/.github/scripts/load_w2_config.py" "$CONFIG_PATH")"
```

**This single line exports 40+ variables:**
```bash
export REPO_OWNER="tanishq-sh17"
export REPO_NAME="HMS"
export SERVICE_NAME="HMS"
export JIRA_PROJECT="HMS"
export JIRA_SITE_URL="https://tanishqshrivas.atlassian.net"
export JIRA_SCRIPT="/full/path/to/jira_ticket_manager.py"
export BUILD_TOOL="maven"
export MVN_CMD="mvn"
export GRADLE_PATH="./gradlew"
export MANIFEST_PATH="/full/path/to/pom.xml"
export SOURCE_ROOT="/full/path/to/src/main/java"
export SMOKE_URL="http://localhost:8080/api/v1/swagger-ui/index.html"
export SMOKE_TIMEOUT="60"
export AUTO_MINOR="false"
export AUTO_CRITICAL="false"
export MAX_PLAN_REVISION="3"
export MAX_BUILD_FAILURE="3"
export MAX_VERIFY_FIX="3"
export MAX_REVIEW_FIX="3"
export BRANCH_BASE="main"
export BRANCH_NAMING_SINGLE="{jira_id}-GHAS-{primary_package}"
export BRANCH_NAMING_MULTI="{jira_id}-GHAS-{primary_package}-and-{extra_count}-more"
export DEP_GROUPS_JSON='[{"name":"jjwt","group_id":"io.jsonwebtoken","artifact_ids":["jjwt-api","jjwt-impl","jjwt-jackson"]}]'
# ... 20+ more variables
```

**0d. Validate Ticket ID Format:**
```bash
if [[ ! "$JIRA_TICKET_ID" =~ ^${JIRA_PROJECT}-[0-9]+$ ]]; then
  echo "❌ [W2] ERROR: Ticket '$JIRA_TICKET_ID' does not match project key '$JIRA_PROJECT' — aborting"
  exit 1
fi
```

**0e. Fetch Ticket from Jira** (calls `jira_ticket_manager.py`):
```bash
TICKET_JSON=$("$PYTHON_CMD" "$JIRA_SCRIPT" get --ticket "$JIRA_TICKET_ID" 2>&1)
if [ $? -ne 0 ]; then
  echo "❌ [W2] ERROR: Cannot fetch ticket $JIRA_TICKET_ID — check ticket ID and Jira auth (.env)"
  exit 1
fi

TICKET_LABELS=$(echo "$TICKET_JSON" | jq -r '.labels | join(", ")')
SERVICE_IN_LABELS=$(echo "$TICKET_JSON" | jq -r --arg svc "$SERVICE_NAME" '.labels[] | select(. == $svc)')

if [ -z "$SERVICE_IN_LABELS" ]; then
  echo "⚠️  [W2] WARNING: '$SERVICE_NAME' not found in ticket labels — continuing"
fi
```

**0f. Initialize Retry Counters:**
```bash
export PLAN_REVISION_ATTEMPTS=0
export BUILD_FAILURE_ATTEMPTS=0
export VERIFY_FIX_ATTEMPTS=0
export REVIEW_FIX_ATTEMPTS=0
```

**0g. Initialize Gate Decision Variables:**
```bash
export GATE4_DECISION=""
export GATE4_FEEDBACK=""
export GATE8_DECISION="N/A — not reached"
export GATE8_REVIEW_COMMENTS=""
```

**0h. Initialize Failure Tracking:**
```bash
export BUILD_FAILURE_DETAILS=""
export VERIFY_ISSUES_DETAIL=""
```

**0i. Create Fix Report Directory:**
```bash
RUN_TIMESTAMP=$(date -u +%Y%m%d_%H%M%S)
export FIX_REPORTS_DIR="$REPO_ROOT/fix-reports"
export FIX_REPORT_PATH="$FIX_REPORTS_DIR/SECURITY_FIX_${JIRA_TICKET_ID}_${RUN_TIMESTAMP}.md"
mkdir -p "$FIX_REPORTS_DIR"
```

**0j. Final Status:**
```bash
echo "✅ [W2] Fix report will be written to: $FIX_REPORT_PATH"
echo "✅ [W2] All sub-agent variables resolved — plan_max=$MAX_PLAN_REVISION  build_max=$MAX_BUILD_FAILURE  verify_max=$MAX_VERIFY_FIX  review_max=$MAX_REVIEW_FIX"
echo "✅ [W2] Step 0/9 — Initialization complete"
export JIRA_TICKET_ID
```

**Output:** 50+ exported variables available to orchestrator and all sub-agents

**Replaces:** 80+ lines of inline bash that were in the old orchestrator (your screenshot showed this!)

---

### **Step 1 — @context-builder Sub-Agent**

**Orchestrator calls sub-agent** — sub-agent uses **2 scripts**:

**Orchestrator passes pre-loaded variables:**
```
REPO_ROOT, REPO_OWNER, REPO_NAME, SERVICE_NAME, MANIFEST_PATH, 
SOURCE_ROOT, CSV_GLOB_PATH, BUILD_TOOL, GH_CMD, PYTHON_CMD, 
CONFIG_PATH, JIRA_TICKET_ID, PAGE_SIZE
```

**Sub-agent script usage:**

**1a. Script:** `enrich_csv.py`

**Purpose:** Enriches CSV with compliance metadata

**Execution (inside context-builder):**
```bash
python3 .claude/scripts/enrich_csv.py "$CSV_GLOB" "$SERVICE_NAME"
```

**What It Does:**
- Finds latest `github_alerts_*.csv` matching glob pattern
- Filters rows for `$SERVICE_NAME`
- Calculates `ageDays` (days since alert created)
- Calculates `nonCompliant` flag (1 if age > SLA, else 0)
- Returns enriched data

**Output:** JSON with enriched alert data

**1b. Sub-agent also reads all `pom.xml` files** (no script, direct `find` + `cat`)

**Context-builder output:**
- `FIX_CONTEXT` — comprehensive context including:
  - Section A: Paths (repo root, source root, manifest)
  - Section B: Build config (Maven/Gradle, test command)
  - Section C: Fix plan table (packages, CVEs, versions, upgrade types)
  - Section D: Dependency groups (for sibling consistency)
  - Section E: CSV enrichment data
- `REPORT_CONTEXT_FILE` — path to file containing above
- `CONTEXT_MAP_FILE` — debug info

---

### **Step 2 — Create Feature Branch**

**Scripts (2):** `parse_primary_package.sh` + `create_feature_branch.sh`

**Execution:**
```bash
cd "$REPO_ROOT"

# Parse fix context for branch naming
PARSED=$(bash .github/scripts/parse_primary_package.sh "$CONTEXT_MAP_FILE")
PRIMARY_PACKAGE=$(echo "$PARSED" | head -1)
EXTRA_COUNT=$(echo "$PARSED" | tail -1)

# Create branch
FEATURE_BRANCH=$(bash .github/scripts/create_feature_branch.sh \
  "$JIRA_TICKET_ID" "$CONFIG_PATH" "$PRIMARY_PACKAGE" "$EXTRA_COUNT")
```

**2a. Script:** `parse_primary_package.sh`

**Purpose:** Extracts primary package name and count from fix context

**What It Does:**
- Reads `CONTEXT_MAP_FILE` (from context-builder)
- Parses fix plan section for lines like:
  ```
  1. [CRITICAL] log4j-core: 2.14.1 → 2.17.2
  2. [HIGH] jackson-databind: 2.13.2 → 2.14.2
  3. [MEDIUM] commons-text: 1.9 → 1.10.0
  ```
- Extracts package names
- Selects primary package (first in list)
- Calculates extra count = total - 1
- Formats primary package (lowercase, `.` → `-`)

**Output (2 lines):**
```
log4j-core
2
```

**2b. Script:** `create_feature_branch.sh`

**Purpose:** Creates feature branch with smart naming

**What It Does:**
- Checks for uncommitted changes (abort if dirty)
- Loads branch naming templates from config:
  - Single: `{jira_id}-GHAS-{primary_package}`
  - Multi: `{jira_id}-GHAS-{primary_package}-and-{extra_count}-more`
- Substitutes placeholders:
  ```
  HMS-16-GHAS-log4j-core-and-2-more
  ```
- Handles collisions (appends `-2`, `-3` if branch exists)
- Switches to base branch, creates feature branch
- Returns branch name to stdout

**Output:**
```
HMS-16-GHAS-log4j-core-and-2-more
```

---

### **Step 3 — @planner Sub-Agent**

**Sub-agent uses 1 script:**

**Orchestrator passes:**
```
REPO_ROOT, SOURCE_ROOT, MANIFEST_PATH, CONFIG_PATH, FIX_CONTEXT, FEEDBACK=""
```

**Script:** `scan_source_imports.py`

**Purpose:** Scans Java source for import statements to determine package usage

**Execution (inside planner):**
```bash
python3 .claude/scripts/scan_source_imports.py "$SOURCE_ROOT"
```

**What It Does:**
- Recursively finds all `.java` files in `$SOURCE_ROOT`
- Extracts `import` statements using regex
- Groups by package
- Returns JSON mapping: `{package: [files...]}`

**Output:**
```json
{
  "org.apache.logging.log4j": [
    "src/main/java/com/hms/config/Logger.java",
    "src/main/java/com/hms/service/AppService.java"
  ],
  "com.fasterxml.jackson.databind": [
    "src/main/java/com/hms/controller/ApiClient.java"
  ],
  "org.apache.commons.text": []
}
```

**Planner output:**
- `CHANGE_PLAN` — detailed plan for each fix:
  ```
  ────────────────────────────────────────
  [CRITICAL / MINOR] log4j-core: 2.14.1 → 2.17.2
  CVE(s): CVE-2021-44228, CVE-2021-45046
  
  File to modify : pom.xml
  Change         : Update <log4j.version> property
  Why            : Log4Shell RCE via JNDI lookup
  Breakage risk  : LOW
  Direct usage   : YES (Logger.java, AppService.java)
  Proposed action: Strategy A (property-backed) — update <log4j.version>
  ────────────────────────────────────────
  
  Total fixes proposed : 3  (CRITICAL: 1 | HIGH: 1 | MEDIUM: 1)
  MAJOR upgrades       : 0
  MINOR upgrades       : 3
  
  Proposed manifest diff:
  --- pom.xml (current)
  +++ pom.xml (proposed)
  @@ -10,7 +10,7 @@
  -  <log4j.version>2.14.1</log4j.version>
  +  <log4j.version>2.17.2</log4j.version>
  ```

---

### **Step 4 — User Review (Auto-Approval Check)**

**Script:** `check_auto_approve.sh`

**Purpose:** Determines if plan should be auto-approved based on config flags

**Execution:**
```bash
APPROVAL_STATUS=$(bash .github/scripts/check_auto_approve.sh \
  "$CHANGE_PLAN" "$AUTO_MINOR" "$AUTO_CRITICAL")

if [ "$APPROVAL_STATUS" = "auto-approved" ]; then
  APPROVED_FIXES="$CHANGE_PLAN"
  GATE4_DECISION="auto-approved"
  # Skip to Step 5
fi
```

**What It Does:**
- Checks if `CHANGE_PLAN` contains `[MAJOR]` → sets `ALL_MINOR=false`
- Checks if `CHANGE_PLAN` contains `[CRITICAL]` → sets `HAS_CRITICAL=true`
- Evaluates config flags:
  - If `AUTO_MINOR=true` AND all fixes are MINOR → return `auto-approved`
  - If `AUTO_CRITICAL=true` AND any fix is CRITICAL → return `auto-approved`
  - Otherwise → return `manual-review`

**Output:**
```
auto-approved
```
or
```
manual-review
```

**If `manual-review`:** Orchestrator displays plan and uses `ask_user` for human approval

---

### **Step 5a — @fixer Sub-Agent**

**No scripts used** — fixer directly edits `pom.xml` using bash `sed` commands

**Orchestrator passes:**
```
REPO_ROOT, MANIFEST_PATH, MVN_CMD, GRADLE_PATH, BUILD_TOOL, 
PYTHON_CMD, CONFIG_PATH, FIX_CONTEXT, APPROVED_FIXES, 
FAILURE_CONTEXT, ATTEMPT
```

**Fixer output:**
- `FIXES_APPLIED` — list of packages fixed
- `FIXES_SKIPPED` — list of packages skipped (BOM-managed, etc.)

---

### **Step 5b — @validator Sub-Agent**

**Sub-agent uses 1 script:**

**Script:** `smoke_check.sh`

**Purpose:** Boots application and polls health endpoint

**Execution (inside validator):**
```bash
bash .claude/scripts/smoke_check.sh \
  "$START_CMD" "$SMOKE_URL" "$SMOKE_TIMEOUT" "$HTTP_TIMEOUT" "$SERVICE_NAME"
```

**What It Does:**
1. **Starts app in background:**
   - Maven: `mvn spring-boot:run &`
   - Gradle: `gradle bootRun &`
2. **Polls health endpoint every 5 seconds:**
   ```bash
   curl -s -o /dev/null -w "%{http_code}" "$SMOKE_URL" --max-time $HTTP_TIMEOUT
   ```
3. **Waits up to `$SMOKE_TIMEOUT` seconds** for HTTP 200
4. **Returns:**
   - Exit 0 (success) if HTTP 200 received
   - Exit 1 (failure) if timeout or error
5. **Kills app process on exit** (cleanup)

**Example:**
```bash
bash smoke_check.sh "spring-boot:run" "http://localhost:8080/health" 60 15 "HMS"
```

**Validator output:**
- `VALIDATION_RESULTS` — results of all checks:
  - Dependency tree check
  - Compile check
  - Unit test results
  - Smoke check status
- `VALIDATION_STATUS` — `passed` or `failed`
- `FAILURE_CONTEXT` — error details if failed

---

### **Step 6 — @verifier Sub-Agent**

**Sub-agent uses 2 scripts:**

**Orchestrator passes:**
```
REPO_ROOT, MANIFEST_PATH, SOURCE_ROOT, MVN_CMD, GRADLE_PATH, BUILD_TOOL,
PYTHON_CMD, JIRA_SITE_URL, JIRA_SCRIPT, CONFIG_PATH, DEP_GROUPS_JSON,
FIX_CONTEXT, JIRA_TICKET_ID, FEATURE_BRANCH, VALIDATION_RESULTS
```

**6a. Script:** `extract_jira_cves.py`

**Purpose:** Extracts CVE list from Jira ticket description

**Execution (inside verifier):**
```bash
python3 .claude/scripts/extract_jira_cves.py "$JIRA_TICKET_ID" "$JIRA_SCRIPT" > /tmp/ticket_cves.txt
```

**What It Does:**
- Calls `jira_ticket_manager.py get --ticket $JIRA_TICKET_ID`
- Parses ticket description for CVE patterns (`CVE-YYYY-NNNNN`)
- Returns unique CVE list (one per line)

**Output:**
```
CVE-2021-44228
CVE-2015-7501
CVE-2020-36518
```

**6b. Script:** `parse_jacoco_coverage.py`

**Purpose:** Parses JaCoCo XML report for test coverage metrics

**Execution (inside verifier):**
```bash
python3 .claude/scripts/parse_jacoco_coverage.py "$JACOCO_XML"
```

**What It Does:**
- Reads JaCoCo `jacoco.xml` report (auto-detected path based on build tool)
- Extracts coverage percentages:
  - Line coverage
  - Branch coverage
  - Instruction coverage
- Returns JSON summary

**Output:**
```json
{
  "line_coverage": 78.5,
  "branch_coverage": 65.2,
  "instruction_coverage": 82.1
}
```

**Verifier output:**
- `VERIFICATION_RESULT` — `passed` or `issues_found`
- `ISSUES` — list of verification issues (if any)
- `COVERAGE_SUMMARY` — test coverage metrics

---

### **Step 7 — Verification Loop**

**No script** — orchestrator logic only

If `VERIFICATION_RESULT = issues_found`:
- Increment `VERIFY_FIX_ATTEMPTS`
- If exceeds `MAX_VERIFY_FIX` → escalate
- Otherwise, loop back to Step 5a (@fixer) with `FAILURE_CONTEXT = $ISSUES`

---

### **Step 8 — Human Review (Manifest Staging)**

**Script:** `stage_manifests.sh`

**Purpose:** Stages only manifest files for commit (Maven/Gradle aware)

**Execution:**
```bash
cd "$REPO_ROOT"
bash .github/scripts/stage_manifests.sh "$BUILD_TOOL" "$REPO_ROOT"
```

**What It Does:**
1. **Gets list of modified files:**
   ```bash
   git diff --name-only
   ```

2. **Filters by build tool:**
   - **Maven:** Only `pom.xml` files
   - **Gradle:** `*.gradle`, `*.gradle.kts`, `gradle.properties`, `libs.versions.toml`

3. **Stages filtered files:**
   ```bash
   git add pom.xml
   git add module1/pom.xml
   git add module2/pom.xml
   ```

4. **Reports staged files to stderr:**
   ```
   Staging modified manifest files (maven):
     pom.xml
     billing-module/pom.xml
     auth-module/pom.xml
   Files staged. Skipping git commit — user handles committing.
   ```

**Output:** Staged files (user commits manually later)

---

### **Step 9 — @reporter Sub-Agent**

**Sub-agent uses 2 scripts:**

**Orchestrator passes:**
```
CONFIG_PATH, REPORT_CONTEXT_FILE, FEATURE_BRANCH, JIRA_TICKET_ID,
FIXES_APPLIED, FIXES_SKIPPED, VALIDATION_RESULTS, VERIFICATION_RESULT,
ISSUES, COVERAGE_SUMMARY, FIX_REPORT_PATH, GATE4_DECISION, GATE4_FEEDBACK,
GATE8_DECISION, GATE8_REVIEW_COMMENTS, PLAN_REVISION_ATTEMPTS,
BUILD_FAILURE_ATTEMPTS, VERIFY_FIX_ATTEMPTS, REVIEW_FIX_ATTEMPTS,
BUILD_FAILURE_DETAILS, VERIFY_ISSUES_DETAIL
```

**9a. Script:** `generate_workflow_report.py`

**Purpose:** Generates final markdown report

**Execution (inside reporter):**
```bash
python3 .claude/scripts/generate_workflow_report.py \
  --context "$REPORT_CONTEXT_FILE" \
  --output "$FIX_REPORT_PATH" \
  --fixes "$FIXES_APPLIED" \
  --validation "$VALIDATION_RESULTS" \
  --verification "$VERIFICATION_RESULT" \
  --coverage "$COVERAGE_SUMMARY" \
  --gate4 "$GATE4_DECISION" \
  --gate8 "$GATE8_DECISION" \
  --retries "$PLAN_REVISION_ATTEMPTS,$BUILD_FAILURE_ATTEMPTS,$VERIFY_FIX_ATTEMPTS,$REVIEW_FIX_ATTEMPTS"
```

**What It Does:**
- Compiles end-to-end report from all sub-agent outputs
- Formats as markdown with tables
- Sections:
  - Summary (Jira ticket, branch, PR link)
  - Fixes Applied (table)
  - Validation Results (test output)
  - Verification Status (CVE cross-check, coverage)
  - Timeline (start → end, duration)
  - Retry Counters (how many attempts per gate)
  - Gate Decisions (Step 4 approval, Step 8 approval)

**Output:** Markdown file written to `$FIX_REPORT_PATH`

**9b. Script:** `jira_ticket_manager.py`

**Purpose:** Posts report as Jira comment + transitions ticket

**Execution (inside reporter):**

**Post comment:**
```bash
python3 "$JIRA_SCRIPT" comment \
  --ticket "$JIRA_TICKET_ID" \
  --body-file "$FIX_REPORT_PATH"
```

**Transition ticket:**
```bash
python3 "$JIRA_SCRIPT" transition \
  --ticket "$JIRA_TICKET_ID" \
  --name "$TRANSITION_DONE"
```

**What It Does:**
- Uploads report markdown as Jira comment
- Transitions ticket to `Done` or `In Review` (based on config)

**Reporter output:**
- GitHub PR URL
- Jira comment URL
- Ticket transition status

---

## 📊 Script Usage Matrix

| Step | Component | Scripts Used | Purpose |
|---|---|---|---|
| **0** | Orchestrator | `init_w2_orchestrator.sh`<br>`load_w2_config.py`<br>`validate_config.py`<br>`jira_ticket_manager.py` | Complete initialization |
| **1** | `@context-builder` | `enrich_csv.py` | CSV enrichment |
| **2** | Orchestrator | `parse_primary_package.sh`<br>`create_feature_branch.sh` | Branch creation |
| **3** | `@planner` | `scan_source_imports.py` | Import scanning |
| **4** | Orchestrator | `check_auto_approve.sh` | Auto-approval check |
| **5a** | `@fixer` | *(none)* | Direct `sed` edits |
| **5b** | `@validator` | `smoke_check.sh` | Health check |
| **6** | `@verifier` | `extract_jira_cves.py`<br>`parse_jacoco_coverage.py` | Verification |
| **7** | Orchestrator | *(none)* | Loop logic only |
| **8** | Orchestrator | `stage_manifests.sh` | Git staging |
| **9** | `@reporter` | `generate_workflow_report.py`<br>`jira_ticket_manager.py` | Report + Jira ops |

**Total:** 13 scripts used across workflow

---

## 🎯 Script Summary Table

| Script | Used By | Input | Output | Lines | Critical? |
|---|---|---|---|---|---|
| `init_w2_orchestrator.sh` | Orchestrator Step 0 | Ticket ID | 50+ exports | 95 | ✅✅✅ |
| `load_w2_config.py` | ↑ (called by init) | Config YAML | Bash exports | 105 | ✅✅ |
| `validate_config.py` | ↑ (called by init) | Config YAML | Validation | 180 | ✅✅ |
| `jira_ticket_manager.py` | Step 0, verifier, reporter | Ticket ops | JSON | 319 | ✅✅✅ |
| `enrich_csv.py` | context-builder | CSV path | Enriched data | 85 | ✅ |
| `parse_primary_package.sh` | Orchestrator Step 2 | Fix context | Package name | 35 | ✅ |
| `create_feature_branch.sh` | Orchestrator Step 2 | Ticket + pkg | Branch name | 65 | ✅ |
| `scan_source_imports.py` | planner | Source root | Import map | 92 | ✅ |
| `check_auto_approve.sh` | Orchestrator Step 4 | Plan + flags | Approval status | 28 | ✅ |
| `smoke_check.sh` | validator | App start cmd | Pass/fail | 78 | ✅ |
| `extract_jira_cves.py` | verifier | Ticket ID | CVE list | 45 | ✅ |
| `parse_jacoco_coverage.py` | verifier | XML path | Coverage % | 68 | ✅ |
| `stage_manifests.sh` | Orchestrator Step 8 | Build tool | Staged files | 43 | ✅ |
| `generate_workflow_report.py` | reporter | All outputs | Markdown | 156 | ✅ |

**Total:** 13 scripts, ~1,394 lines of code

---

## 🔑 Key Design Decisions

### **1. Single Config Load (Performance)**
`load_w2_config.py` loads ALL 40+ variables in one call, then passes to 6 sub-agents.

**Why?**
- **1 config load** (not 7: orchestrator + 6 sub-agents)
- Saves ~600-800 tokens per run
- Faster (no repeated YAML parsing)

**Trade-off:** Orchestrator must know all sub-agent needs upfront.

---

### **2. Initialization in One Script**
`init_w2_orchestrator.sh` handles all Step 0 logic in 95 lines.

**Why?**
- **Cleaner orchestrator** (was 80+ inline bash lines → now 1 line)
- Reusable (can test in isolation)
- Single responsibility

**Before (your screenshot):**
```bash
export REPO_ROOT=$(...)
export CONFIG_PATH="..."
python3 validate_config.py ...
eval "$(python3 load_w2_config.py ...)"
TICKET_JSON=$(...)
# ... 75 more lines
```

**After:**
```bash
source .github/scripts/init_w2_orchestrator.sh "$JIRA_TICKET_ID"
```

---

### **3. Script-Based Auto-Approval**
`check_auto_approve.sh` extracts Step 4 logic into 28-line script.

**Why?**
- Testable independently
- Clear inputs/outputs
- Reusable (could be used for other approval gates)

---

### **4. Manifest Staging by Build Tool**
`stage_manifests.sh` knows Maven vs Gradle file patterns.

**Why?**
- Stages **only manifest files** (not source code, tests, etc.)
- Prevents accidentally committing unrelated changes
- Build tool awareness (different file patterns)

---

### **5. Sub-Agents Load Scripts On-Demand**
Sub-agents call scripts as needed (not all at once).

**Why?**
- Lazy loading (only import scanner runs if planner called)
- Modular (each sub-agent independent)
- Easier to test (mock individual script outputs)

---

## 🛠️ Maintenance Notes

### **Common Tasks:**

**Add a new config value:**
1. Edit `.github/config/ghas-w2-config.yml`
2. Edit `.github/scripts/load_w2_config.py` — add export line
3. No orchestrator change needed (auto-loaded)

**Change retry limits:**
1. Edit `.github/config/ghas-w2-config.yml`
2. Update `retry_limits.plan_revision_max` (or other counters)
3. No script change needed (auto-loaded)

**Test individual scripts:**
```bash
# Test config loading
python3 .github/scripts/load_w2_config.py .github/config/ghas-w2-config.yml

# Test initialization (requires valid ticket ID and .env)
source .github/scripts/init_w2_orchestrator.sh HMS-16

# Test package parsing (requires fix context file)
bash .github/scripts/parse_primary_package.sh /tmp/context_map.txt

# Test auto-approval
bash .github/scripts/check_auto_approve.sh "$PLAN_TEXT" "true" "false"

# Test smoke check (starts app!)
bash .github/scripts/smoke_check.sh "spring-boot:run" "http://localhost:8080/health" 60 15 "HMS"
```

---

## ✅ Success Criteria

Workflow 2 succeeds when:
- ✅ Step 0 initialization completes (config loaded, ticket validated)
- ✅ Step 1 context built (alerts fetched, pom.xml read)
- ✅ Step 2 feature branch created
- ✅ Step 3 change plan generated
- ✅ Step 4 plan approved (manual or auto)
- ✅ Step 5 fixes applied + validated (compile + tests pass)
- ✅ Step 6 verification passed (CVE cross-check, coverage OK)
- ✅ Step 7 no verification issues (or resolved after retries)
- ✅ Step 8 implementation approved (manual)
- ✅ Step 9 PR created + Jira updated

---

## 🔄 Retry Loop Handling

**4 retry counters, each with max attempts:**

| Counter | Trigger | Reset Point | Script Involved |
|---|---|---|---|
| `PLAN_REVISION_ATTEMPTS` | User gives feedback | — | `check_auto_approve.sh` bypasses if auto-approved |
| `BUILD_FAILURE_ATTEMPTS` | Tests/compile fail | Reset when verifier loops | `smoke_check.sh` runs in validator |
| `VERIFY_FIX_ATTEMPTS` | Verifier finds issues | — | `extract_jira_cves.py`, `parse_jacoco_coverage.py` |
| `REVIEW_FIX_ATTEMPTS` | Human requests changes | — | `stage_manifests.sh` runs before approval |

**All retry loops re-enter at Step 5a (@fixer)** — never go backwards past that point.

---

**Workflow 2 orchestrates 6 sub-agents + 13 scripts to automate the entire fix → validate → verify → PR cycle!** 🚀
