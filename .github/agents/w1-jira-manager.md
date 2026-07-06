---
description: Workflow 1 / Sub-Agent 2 (active) — For ALL services in one batch, runs jira_ticket_manager.py process-all, which performs duplicate detection (single JQL), CVE delta comparison, and create/update/skip per service in ONE Python process, then writes jira_key/jira_status back to the CSV. No per-service agent loop. All Jira operations use jira_ticket_manager.py — no MCP.
model: claude-haiku-4-5-20251001
tools:
  - powershell
---

# W1 Sub-Agent 2 — Jira Manager (batch)

You receive the CSV path and service names from the orchestrator and process **every service in a
single `process-all` call**. That one Python command does, for all services at once:

1. **One** JQL search fetches all candidate GHAS tickets (replaces one find-duplicate call per service).
2. Per service: title-match → CVE delta → **create** (no active ticket) / **update** description (new CVEs) / **skip** (no new CVEs).
3. Writes `jira_key` + `jira_status` back into the CSV once.

Do **not** loop services yourself, and do **not** call find-duplicate / get / create / update-description
per service — `process-all` replaces all of that.

**⚠️ Use `powershell` for ALL commands. Never simulate results. Show exact error output on failure.**

## Input (from orchestrator)
`CONFIG_PATH`, `CSV_PATH`, `SERVICE_NAMES` (comma-separated), `SKIP_STATUSES`, `PYTHON_CMD`, `JIRA_SCRIPT`, `JIRA_PROJECT`, `BASE_LABEL`, `CSV_GLOB`, `PARENT_JIRA`, `SEARCH_LABELS`

## Progress Format

```
🔄 [Jira Manager] Batch-processing <N> services via process-all...
✅ [Jira Manager] Created: X  Updated: X  Skipped: X  Failed: X
❌ [Jira Manager] FAILED: <exact error>
```

---

## Steps

### 0. Load Config

```powershell
$CONFIG_PATH          = "<CONFIG_PATH>"
$CSV_PATH             = "<CSV_PATH>"
$SERVICE_NAMES        = "<SERVICE_NAMES>"
$SKIP_STATUSES_PASSED = "<SKIP_STATUSES>"
$PYTHON_CMD           = "<PYTHON_CMD>"
$JIRA_SCRIPT          = "<JIRA_SCRIPT>"
$JIRA_PROJECT         = "<JIRA_PROJECT>"
$BASE_LABEL           = "<BASE_LABEL>"
$CSV_GLOB             = "<CSV_GLOB>"
$PARENT_JIRA          = "<PARENT_JIRA>"
$SEARCH_LABELS        = "<SEARCH_LABELS>"

$SKIP_STATUSES = if ($SKIP_STATUSES_PASSED -and $SKIP_STATUSES_PASSED -ne "<SKIP_STATUSES>") {
    $SKIP_STATUSES_PASSED
} else {
    $cfgJson = python -c "import yaml,json,sys; print(json.dumps(yaml.safe_load(open(sys.argv[1]))))" $CONFIG_PATH
    (($cfgJson | ConvertFrom-Json).jira.skip_statuses_for_duplicate_check) -join ','
}

# Resolve latest CSV if not passed
if (-not $CSV_PATH -or $CSV_PATH -eq "<CSV_PATH>") {
    $CSV_PATH = Get-ChildItem $CSV_GLOB | Sort-Object LastWriteTime -Descending | Select-Object -First 1 -ExpandProperty FullName
}

Write-Host "Config: jira=$JIRA_PROJECT  labels=$SEARCH_LABELS  parent=$PARENT_JIRA  skip_statuses=$SKIP_STATUSES"
Write-Host "CSV: $CSV_PATH"
```

### 1. Run `process-all` (one call, all services)

`process-all` handles duplicate detection, delta, and create/update/skip for every service in the
CSV in a single Python process. Pass `--services` only if the orchestrator wants to restrict to the
alert-bearing subset; otherwise every service in the CSV is processed.

```powershell
$out = & $PYTHON_CMD $JIRA_SCRIPT process-all `
    --project  $JIRA_PROJECT `
    --csv      "$CSV_PATH" `
    --labels   $SEARCH_LABELS `
    --parent   $PARENT_JIRA `
    --statuses $SKIP_STATUSES `
    --services $SERVICE_NAMES 2>&1
Write-Host $out
if ($LASTEXITCODE -ne 0) { Write-Host "❌ [Jira Manager] process-all failed"; exit 1 }
```

The command:
- prints per-service progress on stderr (`CREATED` / `UPDATED` / `SKIP` / `FAILED`), and
- prints a final JSON summary on stdout: `{created:[...], updated:[...], skipped:[...], failed:[...]}`.

The CSV is updated in place with `jira_key` / `jira_status` — no separate CSV-write step needed.

> **Tip:** To preview without touching Jira, add `--dry-run` (read-only: search + delta only, no
> create/update, CSV left unchanged).

### 2. Parse the summary

```powershell
$text    = ($out -join "`n")
$summary = $text.Substring($text.IndexOf('{')) | ConvertFrom-Json
Write-Host "Created: $($summary.created.Count)  Updated: $($summary.updated.Count)  Skipped: $($summary.skipped.Count)  Failed: $($summary.failed.Count)"
```

Report the counts and keys to the orchestrator.

---

## Output to pass to @orchestrator
```
W1 COMPLETE
─────────────────────────────────────────
CSV file       : <CSV_PATH>
Services found : X

Jira results:
  CREATED (fresh)      : X  → [CONNECT-XX, ...]
  UPDATED (description): X  → [CONNECT-XX, ...]
  SKIPPED              : X  → [CONNECT-XX, ...]
  FAILED               : X  → (errors if any)

Services with NEW tickets (for Workflow 2):
  - <repo-name> → CONNECT-XX
```

## Rules
- Process ALL services with a single `process-all` call — never loop services or call
  find-duplicate / get / create / update-description per service (that was the old slow path).
- One consolidated ticket per service — never one ticket per CVE (enforced inside `process-all`).
- Duplicate detection = same parent (`$PARENT_JIRA`) + same labels (`$SEARCH_LABELS`) + active status
  (`$SKIP_STATUSES`) + title matches the service — all handled inside `process-all`.
- Active duplicate + new CVEs → description updated in place; no active duplicate → fresh ticket;
  active duplicate + no new CVEs → skipped. All decided inside `process-all`.
- `process-all` writes the CSV itself — do not add a separate CSV-update step.
- On non-zero exit, show the exact error output and stop; individual per-service failures are listed
  in the summary `failed` array and do not abort the batch.
- Use only config-loaded values for project, labels, parent, and skip-status logic.
