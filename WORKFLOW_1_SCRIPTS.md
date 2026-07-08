# Workflow 1 — Alert Ingestion: Scripts Reference

**Purpose:** Fetches open GitHub alerts and creates/updates Jira tickets automatically.

**Runs:** Directly in orchestrator (no sub-agents)

**Total Scripts Used:** 6

---

## 📋 Workflow 1 Overview

```
┌─────────────────────────────────────────────────────────────────┐
│                    WORKFLOW 1 — ALERT INGESTION                 │
├─────────────────────────────────────────────────────────────────┤
│  Input:  None (auto-discovers repos from config)                │
│  Output: Jira tickets created/updated                           │
│  Mode:   Inline execution (no sub-agents)                       │
└─────────────────────────────────────────────────────────────────┘
```

---

## 🔄 Step-by-Step Script Flow

### **Step 0 — Platform Detection**

**Script:** `detect_env.sh`

**Purpose:** Detects OS and sets environment variables for cross-platform compatibility

**Execution:**
```bash
export REPO_ROOT=$(git rev-parse --show-toplevel 2>/dev/null || pwd)
eval "$(sh "$REPO_ROOT/.github/scripts/detect_env.sh")"
echo "REPO_ROOT=$REPO_ROOT"
echo "PLATFORM=$PLATFORM  PYTHON_CMD=$PYTHON_CMD"
```

**What It Does:**
1. Runs `uname -s` to detect operating system:
   - `Darwin` → `PLATFORM=macos`
   - `Linux` → `PLATFORM=linux`
   - `MINGW*` / `MSYS*` → `PLATFORM=windows` (Git Bash on Windows)
2. Sets Python command:
   - macOS/Linux: `PYTHON_CMD=python3`
   - Windows: `PYTHON_CMD=python`
3. Confirms `REPO_ROOT` (git repository root path)

**Exports:**
```bash
export PLATFORM="windows"
export PYTHON_CMD="python"
export REPO_ROOT="/c/Users/NehaMeena/..."
```

**Why Important:** Ensures scripts work on macOS, Linux, and Windows Git Bash without modification.

---

### **Step 1 — Config Loading & Validation**

**Script:** `validate_config.py`

**Purpose:** Validates `ghas-w1-config.yml` and loads required values

**Execution:**
```bash
export CONFIG_PATH="$REPO_ROOT/.github/config/ghas-w1-config.yml"
export SCRIPTS="$REPO_ROOT/.github/scripts"

echo "🔄 [W1] Step 1/5 — Validating config: $CONFIG_PATH"
"$PYTHON_CMD" "$SCRIPTS/validate_config.py" "$CONFIG_PATH"
```

**If validation fails → STOP immediately**

**Then, load specific values:**
```bash
export REPO_OWNER=$("$PYTHON_CMD" "$SCRIPTS/validate_config.py" "$CONFIG_PATH" --get environment.repo_owner)
export GH_CMD=$("$PYTHON_CMD" "$SCRIPTS/validate_config.py" "$CONFIG_PATH" --get tools.gh)
export JIRA_PROJECT=$("$PYTHON_CMD" "$SCRIPTS/validate_config.py" "$CONFIG_PATH" --get jira.project_key)
export PARENT_JIRA=$("$PYTHON_CMD" "$SCRIPTS/validate_config.py" "$CONFIG_PATH" --get jira.parent_jira)
export SEARCH_LABELS=$("$PYTHON_CMD" "$SCRIPTS/validate_config.py" "$CONFIG_PATH" --get jira.search_labels)
export SKIP_STATUSES=$("$PYTHON_CMD" "$SCRIPTS/validate_config.py" "$CONFIG_PATH" --get jira.skip_statuses_for_duplicate_check)
export CSV_OUT_DIR="$REPO_ROOT"
```

**What It Does:**
- Checks all required fields exist in YAML
- Validates paths exist on disk
- Returns specific config values when `--get` flag used
- Fails fast if config is invalid

**Config Values Loaded:**
| Variable | Example | Purpose |
|---|---|---|
| `REPO_OWNER` | `tanishq-sh17` | GitHub organization/user |
| `GH_CMD` | `gh` | GitHub CLI binary name |
| `JIRA_PROJECT` | `HMS` | Jira project key |
| `PARENT_JIRA` | `HMS-5` or `null` | Parent epic key |
| `SEARCH_LABELS` | `GHAS, Connect` | Labels for duplicate search |
| `SKIP_STATUSES` | `To Do, In Progress` | Active statuses (skip creating new ticket) |

**Why Important:** Single source of truth — all config values validated before workflow starts.

---

### **Step 2 — Prerequisites Check**

**No script used** — just inline bash commands:

**GitHub CLI:**
```bash
"$GH_CMD" auth status
```
- Checks if `gh` is authenticated
- Looks for `Logged in to github.com` with `repo` and `read:org` scopes
- If not authenticated → STOP, tell user to run `gh auth login`

**jq availability:**
```bash
jq --version 2>/dev/null || echo "jq not found"
```
- Checks if `jq` (JSON processor) is installed
- If missing → STOP with install instructions

**Why Important:** Prevents failures mid-workflow due to missing tools.

---

### **Step 3 — Fetch GitHub Alerts**

**Script:** `fetch_alerts.sh`

**Purpose:** Fetches open Dependabot, Code Scanning, and Secret Scanning alerts from GitHub API

**Execution:**
```bash
export FETCH_SCRIPT="$REPO_ROOT/.github/scripts/fetch_alerts.sh"
echo "🔄 [W1] Step 3/5 — Fetching alerts for all repos under: $REPO_OWNER"

bash "$FETCH_SCRIPT" "$CSV_OUT_DIR" "$REPO_OWNER"
```

**What It Does:**

1. **Reads hardcoded repo list** inside the script:
   ```bash
   # Inside fetch_alerts.sh
   REPOS="
   HMS
   BillingService
   AuthService
   PortalUI
   "
   ```
   **NOTE:** Edit this `REPOS` variable inside `fetch_alerts.sh` to change which repositories are scanned.

2. **For each repo**, fetches 3 alert types via `gh api`:
   - **Dependabot alerts:**
     ```bash
     gh api "repos/$REPO_OWNER/$REPO/dependabot/alerts?state=open&per_page=100" --paginate
     ```
   - **Code Scanning alerts:**
     ```bash
     gh api "repos/$REPO_OWNER/$REPO/code-scanning/alerts?state=open&per_page=100" --paginate
     ```
   - **Secret Scanning alerts:**
     ```bash
     gh api "repos/$REPO_OWNER/$REPO/secret-scanning/alerts?state=open&per_page=100" --paginate
     ```

3. **Processes JSON responses** with `jq`:
   - Extracts: `ghsa_id`, `cve_id`, `title`, `severity`, `created_at`, `html_url`
   - Calculates: `due_date` (created + SLA days), `ageDays`, `nonCompliant` flag
   - Sets: `service` = repo name, `type` = alert type

4. **Writes single consolidated CSV:**
   ```
   github_alerts_20260708_143022.csv
   ```
   **Filename pattern:** `github_alerts_<timestamp>.csv`

**CSV Structure:**
```csv
service,type,ghsa_id,cve_id,title,severity,created,due,url,Application,nonCompliant,ageDays
HMS,dependabot,GHSA-xxx,CVE-2021-44228,Log4Shell RCE,critical,2026-01-15,2026-01-22,https://...,HMS,1,174
BillingService,code_scanning,,,"Hardcoded credentials",high,2026-03-10,2026-03-17,https://...,BillingService,0,120
```

**Output:**
- One CSV file containing all alerts across all repos
- Each row = one alert
- `ALERT_COUNT` variable set to total row count

**Why Important:** Single API call batch for all repos — efficient, produces one unified dataset.

---

### **Step 4 — CSV Resolution & Service Derivation**

**Scripts (2):** `find_latest_csv.sh` + `parse_csv_services.py`

**Purpose:** Find the CSV written by Step 3, count alerts, extract service list

**Execution:**

**4a. Find CSV:**
```bash
export CSV_PATH=$(sh "$SCRIPTS/find_latest_csv.sh" "$CSV_OUT_DIR")
if [ -z "$CSV_PATH" ]; then
  echo "❌ [W1] FAILED at Step 4: no github_alerts_*.csv found in $CSV_OUT_DIR"
  exit 1
fi
echo "CSV_PATH=$CSV_PATH"
```

**What `find_latest_csv.sh` Does:**
- Searches for `github_alerts_*.csv` in `$CSV_OUT_DIR`
- Sorts by timestamp in filename (most recent first)
- Returns path of newest file to stdout

**4b. Count Alerts:**
```bash
export TOTAL_ALERT_COUNT=$(tail -n +2 "$CSV_PATH" 2>/dev/null | wc -l | tr -d ' ')
echo "TOTAL_ALERT_COUNT=$TOTAL_ALERT_COUNT"
```
- Skips header line (`tail -n +2`)
- Counts data rows
- If `TOTAL_ALERT_COUNT = 0` → workflow stops with success (nothing to do)

**4c. Extract Services:**
```bash
export ALERT_SERVICES=$("$PYTHON_CMD" "$SCRIPTS/parse_csv_services.py" "$CSV_PATH")
echo "ALERT_SERVICES=$ALERT_SERVICES"
```

**What `parse_csv_services.py` Does:**
- Reads CSV file
- Extracts unique values from `service` column
- Filters to services with alert rows (count > 0)
- Returns comma-separated list

**Example Output:**
```
CSV_PATH=/c/Users/.../github_alerts_20260708_143022.csv
TOTAL_ALERT_COUNT=47
ALERT_SERVICES=HMS,BillingService,AuthService
```

**Why Important:** 
- Zero-alert services are excluded (no unnecessary Jira operations)
- Service list drives Step 5 batch processing

---

### **Step 5 — Create/Update Jira Tickets**

**Script:** `jira_ticket_manager.py` (the powerhouse!)

**Purpose:** Creates new Jira tickets or updates existing ones for each service with alerts

**Execution:**
```bash
export JIRA_SCRIPT="$REPO_ROOT/.github/scripts/jira_ticket_manager.py"
echo "🔄 [W1] Step 5/5 — Running process-all for services: $ALERT_SERVICES"

"$PYTHON_CMD" "$JIRA_SCRIPT" process-all \
  --project  "$JIRA_PROJECT" \
  --csv      "$CSV_PATH" \
  --labels   "$SEARCH_LABELS" \
  --parent   "$PARENT_JIRA" \
  --statuses "$SKIP_STATUSES" \
  --services "$ALERT_SERVICES"
```

**What `jira_ticket_manager.py process-all` Does:**

**1. Single JQL Search (Batch):**
   - Searches for existing GHAS tickets with matching labels and parent:
     ```sql
     project = HMS 
     AND labels IN (Connect, GHAS) 
     AND (parent = CONNECT-1035 OR parent is EMPTY)
     AND status IN ("To Do", "Funnel", "Analysis", "In Dev", "In Progress", "Blocked", "On Hold")
     ```
   - Returns all active tickets in one API call

**2. Per-Service Processing:**

For each service in `$ALERT_SERVICES`:

**a. Check if active ticket exists:**
   - Searches cached JQL results for ticket with:
     - Same service name in title (e.g., "Address GHAS vulnerabilities for HMS...")
     - Status in `$SKIP_STATUSES` (active statuses)
     - Same parent (if configured)

**b. Compare CVEs (if ticket found):**
   - Extracts CVEs from CSV for this service
   - Extracts CVEs from existing ticket description
   - If **new CVEs found** → UPDATE ticket description with new alert table
   - If **no new CVEs** → SKIP (log "no change")

**c. Create new ticket (if no active ticket):**
   - Title: `"Address GHAS vulnerabilities for HMS [Critical-2, High-5, Medium-3, Low-1]"`
   - Description: Markdown table with all alerts:
     ```markdown
     ## GHAS Vulnerabilities

     | GHSA ID | CVE ID | Title | Compliance Status |
     |---------|--------|-------|-------------------|
     | GHSA-xxx | CVE-2021-44228 | Log4Shell RCE | ❌ **Non-Compliant** |
     | GHSA-yyy | CVE-2015-7501 | Commons Collections RCE | ✅ Compliant |
     ```
   - Labels: `$SEARCH_LABELS` + `$SERVICE_NAME`
   - Parent: `$PARENT_JIRA` (if configured)
   - Custom fields: `Application`, `Team`, `Priority`, `Story Points` (from config)

**d. Write back to CSV:**
   - Adds `jira_key` column (e.g., `HMS-47`)
   - Adds `jira_status` column (e.g., `To Do`)
   - Updates CSV file on disk

**3. Output JSON Summary:**

Prints to stdout:
```json
{
  "created": ["HMS-47", "HMS-48"],
  "updated": ["HMS-45"],
  "skipped": ["HMS-42", "HMS-43"],
  "failed": []
}
```

Per-service progress printed to stderr:
```
[HMS] CREATED HMS-47 (5 alerts)
[BillingService] UPDATED HMS-45 (3 new CVEs)
[AuthService] SKIP HMS-42 (no new CVEs)
```

**Authentication:**
- Reads `.env` file in repo root:
  ```
  JIRA_BASE_URL=https://tanishqshrivas.atlassian.net
  JIRA_EMAIL=your-email@company.com
  JIRA_API_TOKEN=your-atlassian-api-token
  ```

**Error Handling:**
- Individual service failures don't abort batch (added to `"failed"` array)
- Non-zero exit code only if entire batch fails

**Why Important:**
- **Single JQL search** for all services (not N searches)
- **Batch processing** in one Python process (fast)
- **Smart duplicate detection** (status-aware, CVE comparison)
- **Never closes tickets** — only creates or updates

---

## 📊 Final Output

**Orchestrator displays summary:**

```
╔══════════════════════════════════════════════════════╗
║      WORKFLOW 1 — ALERT INGESTION COMPLETE           ║
╠══════════════════════════════════════════════════════╣
║  Services processed   : 3 (HMS, BillingService, AuthService)
║  Total alerts         : 47                           ║
║  Jira tickets created : 2  → [HMS-47, HMS-48]        ║
║  Jira tickets updated : 1  → [HMS-45]                ║
║  Jira tickets skipped : 2  (no new CVEs)             ║
╚══════════════════════════════════════════════════════╝
```

**Updated CSV includes Jira tracking:**
```csv
service,type,ghsa_id,cve_id,title,severity,created,due,url,Application,nonCompliant,ageDays,jira_key,jira_status
HMS,dependabot,GHSA-xxx,CVE-2021-44228,Log4Shell,critical,2026-01-15,2026-01-22,https://...,HMS,1,174,HMS-47,To Do
```

---

## 🎯 Script Summary Table

| Step | Script | Input | Output | Lines | Critical? |
|---|---|---|---|---|---|
| **0** | `detect_env.sh` | None | `PLATFORM`, `PYTHON_CMD` | 45 | ✅ |
| **1** | `validate_config.py` | `ghas-w1-config.yml` | Validated config values | 180 | ✅ |
| **3** | `fetch_alerts.sh` | `$REPO_OWNER` | `github_alerts_*.csv` | 210 | ✅ |
| **4a** | `find_latest_csv.sh` | `$CSV_OUT_DIR` | CSV path | 25 | ✅ |
| **4b** | `parse_csv_services.py` | CSV path | Service list | 35 | ✅ |
| **5** | `jira_ticket_manager.py` | CSV + config | Created/updated tickets | 319 | ✅✅✅ |

**Total:** 6 scripts, ~814 lines of code

---

## 🔑 Key Design Decisions

### **1. Script-Driven Repo List**
The repository list is **hardcoded inside `fetch_alerts.sh`**, not in the config file. 

**Why?**
- Config-driven mode would require one entry per repo (verbose)
- Script-driven mode = edit one list in one place
- Trade-off: less flexible, but simpler for large repo counts

**To change repos:**
Edit `.github/scripts/fetch_alerts.sh`:
```bash
REPOS="
HMS
YourNewRepo
AnotherRepo
"
```

### **2. Single Consolidated CSV**
All alerts across all repos → one CSV file.

**Why?**
- Single data source for Jira processing
- Easy to archive/audit (one file per run)
- Simplifies Step 4 parsing

### **3. Batch Jira Processing**
`process-all` command processes all services in one Python call.

**Why?**
- **1 JQL search** (not N searches per service)
- Shared Jira connection (no re-auth)
- ~5-10x faster than per-service calls

### **4. Status-Aware Duplicate Detection**
Only creates new ticket if no **active** ticket exists (status in `$SKIP_STATUSES`).

**Why?**
- Completed tickets (`Done`, `Closed`) don't block new ticket creation
- Avoids "duplicate ticket already Done" issue
- Allows re-opening work if alerts recur

### **5. Never Closes Tickets**
Workflow 1 **only creates or updates** — never transitions to `Done`.

**Why?**
- Closing should be manual decision (after human verification)
- Alerts might resolve but vulnerabilities still exist
- Avoids premature closures

---

## 🛠️ Maintenance Notes

### **Common Tasks:**

**Add a new repository to scan:**
1. Edit `.github/scripts/fetch_alerts.sh`
2. Add repo name to `REPOS` variable
3. No config change needed

**Change Jira project:**
1. Edit `.github/config/ghas-w1-config.yml`
2. Update `jira.project_key`
3. Update `jira.site_url` if different Jira instance

**Change SLA thresholds:**
1. Edit `.github/scripts/fetch_alerts.sh`
2. Update `CRITICAL_SLA`, `HIGH_SLA`, etc. variables
3. Affects `due` date and `nonCompliant` flag calculation

**Test individual scripts:**
```bash
# Test platform detection
sh .github/scripts/detect_env.sh

# Test config validation
python3 .github/scripts/validate_config.py .github/config/ghas-w1-config.yml

# Test alert fetching (dry run - comment out CSV write in script)
bash .github/scripts/fetch_alerts.sh /tmp tanishq-sh17

# Test Jira operations (requires .env)
python3 .github/scripts/jira_ticket_manager.py search --jql "project=HMS"
```

---

## ✅ Success Criteria

Workflow 1 succeeds when:
- ✅ All 3 alert types fetched from all repos
- ✅ CSV written with non-zero alert count
- ✅ Services extracted from CSV
- ✅ Jira tickets created/updated for all services
- ✅ No failed services in JSON output
- ✅ CSV enriched with `jira_key` and `jira_status` columns

---

**Workflow 1 is fully automated** — no human gates, no sub-agents, just 6 scripts running sequentially! 🚀
