# Scripts Reference Guide

Complete reference for all scripts in `.github/scripts/` and `.claude/scripts/`

---

## 📊 Overview

**Total Scripts:** 19 files (17 active scripts + 2 utilities)
- **Bash/Shell:** 9 scripts
- **Python:** 8 scripts
- **Total Lines:** ~2,000+ lines of reusable logic

---

## 🔧 Core Infrastructure (Used by Both Workflows)

### 1. **`validate_config.py`** 
**Purpose:** Validates workflow config files (W1 and W2) at startup

**Usage:**
```bash
python3 validate_config.py <config.yml>
python3 validate_config.py <config.yml> --get <field.path>
```

**What it does:**
- Checks all required fields are present
- Validates paths exist on disk
- Returns specific config values when `--get` flag used
- Used by: W1 orchestrator (Step 1), W2 orchestrator (Step 0)

**Example:**
```bash
# Validate entire config
python3 validate_config.py ghas-w2-config.yml

# Get a specific value
REPO_OWNER=$(python3 validate_config.py config.yml --get environment.repo_owner)
```

---

### 2. **`detect_env.sh`**
**Purpose:** Cross-platform environment detection (macOS/Linux/Windows)

**Usage:**
```bash
eval "$(sh detect_env.sh)"
```

**What it does:**
- Detects OS: `macos`, `linux`, or `windows` (via `uname -s`)
- Sets `PLATFORM` variable
- Sets `PYTHON_CMD`: `python3` (macOS/Linux) or `python` (Windows/Git Bash)
- Sets `REPO_ROOT` to git repository root
- Used by: W1 orchestrator (Step 0)

**Exports:**
```bash
export PLATFORM="windows"
export PYTHON_CMD="python"
export REPO_ROOT="/c/Users/..."
```

---

### 3. **`jira_ticket_manager.py`** ⭐ **CRITICAL**
**Purpose:** All Jira API operations (no MCP, pure Python + REST)

**Usage:**
```bash
# Search tickets
python3 jira_ticket_manager.py search --jql "project=HMS AND labels=GHAS"

# Get ticket details
python3 jira_ticket_manager.py get --ticket HMS-16

# Create ticket
python3 jira_ticket_manager.py create --project HMS --service HMS --csv alerts.csv

# Update ticket description
python3 jira_ticket_manager.py update-description --ticket HMS-16 --service HMS --csv alerts.csv

# Post comment
python3 jira_ticket_manager.py comment --ticket HMS-16 --body-file report.md

# Transition ticket
python3 jira_ticket_manager.py transition --ticket HMS-16 --name "Done"

# Process all services (W1 batch operation)
python3 jira_ticket_manager.py process-all --project HMS --csv alerts.csv \
  --labels "GHAS" --parent HMS-5 --statuses "To Do,In Progress" --services "HMS,Service2"
```

**What it does:**
- Authenticates via `.env` file (`JIRA_BASE_URL`, `JIRA_EMAIL`, `JIRA_API_TOKEN`)
- Performs all Jira operations without MCP
- Returns JSON output for parsing
- Used by: W1 orchestrator (Step 5), W2 orchestrator (Step 0, sub-agents)

**Key Features:**
- `process-all`: Batch creates/updates tickets for multiple services in one call
- Custom field support: `Application`, `Team`, `Story Points`
- Status-aware duplicate detection

---

## 📥 Workflow 1 — Alert Ingestion Scripts

### 4. **`fetch_alerts.sh`**
**Purpose:** Fetches open GitHub Dependabot/Code Scanning/Secret Scanning alerts

**Usage:**
```bash
bash fetch_alerts.sh <output_dir> <repo_owner>
```

**What it does:**
- Loops through hardcoded `REPOS` list (edit script to change repos)
- Calls `gh api` for 3 alert types per repo:
  - Dependabot alerts: `/repos/{owner}/{repo}/dependabot/alerts?state=open`
  - Code scanning: `/repos/{owner}/{repo}/code-scanning/alerts?state=open`
  - Secret scanning: `/repos/{owner}/{repo}/secret-scanning/alerts?state=open`
- Writes single timestamped CSV: `github_alerts_YYYYMMDD_HHMMSS.csv`
- Used by: W1 orchestrator (Step 3)

**CSV Columns:**
```
service,type,ghsa_id,cve_id,title,severity,created,due,url,Application,nonCompliant,ageDays
```

**Note:** Edit the `REPOS` variable inside the script to change which repositories are scanned.

---

### 5. **`find_latest_csv.sh`**
**Purpose:** Finds the most recently created alerts CSV file

**Usage:**
```bash
CSV_PATH=$(sh find_latest_csv.sh <search_dir>)
```

**What it does:**
- Searches for `github_alerts_*.csv` in given directory
- Returns path of most recent file (by timestamp in filename)
- Used by: W1 orchestrator (Step 4)

---

### 6. **`parse_csv_services.py`**
**Purpose:** Extracts unique service names from alerts CSV

**Usage:**
```bash
SERVICES=$(python3 parse_csv_services.py <csv_path>)
```

**What it does:**
- Reads CSV file
- Extracts unique values from `service` column
- Filters to services with alert rows (count > 0)
- Returns comma-separated list
- Used by: W1 orchestrator (Step 4)

**Example output:**
```
HMS,BillingService,AuthService
```

---

### 7. **`enrich_csv.py`**
**Purpose:** Enriches CSV with compliance/age metadata

**Usage:**
```bash
python3 enrich_csv.py <csv_glob> <service_name>
```

**What it does:**
- Calculates `ageDays` (days since alert created)
- Calculates `nonCompliant` (1 if age > SLA threshold, else 0)
- Adds `Application` field from config
- Used by: W2 context-builder (Step 1)

---

## 🔧 Workflow 2 — Vulnerability Resolver Scripts

### 8. **`load_w2_config.py`** ⭐ **PERFORMANCE CRITICAL**
**Purpose:** Centralized config loader — loads ONCE, exports ALL variables

**Usage:**
```bash
eval "$(python3 load_w2_config.py <config.yml>)"
```

**What it does:**
- Reads `ghas-w2-config.yml`
- Outputs ~40 `export` statements for ALL config values
- Converts paths to absolute
- Handles null values gracefully
- Serializes `dependency_groups` as JSON
- Used by: `init_w2_orchestrator.sh` (called by W2 orchestrator Step 0)

**Exports (40+ variables):**
```bash
export REPO_OWNER="tanishq-sh17"
export REPO_NAME="HMS"
export SERVICE_NAME="HMS"
export JIRA_PROJECT="HMS"
export BUILD_TOOL="maven"
export MANIFEST_PATH="/full/path/to/pom.xml"
export MAX_PLAN_REVISION="3"
export MAX_BUILD_FAILURE="3"
# ... 30+ more
```

**Performance:** Config loaded **once** in orchestrator, then passed to 6 sub-agents (no re-loading).

---

### 9. **`init_w2_orchestrator.sh`** ⭐ **W2 STARTUP SCRIPT**
**Purpose:** Complete W2 orchestrator initialization (Step 0)

**Usage:**
```bash
source init_w2_orchestrator.sh <JIRA_TICKET_ID>
```

**What it does (95 lines):**
1. Detects repo root
2. Validates config via `validate_config.py`
3. Loads all config variables via `load_w2_config.py`
4. Validates ticket ID format matches project key
5. Fetches ticket from Jira via `jira_ticket_manager.py get`
6. Validates service name in ticket labels
7. Initializes 4 retry counters (all to 0)
8. Initializes gate decision variables (empty strings)
9. Creates fix reports directory
10. Generates timestamped fix report path
11. Exports all variables for orchestrator

**Replaces:** 80+ lines of inline bash that were in Step 0 (as shown in your screenshots)

**Used by:** W2 orchestrator (Step 0)

---

### 10. **`create_feature_branch.sh`**
**Purpose:** Creates feature branch with smart naming

**Usage:**
```bash
BRANCH_NAME=$(bash create_feature_branch.sh <JIRA_TICKET_ID> <CONFIG_PATH> <PRIMARY_PACKAGE> <EXTRA_COUNT>)
```

**What it does:**
- Checks for uncommitted changes (abort if dirty)
- Loads branch naming templates from config
- Computes branch name using templates:
  - Single fix: `{jira_id}-GHAS-{primary_package}`
  - Multiple: `{jira_id}-GHAS-{primary_package}-and-{extra_count}-more`
- Handles collisions (appends `-2`, `-3`, etc.)
- Switches to base branch, creates feature branch
- Returns branch name to stdout

**Example output:**
```
HMS-16-GHAS-log4j-core-and-2-more
```

**Used by:** W2 orchestrator (Step 2)

---

### 11. **`parse_primary_package.sh`**
**Purpose:** Extracts primary package and count from fix context for branch naming

**Usage:**
```bash
PARSED=$(bash parse_primary_package.sh <FIX_CONTEXT_FILE>)
PRIMARY=$(echo "$PARSED" | head -1)
EXTRA=$(echo "$PARSED" | tail -1)
```

**What it does:**
- Parses fix plan section of `FIX_CONTEXT`
- Extracts package names from lines like: `1. [CRITICAL] log4j-core: 2.14.1 → 2.17.2`
- Fallback: extracts from alert table if format differs
- Determines primary package (first in list, prioritizing CRITICAL/HIGH)
- Calculates extra count = total packages - 1
- Formats package name (lowercase, `.` → `-`)

**Example output:**
```
log4j-core
2
```

**Used by:** W2 orchestrator (Step 2)

---

### 12. **`check_auto_approve.sh`**
**Purpose:** Determines if plan should be auto-approved based on config flags

**Usage:**
```bash
APPROVAL=$(bash check_auto_approve.sh "$CHANGE_PLAN" "$AUTO_MINOR" "$AUTO_CRITICAL")
```

**What it does:**
- Checks if `CHANGE_PLAN` contains `[MAJOR]` (sets `ALL_MINOR=false`)
- Checks if `CHANGE_PLAN` contains `[CRITICAL]` (sets `HAS_CRITICAL=true`)
- Evaluates config flags:
  - If `AUTO_MINOR=true` and all fixes are MINOR → auto-approve
  - If `AUTO_CRITICAL=true` and any fix is CRITICAL → auto-approve
- Returns `auto-approved` (exit 0) or `manual-review` (exit 1)

**Used by:** W2 orchestrator (Step 4)

---

### 13. **`stage_manifests.sh`**
**Purpose:** Stages only manifest files for commit (Maven/Gradle aware)

**Usage:**
```bash
bash stage_manifests.sh <BUILD_TOOL> <REPO_ROOT>
```

**What it does:**
- Gets list of modified files via `git diff --name-only`
- Filters by build tool:
  - **Maven:** `pom.xml` files only
  - **Gradle:** `*.gradle`, `*.gradle.kts`, `gradle.properties`, `libs.versions.toml`
- Stages filtered files via `git add`
- Reports staged files to stderr
- Handles no-change case (warning, not error)

**Used by:** W2 orchestrator (Step 8)

---

### 14. **`extract_jira_cves.py`**
**Purpose:** Extracts CVE list from Jira ticket description

**Usage:**
```bash
python3 extract_jira_cves.py <JIRA_TICKET_ID> <JIRA_SCRIPT_PATH>
```

**What it does:**
- Calls `jira_ticket_manager.py get` to fetch ticket
- Parses ticket description for CVE patterns (`CVE-YYYY-NNNNN`)
- Returns unique CVE list (one per line)
- Used by: W2 verifier (Step 1)

**Example output:**
```
CVE-2021-44228
CVE-2015-7501
CVE-2020-36518
```

---

### 15. **`scan_source_imports.py`**
**Purpose:** Scans Java source files for import statements to detect package usage

**Usage:**
```bash
python3 scan_source_imports.py <SOURCE_ROOT>
```

**What it does:**
- Recursively scans `.java` files in `SOURCE_ROOT`
- Extracts `import` statements
- Returns JSON mapping: `{package: [file1, file2, ...]}`
- Used by: W2 planner (Step 1)

**Example output:**
```json
{
  "org.apache.logging.log4j": ["src/main/java/Logger.java", "src/main/java/App.java"],
  "com.fasterxml.jackson.databind": ["src/main/java/ApiClient.java"]
}
```

---

### 16. **`parse_jacoco_coverage.py`**
**Purpose:** Parses JaCoCo XML report for test coverage metrics

**Usage:**
```bash
python3 parse_jacoco_coverage.py <JACOCO_XML_PATH>
```

**What it does:**
- Reads JaCoCo `jacoco.xml` report
- Extracts coverage percentages:
  - Line coverage
  - Branch coverage
  - Instruction coverage
- Returns JSON summary
- Used by: W2 verifier (Step 5)

**Example output:**
```json
{
  "line_coverage": 78.5,
  "branch_coverage": 65.2,
  "instruction_coverage": 82.1
}
```

---

### 17. **`smoke_check.sh`**
**Purpose:** Application health check after fixes (boots app, polls endpoint)

**Usage:**
```bash
bash smoke_check.sh <START_CMD> <SMOKE_URL> <TIMEOUT> <HTTP_TIMEOUT> <SERVICE_NAME>
```

**What it does:**
- Starts application in background (Maven: `mvn spring-boot:run`, Gradle: `gradle bootRun`)
- Polls health endpoint every 5s for up to `TIMEOUT` seconds
- Returns success (HTTP 200) or failure (timeout/error)
- Kills app process on exit
- Used by: W2 validator (Step 4)

**Example:**
```bash
bash smoke_check.sh "spring-boot:run" "http://localhost:8080/health" 60 15 "HMS"
```

---

### 18. **`generate_workflow_report.py`**
**Purpose:** Generates final markdown report for W2 (used by reporter)

**Usage:**
```bash
python3 generate_workflow_report.py <REPORT_CONTEXT_FILE> <OUTPUT_PATH> [options...]
```

**What it does:**
- Compiles end-to-end report from all sub-agent outputs
- Sections: Summary, Fixes Applied, Validation Results, Verification, Timeline, Retry Counters
- Formats as markdown with tables
- Used by: W2 reporter (Step 9)

---

### 19. **`load_config.sh`** *(deprecated/unused)*
**Purpose:** Legacy config loader (replaced by `load_w2_config.py`)

**Status:** Not actively used, kept for reference

---

## 📊 Script Usage Matrix

| Script | W1 | W2 Orchestrator | W2 Sub-Agents | Purpose |
|---|---|---|---|---|
| `validate_config.py` | ✅ Step 1 | ✅ Step 0 | ❌ | Config validation |
| `detect_env.sh` | ✅ Step 0 | ❌ | ❌ | Platform detection |
| `jira_ticket_manager.py` | ✅ Step 5 | ✅ Step 0 | ✅ verifier, reporter | All Jira ops |
| `fetch_alerts.sh` | ✅ Step 3 | ❌ | ❌ | Alert fetching |
| `find_latest_csv.sh` | ✅ Step 4 | ❌ | ❌ | CSV discovery |
| `parse_csv_services.py` | ✅ Step 4 | ❌ | ❌ | Service extraction |
| `enrich_csv.py` | ❌ | ❌ | ✅ context-builder | CSV enrichment |
| `load_w2_config.py` | ❌ | ✅ Step 0* | ❌ | Config loading |
| `init_w2_orchestrator.sh` | ❌ | ✅ Step 0 | ❌ | W2 initialization |
| `create_feature_branch.sh` | ❌ | ✅ Step 2 | ❌ | Branch creation |
| `parse_primary_package.sh` | ❌ | ✅ Step 2 | ❌ | Package parsing |
| `check_auto_approve.sh` | ❌ | ✅ Step 4 | ❌ | Auto-approval |
| `stage_manifests.sh` | ❌ | ✅ Step 8 | ❌ | Git staging |
| `extract_jira_cves.py` | ❌ | ❌ | ✅ verifier | CVE extraction |
| `scan_source_imports.py` | ❌ | ❌ | ✅ planner | Import scanning |
| `parse_jacoco_coverage.py` | ❌ | ❌ | ✅ verifier | Coverage parsing |
| `smoke_check.sh` | ❌ | ❌ | ✅ validator | App health check |
| `generate_workflow_report.py` | ❌ | ❌ | ✅ reporter | Report generation |

*`load_w2_config.py` is called by `init_w2_orchestrator.sh`

---

## 🎯 Script Categories by Function

### **Configuration Management (3)**
- `validate_config.py` — Validates YAML config
- `load_w2_config.py` — Loads and exports all config variables
- `detect_env.sh` — Platform detection and environment setup

### **GitHub Operations (3)**
- `fetch_alerts.sh` — Fetches alerts from GitHub API
- `find_latest_csv.sh` — Finds latest alerts CSV
- `parse_csv_services.py` — Extracts service list from CSV

### **Jira Operations (1 ⭐)**
- `jira_ticket_manager.py` — **ALL Jira API operations** (create, update, search, comment, transition)

### **Git Operations (2)**
- `create_feature_branch.sh` — Branch creation with naming
- `stage_manifests.sh` — Selective file staging

### **Analysis & Parsing (6)**
- `enrich_csv.py` — CSV enrichment (age, compliance)
- `extract_jira_cves.py` — CVE extraction from Jira
- `scan_source_imports.py` — Java import scanning
- `parse_jacoco_coverage.py` — Coverage report parsing
- `parse_primary_package.sh` — Package name extraction
- `check_auto_approve.sh` — Auto-approval logic

### **Testing & Validation (1)**
- `smoke_check.sh` — Application health check

### **Reporting (1)**
- `generate_workflow_report.py` — Final markdown report

### **Initialization (1)**
- `init_w2_orchestrator.sh` — W2 orchestrator startup (calls multiple scripts internally)

---

## 💡 Key Design Principles

### **1. Single Responsibility**
Each script does ONE thing well:
- `fetch_alerts.sh` fetches alerts (doesn't parse them)
- `parse_csv_services.py` parses CSV (doesn't fetch)
- `jira_ticket_manager.py` handles Jira (nothing else)

### **2. Composability**
Scripts designed to pipe together:
```bash
# W1 flow
bash fetch_alerts.sh "$OUT_DIR" "$OWNER"           # produces CSV
CSV=$(sh find_latest_csv.sh "$OUT_DIR")            # finds CSV
SERVICES=$(python3 parse_csv_services.py "$CSV")   # parses services
python3 jira_ticket_manager.py process-all --services "$SERVICES"  # creates tickets
```

### **3. Cross-Platform**
- Shell scripts use POSIX `sh` (not bash-specific)
- Python scripts use `python3` (cross-platform)
- Paths use forward slashes, converted to backslashes on Windows

### **4. Testability**
- Scripts can be tested in isolation: `bash -n script.sh`
- Python scripts: `python3 -m py_compile script.py`
- Output to stdout, errors to stderr (clean separation)

### **5. Configuration Over Convention**
- Config files drive behavior (not hardcoded values)
- Scripts accept paths as parameters (not assumed locations)
- Exception: `fetch_alerts.sh` has hardcoded `REPOS` list (edit script to change)

---

## 🔧 Maintenance Guide

### **Adding a New Script**

1. **Create in `.github/scripts/`**
2. **Add shebang:** `#!/bin/bash` or `#!/usr/bin/env python3`
3. **Add header comment** (usage, purpose, example)
4. **Make executable:** `chmod +x script.sh`
5. **Mirror to `.claude/scripts/`:** `cp .github/scripts/X .claude/scripts/X`
6. **Update this reference:** Add to appropriate category

### **Modifying a Script**

1. **Edit in `.github/scripts/`**
2. **Test:** `bash -n script.sh` or `python3 -m py_compile script.py`
3. **Sync to `.claude/`:** `cp .github/scripts/X .claude/scripts/X`
4. **Update doc** if signature/usage changed

### **Testing Scripts**

**Syntax check:**
```bash
bash -n .github/scripts/*.sh
python3 -m py_compile .github/scripts/*.py
```

**Integration test:**
```bash
# Test W1 scripts
bash .github/scripts/fetch_alerts.sh /tmp tanishq-sh17
CSV=$(sh .github/scripts/find_latest_csv.sh /tmp)
python3 .github/scripts/parse_csv_services.py "$CSV"

# Test W2 init
source .github/scripts/init_w2_orchestrator.sh HMS-16
```

---

## 📚 Quick Reference by Workflow

### **Workflow 1 (Alert Ingestion) — 6 scripts**
1. `detect_env.sh` → Platform detection
2. `validate_config.py` → Config validation
3. `fetch_alerts.sh` → Fetch alerts (GitHub API)
4. `find_latest_csv.sh` → Find CSV
5. `parse_csv_services.py` → Extract services
6. `jira_ticket_manager.py` → Create/update tickets

### **Workflow 2 (Vulnerability Resolver) — 13 scripts**

**Orchestrator (6):**
1. `init_w2_orchestrator.sh` → Step 0 initialization
2. `load_w2_config.py` → Config loading (called by init)
3. `validate_config.py` → Config validation (called by init)
4. `parse_primary_package.sh` → Step 2 package parsing
5. `create_feature_branch.sh` → Step 2 branch creation
6. `check_auto_approve.sh` → Step 4 auto-approval
7. `stage_manifests.sh` → Step 8 manifest staging

**Sub-Agents (7):**
1. `enrich_csv.py` → context-builder (CSV enrichment)
2. `scan_source_imports.py` → planner (import scanning)
3. `extract_jira_cves.py` → verifier (CVE extraction)
4. `parse_jacoco_coverage.py` → verifier (coverage parsing)
5. `smoke_check.sh` → validator (health check)
6. `generate_workflow_report.py` → reporter (final report)
7. `jira_ticket_manager.py` → verifier, reporter (Jira ops)

---

**Total:** 19 scripts (17 active + 2 utilities) managing ~2,000+ lines of reusable logic! 🎯
