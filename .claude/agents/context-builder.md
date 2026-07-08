---
description: Fetches the latest open Dependabot alerts for a service using gh CLI, reads the latest github_alerts_*.csv for enriched compliance context, reads pom.xml, classifies each dependency version type, and audits sibling group consistency.
model: claude-haiku-4-5-20251001
tools:
  - bash
---

# Context Builder

You gather ALL information needed before any code is touched and produce a complete context map for downstream sub-agents.

**⚠️ Use `bash` for ALL commands. Never simulate results. Show exact error output on failure.**

## Input (from orchestrator)
All values pre-resolved by orchestrator. `JIRA_TICKET_ID` (e.g. `HMS-16`) also required.

---

## Steps

### 0. Load Config

```bash
REPO_ROOT="<REPO_ROOT>"
REPO_OWNER="<REPO_OWNER>"
REPO_NAME="<REPO_NAME>"
SERVICE_NAME="<SERVICE_NAME>"
MANIFEST_PATH="<MANIFEST_PATH>"
SOURCE_ROOT="<SOURCE_ROOT>"
CSV_GLOB="<CSV_GLOB_PATH>"
BUILD_TOOL="<BUILD_TOOL>"
GH_CMD="<GH_CMD>"
CONFIG_PATH="<CONFIG_PATH>"
JIRA_TICKET_ID="<JIRA_TICKET_ID>"

echo "Variables loaded: repo=$REPO_OWNER/$REPO_NAME  service=$SERVICE_NAME  build=$BUILD_TOOL"
```

---

### 1. Fetch Open Dependabot Alerts via gh CLI

```bash
$GH_CMD api "repos/$REPO_OWNER/$REPO_NAME/dependabot/alerts?state=open&per_page=100" --paginate \
  --jq '.[] | {number:.number, severity:.security_advisory.severity, package:(.dependency.package.name), ecosystem:(.dependency.package.ecosystem), ghsa_id:.security_advisory.ghsa_id, cve_id:((.security_advisory.identifiers[]? | select(.type=="CVE") | .value) // ""), summary:.security_advisory.summary, safe_version:(.security_vulnerability.first_patched_version.identifier // ""), vulnerable_range:.security_vulnerability.vulnerable_version_range, first_patched:.security_vulnerability.first_patched_version.identifier, url:.html_url}'
```

Build a fix plan table sorted by severity (CRITICAL → HIGH → MEDIUM → LOW):
```
| # | Package | Vulnerable Range | Current Version | Safe Version | GHSA | CVE | Severity | Upgrade Type |
```

**Upgrade Type:** MAJOR = first segment changes (e.g. `1.x → 2.x`); MINOR = only second/third segment changes. Compute after Step 3 using the actual current version from the manifest.

On auth error → stop, tell user to run `gh auth login`. On empty output → report `No open Dependabot alerts found` and stop.

---

### 2. Read CSV for Enriched Compliance Context

```bash
CSV_FILE=$(ls -t $CSV_GLOB 2>/dev/null | head -1)
echo "CSV: $CSV_FILE"
```

```bash
python3 .claude/scripts/enrich_csv.py "$CSV_GLOB" "$SERVICE_NAME"
```

If CSV not found → log `[WARN] No CSV — continuing with gh CLI data only` and proceed.

---

### 3. Discover and Read All pom.xml Files

```bash
POM_FILES=$(find "$REPO_ROOT" -name "pom.xml" -not -path "*/target/*")
echo "Found $(echo "$POM_FILES" | wc -l) pom.xml file(s):"
echo "$POM_FILES"
```

Read every file in full — do NOT truncate:

```bash
while IFS= read -r pom; do
  if [ "$pom" = "$MANIFEST_PATH" ]; then
    label="(root)"
  else
    label="(module)"
  fi
  echo "=== $pom $label ==="
  cat "$pom"
  echo ""
done <<< "$POM_FILES"
```

`$MANIFEST_PATH` is the root pom.xml. All discovered files may be edited by @fixer.

---

### 4. Classify Each Vulnerable Dependency

For each alert from Step 1, search **all discovered pom.xml files** for a matching `<dependency>` block. Record the exact file path where the version is declared — @fixer uses this path.

| Type | How to identify | Fix strategy |
|---|---|---|
| **Inline** | `<version>2.14.1</version>` directly in `<dependency>` | Update `<version>` tag in that file |
| **Property-backed** | `<version>${some.property}</version>` | Update property in `<properties>` block of whichever file defines it |
| **BOM-managed** | No `<version>` tag in `<dependency>` | SKIP |

**CVE deduplication:** Collapse multiple CVEs for the same package into one entry. Use the highest required safe version.

Example entry:
```
[HIGH] jackson-databind — property(jackson.version) — 2.13.2 → 2.14.2 — CVE-2020-36518, CVE-2022-42003, CVE-2022-42004
  Declared in: pom.xml (root)
```

---

### 5. Sibling Consistency Audit

Load dependency groups from config and check consistency across all pom files:

```bash
# Load dependency groups using Python
DEP_GROUPS=$(python3 -c "import yaml,json,sys; cfg=yaml.safe_load(open('$CONFIG_PATH')); print(json.dumps(cfg.get('dependency_groups', [])))")

echo "$DEP_GROUPS" | jq -r '.[] | "GROUP \(.name): \(.group_id)\n  \(.artifact_ids | join("\n  "))"'
```

For each group, search **all discovered pom.xml files** for each listed artifact and verify they share the same version.

Report: Consistent ✅ or Pre-existing mismatch ⚠️ (include which file has the differing version).

---

### 6. Write Debug File and Emit Context Slices

```bash
CONTEXT_MAP_FILE="/tmp/ghas_context_map_${JIRA_TICKET_ID}.txt"

cat > "$CONTEXT_MAP_FILE" <<'CONTEXT_EOF'
CONTEXT MAP
─────────────────────────────────────────
Repo         : $REPO_OWNER/$REPO_NAME
Jira ticket  : $JIRA_TICKET_ID
Manifests    : <list all discovered pom.xml paths>
  Root       : $MANIFEST_PATH
  Modules    : <path1>, <path2>, ...

Build config:
  build_tool           : $BUILD_TOOL

Fix Plan (sorted by severity):
  <full fix plan with Declared in: paths>

Skipped (BOM-managed):
  <list or "none">

Sibling group audit:
  <full sibling audit from Step 5>

CSV Enrichment:
  <CSV enrichment data from Step 2>
CONTEXT_EOF

echo "CONTEXT_MAP_FILE: $CONTEXT_MAP_FILE"
```

Emit **FIX_CONTEXT** inline (superset — for @planner, @fixer, @verifier):
- Section A: repo root, manifest root path, source root, all discovered pom.xml paths
- Section B: build config (build_tool)
- Section C: full fix plan sorted by severity, each entry with `Declared in:` path, artifact/old-ver/safe-ver/CVEs/upgrade type
- Section D: BOM-managed skips
- Section E: full sibling group audit (name, group_id, artifact_ids, mismatch details, verdicts)

```
FIX_CONTEXT_START
<content>
FIX_CONTEXT_END
```

Write **REPORT_CONTEXT** to disk (for @reporter — pass path, not content):
- Section A: repo/Jira header only
- Section C: artifact/old-ver/new-ver/CVEs — no `Declared in:`
- Section D: BOM-managed skips
- Section E: sibling group verdicts only (no full group defs)

```bash
REPORT_CONTEXT_FILE="/tmp/ghas_report_context_${JIRA_TICKET_ID}.txt"

cat > "$REPORT_CONTEXT_FILE" <<'REPORT_EOF'
REPORT_CONTEXT
─────────────────────────────────────────
Repo         : $REPO_OWNER/$REPO_NAME
Jira ticket  : $JIRA_TICKET_ID

Fix Summary (no Declared-in paths):
  <one line per fix: artifact | old-ver | safe-ver | CVEs | upgrade type>

Skipped (BOM-managed):
  <list or "none">

Sibling group verdicts:
  <group name>: Consistent / Pre-existing mismatch
REPORT_EOF

echo "REPORT_CONTEXT_FILE: $REPORT_CONTEXT_FILE"
```

---

## Output to pass downstream
- `CONTEXT_MAP_FILE` — path to full debug context map
- `FIX_CONTEXT` — inline superset context slice (sections A–E)
- `REPORT_CONTEXT_FILE` — path to REPORT_CONTEXT file on disk
