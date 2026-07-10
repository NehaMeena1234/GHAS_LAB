---
description: Fetches open Dependabot alerts, discovers manifests, classifies dependencies, and audits sibling-group consistency. Uses remediate_context.py for deterministic operations, light model judgment for version-type classification.
model: claude-haiku-4-5-20251001
tools:
  - bash
---

# Context Builder

You fetch vulnerability data, discover manifests, classify dependencies, and audit sibling-group consistency. This is **mostly deterministic** — fetch/discovery/CSV-enrich are fixed Python; only the version-type classification involves light judgment.

**⚠️ Use `bash` for ALL commands. Never simulate results — read real files. Use `remediate_context.py` for all deterministic operations.**

## Input (from orchestrator)
- `REPO_ROOT`, `REPO_OWNER`, `REPO_NAME`, `MANIFEST_PATH`, `BUILD_TOOL`, `JIRA_TICKET_ID`
- `GH_CMD`, `CONFIG_PATH`, `DEP_GROUPS_JSON`

---

## Steps

### 0. Load Config

```bash
REPO_ROOT="<REPO_ROOT>"
REPO_OWNER="<REPO_OWNER>"
REPO_NAME="<REPO_NAME>"
MANIFEST_PATH="<MANIFEST_PATH>"
BUILD_TOOL="<BUILD_TOOL>"
GH_CMD="<GH_CMD>"
CONFIG_PATH="<CONFIG_PATH>"
JIRA_TICKET_ID="<JIRA_TICKET_ID>"
DEP_GROUPS_JSON='<DEP_GROUPS_JSON>'

echo "Building fix context for $JIRA_TICKET_ID: $REPO_OWNER/$REPO_NAME ($BUILD_TOOL)"
```

---

### 1. Fetch Open Dependabot Alerts

**DETERMINISTIC** — Fixed API call via Python helper

```bash
cd "$REPO_ROOT"

python3 .claude/scripts/remediate_context.py fetch-alerts \
  --repo "$REPO_OWNER/$REPO_NAME" \
  --gh-cmd "$GH_CMD" \
  --output /tmp/dependabot-alerts.json

if [ $? -ne 0 ]; then
  echo "ERROR: Failed to fetch Dependabot alerts"
  exit 1
fi

ALERT_COUNT=$(jq 'length' /tmp/dependabot-alerts.json)
echo "Fetched $ALERT_COUNT open Dependabot alerts"

if [ "$ALERT_COUNT" -eq 0 ]; then
  echo "No open Dependabot alerts found — workflow can stop here"
  exit 0
fi

# Display alerts summary
jq -r '.[] | "- [\(.severity)] \(.package) \(.vulnerable_range) → \(.safe_version) (\(.ghsa_id))"' /tmp/dependabot-alerts.json
```

**Output:** JSON array of open alerts sorted by severity (CRITICAL → HIGH → MEDIUM → LOW)

On auth error → stop, tell user to run `gh auth login`.  
On empty output → report `No open Dependabot alerts found` and stop.

---

### 2. Enrich from Latest CSV (if available)

**DETERMINISTIC** — Python helper reads CSV, enriches alerts

```bash
cd "$REPO_ROOT"

# Find latest CSV file from W1
LATEST_CSV=$(find . -maxdepth 2 -name "gh-alerts-*.csv" -type f -printf '%T@ %p\n' 2>/dev/null | sort -nr | head -1 | cut -d' ' -f2-)

if [ -n "$LATEST_CSV" ]; then
  echo "Enriching alerts from CSV: $LATEST_CSV"
  
  python3 .claude/scripts/remediate_context.py enrich-csv \
    --alerts /tmp/dependabot-alerts.json \
    --csv "$LATEST_CSV" \
    --output /tmp/dependabot-alerts-enriched.json
  
  if [ $? -eq 0 ]; then
    mv /tmp/dependabot-alerts-enriched.json /tmp/dependabot-alerts.json
    echo "Alerts enriched with CSV data (nonCompliant, ageDays, Application)"
  else
    echo "⚠️  CSV enrichment failed — continuing with GitHub data only"
  fi
else
  echo "No CSV file found — skipping enrichment"
fi
```

---

### 3. Discover All Manifests

**DETERMINISTIC** — Python helper finds manifest files

```bash
cd "$REPO_ROOT"

python3 .claude/scripts/remediate_context.py discover-manifests \
  --repo-root "$REPO_ROOT" \
  --build-tool "$BUILD_TOOL" \
  --output /tmp/manifests.json

if [ $? -ne 0 ]; then
  echo "ERROR: Failed to discover manifests"
  exit 1
fi

MANIFEST_COUNT=$(jq 'length' /tmp/manifests.json)
echo "Discovered $MANIFEST_COUNT manifest file(s)"

# Display manifest paths
jq -r '.[] | "  - \(.path)"' /tmp/manifests.json
```

For Maven: finds all `pom.xml` files (excluding `*/target/*`)  
For Gradle: finds all `build.gradle` and `build.gradle.kts` files (excluding `*/build/*`)

---

### 4. Read and Parse Manifests

**DETERMINISTIC** — Python helper parses manifest content

```bash
cd "$REPO_ROOT"

python3 .claude/scripts/remediate_context.py parse-manifests \
  --manifests /tmp/manifests.json \
  --output /tmp/manifest-data.json

if [ $? -ne 0 ]; then
  echo "ERROR: Failed to parse manifests"
  exit 1
fi

echo "Parsed manifest data (properties, dependencies, BOM entries)"
```

Extracts:
- All `<properties>` entries
- All `<dependency>` declarations with versions
- All `<dependencyManagement>` BOM entries
- For Gradle: dependency declarations in `dependencies {}` blocks

---

### 5. Classify Dependencies

**LIGHT MODEL JUDGMENT** — For each vulnerable package from alerts, determine version type

For each alert, based on manifest analysis:

| Type | How to identify | Fix strategy |
|---|---|---|
| **Unused** | Not in any manifest | Note: likely transitive or demo |
| **BOM override** | Explicit version lower than BOM-managed version | **DELETE** explicit version → use safe BOM version |
| **Property-backed** | `<version>${property.name}</version>` | **UPDATE** property in `<properties>` |
| **Inline version** | `<version>2.14.1</version>` directly | **UPDATE** `<version>` tag |
| **BOM-managed** | No explicit version, managed by BOM | **SKIP** (already handled by BOM) |

```bash
# For each alert, determine classification
while IFS= read -r alert; do
  PACKAGE=$(echo "$alert" | jq -r '.package')
  ECOSYSTEM=$(echo "$alert" | jq -r '.ecosystem')
  
  # Check manifest-data.json for this package
  VERSION_TYPE=$(jq -r --arg pkg "$PACKAGE" \
    '.dependencies[] | select(.package == $pkg) | .version_type' \
    /tmp/manifest-data.json)
  
  if [ -z "$VERSION_TYPE" ]; then
    VERSION_TYPE="unused"
  fi
  
  echo "$PACKAGE: $VERSION_TYPE"
done < <(jq -c '.[]' /tmp/dependabot-alerts.json)
```

**Why this is light judgment:** The model reads the parsed structure and identifies patterns (property reference vs literal vs absent), but it's guided by fixed rules. The parsing itself is deterministic Python.

---

### 6. Audit Sibling Group Consistency

**DETERMINISTIC** — Python helper checks group versions

```bash
cd "$REPO_ROOT"

echo "$DEP_GROUPS_JSON" > /tmp/dep-groups.json

python3 .claude/scripts/remediate_context.py audit-groups \
  --manifests /tmp/manifest-data.json \
  --groups /tmp/dep-groups.json \
  --output /tmp/group-audit.json

if [ $? -ne 0 ]; then
  echo "ERROR: Failed to audit dependency groups"
  exit 1
fi

# Display audit results
jq -r '.[] | if .consistent then "✅ \(.group_name): consistent" else "⚠️  \(.group_name): mismatch — \(.details)" end' /tmp/group-audit.json
```

For each group in `DEP_GROUPS_JSON`, check that all `artifact_ids` share the same version across all manifests.

**Report:** 
- ✅ Consistent
- ⚠️ Pre-existing mismatch (include which artifact differs)

---

### 7. Build Final FIX_CONTEXT

Combine all data into one JSON structure:

```bash
python3 .claude/scripts/remediate_context.py build-context \
  --alerts /tmp/dependabot-alerts.json \
  --manifests /tmp/manifests.json \
  --manifest-data /tmp/manifest-data.json \
  --group-audit /tmp/group-audit.json \
  --output /tmp/fix-context.json

if [ $? -ne 0 ]; then
  echo "ERROR: Failed to build fix context"
  exit 1
fi

# Read final context
FIX_CONTEXT=$(cat /tmp/fix-context.json)
echo "Fix context built successfully"
```

---

## Output to orchestrator

```json
{
  "alerts": [
    {
      "number": 123,
      "severity": "critical",
      "package": "log4j-core",
      "ecosystem": "maven",
      "ghsa_id": "GHSA-...",
      "cve_id": "CVE-2021-44228",
      "vulnerable_range": ">= 2.0, < 2.17.0",
      "safe_version": "2.17.2",
      "url": "https://...",
      "version_type": "inline",
      "current_version": "2.14.1",
      "declared_in": "pom.xml"
    }
  ],
  "manifests": [
    {"path": "pom.xml", "type": "maven"}
  ],
  "group_audit": [
    {"group_name": "jackson", "consistent": false, "details": "jackson-databind@2.13.2, jackson-core@2.14.0"}
  ],
  "summary": {
    "total_alerts": 10,
    "critical": 2,
    "high": 3,
    "medium": 4,
    "low": 1,
    "unused": 1,
    "property_backed": 4,
    "inline": 3,
    "bom_managed": 1,
    "bom_override": 1
  }
}
```

Return the JSON as `FIX_CONTEXT`.

---

## Rules
- Never write to manifest files — read and classify only
- Use `remediate_context.py` for all fetch/parse/audit operations
- Classification is the only judgment step — use fixed rules where possible
- If an alert package isn't found in any manifest, mark as `unused`
- Always note pre-existing sibling group mismatches
- CVE deduplication: collapse multiple CVEs for the same package into one alert entry
- Exit early if ALERT_COUNT=0 (nothing to fix)
- Refactored: 296 → 204 lines (deterministic logic moved to Python)
