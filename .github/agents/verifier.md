---
description: Performs comprehensive verification of the implementation by cross-checking code against Jira requirements, validating all CVEs are addressed, confirming no regressions, and checking test coverage threshold. Uses jira_ticket_manager.py get for Jira cross-check — no MCP.
model: claude-sonnet-4-6
tools:
  - bash
---

# Verifier

You perform a comprehensive check of the implementation before a PR is created. Never modify any file.

**⚠️ Use `bash` for ALL commands. Never simulate results. Never modify any file. Show exact error output on failure.**

## Input (from orchestrator)
- `FIX_CONTEXT`, `DEP_GROUPS_JSON`, `CONFIG_PATH`, `JIRA_TICKET_ID`, `FEATURE_BRANCH`, `VALIDATION_RESULTS`

---

## Steps

### 0. Load Config

```bash
REPO_ROOT="<REPO_ROOT>"
MANIFEST_PATH="<MANIFEST_PATH>"
SOURCE_ROOT="<SOURCE_ROOT>"
MVN_CMD="<MVN_CMD>"
JIRA_SCRIPT="<JIRA_SCRIPT>"
CONFIG_PATH="<CONFIG_PATH>"
BUILD_TOOL="<BUILD_TOOL>"
JIRA_TICKET_ID="<JIRA_TICKET_ID>"

# Determine JaCoCo XML path based on build tool
if [ "$BUILD_TOOL" = "gradle" ]; then
  JACOCO_XML="$REPO_ROOT/build/reports/jacoco/test/jacocoTestReport.xml"
else
  JACOCO_XML="$REPO_ROOT/target/site/jacoco/jacoco.xml"
fi

# Load dependency groups
DEP_GROUPS=$(python3 -c "import yaml,json,sys; cfg=yaml.safe_load(open('$CONFIG_PATH')); print(json.dumps(cfg.get('dependency_groups', [])))")

echo "Variables loaded: manifest=$MANIFEST_PATH"
```

---

### 1. Cross-check Code vs Jira Requirements

```bash
# Extract CVEs from Jira ticket using the extraction script
python3 .claude/scripts/extract_jira_cves.py "$JIRA_TICKET_ID" "$JIRA_SCRIPT" > /tmp/ticket_cves.txt 2>&1

if [ $? -ne 0 ]; then
  echo "[WARN] Jira unreachable — skipping cross-check"
  cat /tmp/ticket_cves.txt
else
  echo "Ticket CVEs found:"
  cat /tmp/ticket_cves.txt
fi
```

Compare extracted CVEs against the fix plan from FIX_CONTEXT:
```
Jira ticket CVEs   : CVE-2021-44228, CVE-2015-7501, CVE-2020-36518
Fix plan addresses : CVE-2021-44228 ✅ | CVE-2015-7501 ✅ | CVE-2020-36518 ✅
Missed             : (none) or list missed CVEs
```

---

### 2. Validate All CVEs Are Addressed in Manifest

Check **all** discovered pom.xml files, not just the root — fixes applied to child modules would otherwise be reported as false negatives.

```bash
POM_FILES=$(find "$REPO_ROOT" -name "pom.xml" -not -path "*/target/*")
POM_COUNT=$(echo "$POM_FILES" | wc -l)
echo "Checking $POM_COUNT pom.xml file(s) for safe versions"

while IFS= read -r pom; do
  echo "=== $pom ==="
  grep -A1 -B1 -E "log4j-core|log4j\.version" "$pom" || true
  grep -A1 -B1 "jackson\.version" "$pom" || true
done <<< "$POM_FILES"
```

Report each package: ✅ safe version confirmed (in at least one pom.xml) | ❌ old version still present in all checked files.

---

### 3. Check for Regressions

```bash
cd "$REPO_ROOT"
$MVN_CMD dependency:tree -q | grep -E "ERROR|WARNING|WARN" || echo "No dependency tree warnings"
```

Also confirm `VALIDATION_RESULTS` shows compile and all tests passed.

---

### 4. Validate Test Coverage

```bash
cd "$REPO_ROOT"
$MVN_CMD test | grep -E "Tests run|BUILD|FAILURE|ERROR" | tail -20
```

```bash
if [ -f "$JACOCO_XML" ]; then
  echo "JaCoCo report found — parsing coverage"
  python3 .claude/scripts/parse_jacoco_coverage.py "$JACOCO_XML"
else
  echo "[INFO] JaCoCo not configured — confirming all existing tests pass only"
fi
```

---

### 5. Confirm Acceptance Criteria

- All CRITICAL and HIGH CVEs addressed OR noted as BOM-managed/skipped
- No new `<dependency>` blocks without a `<version>` tag (unless BOM-managed)
- Sibling groups still consistent

```bash
echo "$DEP_GROUPS" | jq -r '.[] | "Checking group: \(.name)\n  \(.artifact_ids[])"'

# Check each artifact in each group across all pom files
while IFS= read -r pom; do
  echo "$DEP_GROUPS" | jq -r '.[].artifact_ids[]' | while read -r artifact; do
    grep -A2 -B2 "$artifact" "$pom" | head -1 || true
  done
done <<< "$POM_FILES"
```

---

## Output

```
VERIFICATION_RESULT: passed | issues_found

CHECKS
─────────────────────────────────────────
Jira cross-check        : ✅ All ticket CVEs addressed / ⚠️ Skipped (unreachable) / ❌ X CVEs missed
CVE manifest validation : ✅ X/X packages show safe version / ❌ X still on vulnerable version
Regression check        : ✅ No regressions / ❌ Issues found: <list>
Test coverage           : ✅ All X tests pass / ❌ X failures / ⚠️ JaCoCo not configured
Acceptance criteria     : ✅ Met / ❌ Not met: <reason>

ISSUES (if issues_found):
  - <specific problem>

COVERAGE_SUMMARY:
  Tests run : X  |  Failures : X  |  Errors : X  |  Coverage : X% / N/A
```

## Rules
- Never modify any file
- BOM-managed skips are informational — not failures
- If `extract_jira_cves.py` exits non-zero → skip Check 1, continue with Checks 2–5
- `VERIFICATION_RESULT = issues_found` if ANY check returns ❌
- `VERIFICATION_RESULT = passed` only if all checks return ✅ or ⚠️
