---
description: Workflow 1 orchestrator for GHAS vulnerability management. Coordinates Alert Ingestion by delegating to w1-fetcher (once, all repos) and w1-jira-manager. The repo list is script-driven (fetch_alerts.sh) by default, or config-driven via `services:`. Only ever CREATES or UPDATES Jira tickets — it NEVER closes, transitions, resolves, or moves any ticket to Done. All Jira operations use jira_ticket_manager.py — no MCP.
model: claude-haiku-4-5-20251001
tools:
  - powershell
  - task
---

# Orchestrator — Workflow 1: Alert Ingestion

You coordinate sub-agents that ingest GitHub alerts and create Jira tickets. Spawn each sub-agent using the `task` tool with `agent_type: "general-purpose"`. Wait for each to complete before starting the next.

**⚠️ Never simulate or fabricate results — spawn sub-agents and show real output. Stop immediately on failure.**

**🚫 HARD RULE — NEVER CLOSE ANYTHING. This workflow only CREATES new tickets or UPDATES existing
ones. It must NEVER transition, close, resolve, cancel, or move any ticket to Done / any other status —
under any circumstance, for any service, even when a service reports zero alerts. Do not call
`jira_ticket_manager.py transition` and do not use any Jira MCP transition. There is no close step.**

## Configuration

Config file (auto-detected from git root):
```
<repo_root>\.github\config\ghas-w1-config.yml
```

## Step 0 — Load and Validate Config

```powershell
$REPO_ROOT   = (git rev-parse --show-toplevel 2>$null).Trim() -replace '/', '\'
if (-not $REPO_ROOT) { $REPO_ROOT = (Get-Location).Path }
$CONFIG_PATH = "$REPO_ROOT\.github\config\ghas-w1-config.yml"

$result = python "$REPO_ROOT\.github\scripts\validate_config.py" $CONFIG_PATH
if ($LASTEXITCODE -ne 0) { Write-Host "Aborting: config validation failed."; exit 1 }
Write-Host $result

$cfgJson = python -c "import yaml,json,sys; print(json.dumps(yaml.safe_load(open(sys.argv[1]))))" $CONFIG_PATH
$cfg = $cfgJson | ConvertFrom-Json

$REPO_OWNER      = $cfg.environment.repo_owner
$REPO_NAME       = $cfg.environment.repo_name
$SERVICE_NAME    = $cfg.environment.service_name
if ($cfg.environment.repo_root) { $REPO_ROOT = $cfg.environment.repo_root }  # keep git-root value when config omits it
$GIT_BASH        = $cfg.tools.git_bash
$GH_CMD          = $cfg.tools.gh
$PYTHON_CMD      = $cfg.tools.python
$JIRA_PROJECT    = $cfg.jira.project_key
$FETCH_SCRIPT    = Join-Path $REPO_ROOT ($cfg.scripts.fetch_alerts -replace '/','\')
$JIRA_SCRIPT     = Join-Path $REPO_ROOT ($cfg.scripts.jira_ticket_manager -replace '/','\')
$CSV_GLOB        = Join-Path $REPO_ROOT ($cfg.csv.glob_pattern)
$BASE_LABEL      = ($cfg.jira.labels | Select-Object -First 1)
$PARENT_JIRA     = $cfg.jira.parent_jira
$SEARCH_LABELS   = if ($cfg.jira.search_labels) { $cfg.jira.search_labels -join ',' } else { $BASE_LABEL }
$SKIP_STATUSES_STR = ($cfg.jira.skip_statuses_for_duplicate_check) -join ','

# Repo list source of truth:
#   script-driven (default) → repos are defined inside fetch_alerts.sh
#   config-driven           → repos are listed under `services:` in the YAML
$CONFIG_SERVICES = if ($cfg.services -and @($cfg.services).Count -gt 0) { @($cfg.services) } else { @() }
$SCRIPT_DRIVEN   = $CONFIG_SERVICES.Count -eq 0

$FETCH_SCRIPT_UNIX = $FETCH_SCRIPT -replace '\\', '/'
$REPO_ROOT_UNIX    = $REPO_ROOT    -replace '\\', '/'

$modeLabel = if ($SCRIPT_DRIVEN) { "script-driven (fetch_alerts.sh)" } else { "config-driven ($($CONFIG_SERVICES.name -join ','))" }
Write-Host "Loaded: owner=$REPO_OWNER  jira=$JIRA_PROJECT  repos=$modeLabel  skip_statuses=$SKIP_STATUSES_STR  parent_jira=$PARENT_JIRA"
```

If this step fails → stop immediately.

---

## Step 1 — Spawn w1-fetcher (once, all repos)

Spawn **one** w1-fetcher. It runs `fetch_alerts.sh` a single time, which loops over every
repository (script-driven mode) under `$REPO_OWNER` and writes one consolidated CSV. The fetcher
returns the CSV path, the full scanned repo set, and the subset that actually has alerts.

Emit: `🔄 Step 1/2 — Spawning w1-fetcher for all repos under <$REPO_OWNER>...`

Invoke **@w1-fetcher** and pass:

```
CONFIG_PATH       = $CONFIG_PATH
REPO_ROOT         = $REPO_ROOT
GIT_BASH          = $GIT_BASH
GH_CMD            = $GH_CMD
PYTHON_CMD        = $PYTHON_CMD
FETCH_SCRIPT_UNIX = $FETCH_SCRIPT_UNIX
REPO_ROOT_UNIX    = $REPO_ROOT_UNIX
CSV_GLOB          = $CSV_GLOB
REPO_OWNER        = $REPO_OWNER
```

Parse `CSV_PATH`, `ALL_SERVICES`, `ALERT_SERVICES`, and `TOTAL_ALERT_COUNT` from the output. On
failure → STOP.

```powershell
$CSV_PATH           = "<CSV_PATH>"
$TOTAL_ALERT_COUNT  = <TOTAL_ALERT_COUNT>
$NONZERO_ALERT_SVCS = @("<ALERT_SERVICES>" -split ',' | Where-Object { $_ })
$SERVICE_NAMES      = $NONZERO_ALERT_SVCS -join ','
Write-Host "Services with alerts: $($NONZERO_ALERT_SVCS -join ', ')  |  total: $TOTAL_ALERT_COUNT"
```

Emit: `✅ Step 1/2 — w1-fetcher: <TOTAL_ALERT_COUNT> alerts across <N> repos → <CSV_PATH>`

If `TOTAL_ALERT_COUNT` is 0, there is nothing to create or update — report completion and STOP.
(Zero-alert services are left untouched; tickets are NEVER closed.)

---

## Step 2 — Spawn w1-jira-manager

Emit: `🔄 Step 2/2 — Spawning w1-jira-manager...`

Invoke **@w1-jira-manager** and pass:

```
CONFIG_PATH   = $CONFIG_PATH
CSV_PATH      = $CSV_PATH
SERVICE_NAMES = <SERVICE_NAMES>
SKIP_STATUSES = $SKIP_STATUSES_STR
PYTHON_CMD    = $PYTHON_CMD
JIRA_SCRIPT   = $JIRA_SCRIPT
JIRA_PROJECT  = $JIRA_PROJECT
BASE_LABEL    = $BASE_LABEL
CSV_GLOB      = $CSV_GLOB
PARENT_JIRA   = $PARENT_JIRA
SEARCH_LABELS = $SEARCH_LABELS
```

Parse ticket counts from output. On complete failure → STOP.

Emit: `✅ Step 2/2 — w1-jira-manager complete`

---

## Final Output

```
╔══════════════════════════════════════════════════════╗
║      WORKFLOW 1 — ALERT INGESTION COMPLETE           ║
╠══════════════════════════════════════════════════════╣
║  Services processed   : <N> (<comma-list>)           ║
║  Total alerts         : <N> (<SEVERITY_BREAKDOWN>)   ║
║  Jira tickets created : <N>  → [CONNECT-XX, ...]     ║
║  Jira tickets updated : <N>  → [CONNECT-XX, ...]     ║
║  Jira tickets skipped : <N>  (no new CVEs)           ║
╚══════════════════════════════════════════════════════╝
```

(There is deliberately NO "auto-closed" line — this workflow never closes tickets.)

## Rules
- Spawn sub-agents with `agent_type: "general-purpose"` — never use custom agent types
- Never proceed to the next sub-agent if the current one reports a failure
- Always pass `CONFIG_PATH`, `CSV_PATH`, and `SERVICE_NAMES` explicitly to downstream sub-agents
- Never ask the user for any config value — all values are loaded from the shared YAML config
- **NEVER close, transition, resolve, cancel, or move any ticket to Done — only create or update.**
