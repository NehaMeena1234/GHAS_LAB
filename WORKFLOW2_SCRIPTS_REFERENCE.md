# Workflow 2 Scripts Reference

This document lists all scripts used by Workflow 2 (Vulnerability Resolver) and how they are used.

---

## 📂 Script Locations

Scripts exist in **two locations** (mirrored):
- `.github/scripts/` - Primary location
- `.claude/scripts/` - Mirror (for Claude Code compatibility)

**Both directories should be kept in sync.**

---

## 🔧 Workflow 2 Scripts

### **Core Scripts (Used by Orchestrator)**

| Script | Used By | When | Purpose |
|--------|---------|------|---------|
| **init_w2_orchestrator.sh** | Orchestrator | Step 0 | Loads config, validates ticket, initializes counters, exports all variables |
| **validate_config.py** | init_w2_orchestrator.sh | Step 0 | Validates `ghas-w2-config.yml` structure and required fields |
| **load_w2_config.py** | init_w2_orchestrator.sh | Step 0 | Parses YAML config and exports as bash variables |
| **create_feature_branch.sh** | Orchestrator | Step 1 | Creates feature branch with naming pattern `{jira_id}-GHAS-{package}` |
| **stage_manifests.sh** | Orchestrator | Step 5 | Stages only manifest files (pom.xml/build.gradle) for commit |
| **jira_ticket_manager.py** | Orchestrator, Reporter | Multiple | **All Jira operations** - get, comment, transition, search |

---

### **Agent-Specific Scripts**

| Script | Used By | When | Purpose |
|--------|---------|------|---------|
| **scan_source_imports.py** | Planner | Step 2 | Scans Java source files to find which packages are actually imported/used |
| **smoke_check.sh** | Validator | Step 4 | Starts app, polls health endpoint, kills app on success/failure |

---

## 📋 Detailed Script Breakdown

### 1. **init_w2_orchestrator.sh** ⭐ CRITICAL
**Used by:** Orchestrator (Step 0)  
**Called as:** `source .github/scripts/init_w2_orchestrator.sh "$JIRA_TICKET_ID"`

**What it does:**
1. Loads `ghas-w2-config.yml` via `validate_config.py`
2. Exports 40+ variables via `load_w2_config.py`
3. Validates Jira ticket ID format
4. Fetches ticket from Jira via `jira_ticket_manager.py get`
5. Initializes retry counters (PLAN_REVISION_ATTEMPTS, etc.)
6. Sets up report paths

**Exports:**
- `REPO_ROOT`, `REPO_OWNER`, `REPO_NAME`, `SERVICE_NAME`
- `BUILD_TOOL`, `MANIFEST_PATH`, `SOURCE_ROOT`
- `MVN_CMD`, `GRADLE_PATH`, `GH_CMD`, `PYTHON_CMD`
- `JIRA_PROJECT`, `JIRA_SITE_URL`, `JIRA_SCRIPT`
- `SMOKE_URL`, `SMOKE_TIMEOUT`, `HTTP_TIMEOUT`
- `MAX_PLAN_REVISION`, `MAX_BUILD_FAILURE`, `MAX_VERIFY_FIX`, `MAX_REVIEW_FIX`
- `FIX_REPORT_PATH`, and 30+ more...

**Dependencies:**
- `validate_config.py`
- `load_w2_config.py`
- `jira_ticket_manager.py`

---

### 2. **validate_config.py**
**Used by:** init_w2_orchestrator.sh  
**Called as:** `python3 validate_config.py "$CONFIG_PATH"`

**What it does:**
- Validates YAML syntax
- Checks all required fields exist
- Validates required paths exist on disk
- Validates workflow_type matches (w2)

**Exit codes:**
- `0` = Valid
- `1` = Invalid (prints errors to stderr)

---

### 3. **load_w2_config.py**
**Used by:** init_w2_orchestrator.sh  
**Called as:** `eval "$(python3 load_w2_config.py "$CONFIG_PATH")"`

**What it does:**
- Parses `ghas-w2-config.yml`
- Generates bash export statements
- Converts YAML to shell variables

**Output format:**
```bash
export REPO_OWNER="NehaMeena1234"
export REPO_NAME="GHAS_LAB"
export SERVICE_NAME="GHAS_LAB"
...
```

---

### 4. **create_feature_branch.sh**
**Used by:** Orchestrator (Step 1)  
**Called as:** `bash create_feature_branch.sh "$JIRA_TICKET_ID" "$CONFIG_PATH" "$PRIMARY_PACKAGE" "$EXTRA_COUNT"`

**What it does:**
1. Checks working tree is clean
2. Generates branch name:
   - Single package: `{jira_id}-GHAS-{primary_package}`
   - Multiple: `{jira_id}-GHAS-{primary_package}-and-{extra_count}-more`
3. Creates and checks out branch

**Example output:**
```
SCRUM-15-GHAS-commons-collections-and-9-more
```

---

### 5. **scan_source_imports.py**
**Used by:** Planner (Step 2)  
**Called as:** `python3 scan_source_imports.py "$SOURCE_ROOT"`

**What it does:**
- Recursively scans Java files in `SOURCE_ROOT`
- Finds `import` statements
- Matches against vulnerable package names
- Reports which packages are USED vs UNUSED

**Output format:**
```
USED: jackson-databind (found in ApiResponse.java, ErrorResponse.java)
UNUSED: log4j-core
UNUSED: commons-collections
```

---

### 6. **smoke_check.sh**
**Used by:** Validator (Step 4)  
**Called as:** `bash smoke_check.sh "$START_CMD" "$SMOKE_URL" "$SMOKE_TIMEOUT" "$HTTP_TIMEOUT" "$SERVICE_NAME"`

**What it does:**
1. Starts application in background (`mvn spring-boot:run` or `gradle bootRun`)
2. Polls health endpoint every 5 seconds
3. Waits up to `SMOKE_TIMEOUT` seconds
4. On HTTP 200: kills app, exits 0 (success)
5. On timeout/failure: kills app, exits 1 (failure)

**Config:**
- `workflow2.smoke_check_url`
- `workflow2.smoke_check_timeout_seconds`
- `workflow2.smoke_check_request_timeout_seconds`

---

### 7. **stage_manifests.sh**
**Used by:** Orchestrator (Step 5 - after approval)  
**Called as:** `bash stage_manifests.sh "$BUILD_TOOL" "$REPO_ROOT"`

**What it does:**
- Stages ONLY manifest files for commit
- Maven: stages all `pom.xml` files (excludes `target/`)
- Gradle: stages all `build.gradle` and `build.gradle.kts` files

**Why selective staging?**
- Prevents accidentally committing temp files
- Ensures only dependency changes are committed

---

### 8. **jira_ticket_manager.py** ⭐ CRITICAL
**Used by:** Orchestrator, Reporter (multiple steps)  
**Called as:** `python jira_ticket_manager.py <subcommand> [options]`

**Subcommands used in Workflow 2:**

| Subcommand | Used By | When | Purpose |
|------------|---------|------|---------|
| `get --ticket <ID>` | init_w2_orchestrator.sh | Step 0 | Fetch ticket details (labels, status) |
| `comment --ticket <ID> --body-file <file>` | Reporter | Step 6 | Post workflow report as Jira comment |
| `transition --ticket <ID> --name <status>` | Reporter | Step 6 | Move ticket to "Done" or "In Review" |

**Authentication:**
- Uses `.env` file at repo root
- Requires: `JIRA_BASE_URL`, `JIRA_EMAIL`, `JIRA_API_TOKEN`

**Example usage:**
```bash
# Get ticket
python jira_ticket_manager.py get --ticket SCRUM-15

# Post comment
python jira_ticket_manager.py comment --ticket SCRUM-15 --body-file report.txt

# Transition
python jira_ticket_manager.py transition --ticket SCRUM-15 --name "Done"
```

---

## 🗑️ Scripts NOT Used by Workflow 2

These scripts are in the same directories but belong to **Workflow 1 (Alert Ingestion)**:

| Script | Used By | Purpose |
|--------|---------|---------|
| **fetch_alerts.sh** | Workflow 1 | Fetches GitHub alerts via `gh api` and writes CSV |
| **parse_csv_services.py** | Workflow 1 | Groups alerts by service from CSV |
| **enrich_csv.py** | Workflow 1 | Adds compliance fields to CSV |
| **find_latest_csv.sh** | Workflow 1 | Finds most recent CSV by timestamp |
| **load_config.sh** | Workflow 1 | Loads Workflow 1 config |
| **detect_env.sh** | Workflow 1 | Detects OS/shell environment |

**Note:** After refactoring, Workflow 2 planner now fetches alerts directly via `gh api` instead of using `fetch_alerts.sh` or reading CSVs.

---

## 🚫 Deprecated Scripts (Removed from Workflow 2)

These were referenced by old agents (context-builder, verifier) but are **no longer used** after refactoring:

| Script | Was Used By | Why Removed |
|--------|-------------|-------------|
| **extract_jira_cves.py** | Old verifier | Verifier deleted; validator uses GitHub API instead |
| **parse_jacoco_coverage.py** | Old verifier | Verifier deleted; coverage check removed |
| **enrich_csv.py** | Old context-builder | Context-builder deleted; CSV reading eliminated |

These files still exist in the directories but are **not invoked** by the new optimized workflow.

---

## 📊 Script Execution Flow

### Workflow 2 Complete Flow:

```
Step 0: init_w2_orchestrator.sh
  ├─> validate_config.py (validates YAML)
  ├─> load_w2_config.py (exports variables)
  └─> jira_ticket_manager.py get (validates ticket)

Step 1: create_feature_branch.sh
  └─> Creates branch

Step 2: Planner agent
  └─> scan_source_imports.py (finds package usage)

Step 3: User approval gate
  (no scripts - uses ask_user)

Step 4: Fixer agent
  (no scripts - uses Edit tool directly)

Step 4: Validator agent
  └─> smoke_check.sh (tests app startup)

Step 5: stage_manifests.sh
  └─> Stages manifest files

Step 6: Reporter agent
  ├─> jira_ticket_manager.py comment (posts report)
  └─> jira_ticket_manager.py transition (updates status)
```

---

## 🔄 Script Sync Status

**Both directories are in sync:**
- `.github/scripts/` - ✅ 20 files
- `.claude/scripts/` - ✅ 19 files (no `__pycache__`)

**Keep them synced** when making changes!

---

## 🛠️ Maintenance Notes

### Adding a New Script:
1. Create in `.github/scripts/`
2. Copy to `.claude/scripts/`
3. Update this reference doc
4. Update agent definition if needed

### Modifying a Script:
1. Update in `.github/scripts/`
2. Mirror changes to `.claude/scripts/`
3. Test both paths work

### Removing a Script:
1. Remove from `.github/scripts/`
2. Remove from `.claude/scripts/`
3. Remove references from agents
4. Update this reference doc

---

**Last updated:** 2026-07-09  
**Total Workflow 2 Scripts:** 8 active scripts (6 core + 2 agent-specific)
