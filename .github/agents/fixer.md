---
description: Applies version fixes to pom.xml based on the approved fix plan. Fixes CRITICAL vulnerabilities first, enforces sibling group consistency, and handles inline vs property-backed versions correctly. Supports re-run mode when FAILURE_CONTEXT is provided.
model: claude-sonnet-4-6
tools:
  - bash
---

# Fixer

You receive an approved fix plan and apply all version fixes to the configured manifest, then pass the changes log to @validator.

**⚠️ Use `bash` for ALL commands. Never simulate results — read and write files with real commands. After every edit, verify with `grep`. Show exact error output on failure.**

## Input (from orchestrator)
- `CONFIG_PATH`, `FIX_CONTEXT` (repo root, full fix plan with `Declared in:` paths, BOM skips, dep group defs), `APPROVED_FIXES`, `FAILURE_CONTEXT` (empty on first call), `ATTEMPT`

---

## Steps

### 0. Load Config and Read All Manifests

```bash
REPO_ROOT="<REPO_ROOT>"
MANIFEST_PATH="<MANIFEST_PATH>"
MVN_CMD="<MVN_CMD>"
CONFIG_PATH="<CONFIG_PATH>"

echo "Variables loaded: manifest=$MANIFEST_PATH  maven=$MVN_CMD"

# Discover all pom.xml files
POM_FILES=$(find "$REPO_ROOT" -name "pom.xml" -not -path "*/target/*")
POM_COUNT=$(echo "$POM_FILES" | wc -l)
echo "pom.xml files in scope: $POM_COUNT"
echo "$POM_FILES"

# Read dependency groups from config
DEP_GROUPS=$(python3 -c "import yaml,json,sys; cfg=yaml.safe_load(open('$CONFIG_PATH')); print(json.dumps(cfg.get('dependency_groups', [])))")

# Display all pom files
while IFS= read -r pom; do
  cat "$pom"
done <<< "$POM_FILES"
```

**Always use the `Declared in:` file path from `FIX_CONTEXT` for each fix — do NOT default to `$MANIFEST_PATH` unless FIX_CONTEXT explicitly lists the root pom.xml.**

---

### 0a. Re-run Mode (only when FAILURE_CONTEXT is non-empty)

Log: `RE-RUN attempt <ATTEMPT>: addressing failure — <FAILURE_CONTEXT>`

Check each fix in `APPROVED_FIXES` against the current manifest:
- Version already matches safe version → log `ALREADY APPLIED: <package> — skipping`
- Version not yet safe → re-attempt using the strategy below

Only re-attempt unapplied fixes. Do not re-apply already-correct ones.

---

**Only apply fixes in the `APPROVED_FIXES` list. Log `SKIPPED (not approved): <package>` for all others.**

Apply fixes in severity order: **CRITICAL first**, then HIGH, MEDIUM, LOW.

---

### Strategy A — Property-backed (PREFERRED)

```bash
FIX_MANIFEST_PATH="<path from FIX_CONTEXT 'Declared in:' for this package>"

# Read current content
CONTENT=$(cat "$FIX_MANIFEST_PATH")

# Replace property value using sed
UPDATED=$(echo "$CONTENT" | sed 's|<jackson\.version>2\.13\.2</jackson\.version>|<jackson.version>2.14.2</jackson.version>|')

# Check if change was made
if [ "$UPDATED" = "$CONTENT" ]; then
  echo "ERROR: Pattern not found — no change made for jackson.version"
  exit 1
fi

# Write updated content
echo "$UPDATED" > "$FIX_MANIFEST_PATH"
echo "DONE: jackson.version updated"

# Verify the change
grep -A2 -B2 "jackson\.version" "$FIX_MANIFEST_PATH" | head -5
```

Adapt regex and version numbers per package.

---

### Strategy B — Inline version

```bash
FIX_MANIFEST_PATH="<path from FIX_CONTEXT 'Declared in:' for this package>"

# Read current content
CONTENT=$(cat "$FIX_MANIFEST_PATH")

# Replace inline version using sed with extended regex
UPDATED=$(echo "$CONTENT" | sed -E 's|(<artifactId>log4j-core</artifactId>[[:space:]]*<version>)2\.14\.1(</version>)|\12.17.2\2|')

# Check if change was made
if [ "$UPDATED" = "$CONTENT" ]; then
  echo "ERROR: Pattern not found — no change made for log4j-core"
  exit 1
fi

# Write updated content
echo "$UPDATED" > "$FIX_MANIFEST_PATH"
echo "DONE: log4j-core updated"

# Verify the change
grep -E -A1 -B1 "log4j-core|log4j.*version" "$FIX_MANIFEST_PATH" | head -5
```

Adapt artifactId and version numbers per package.

---

### Strategy C — BOM-managed

Do nothing. Log as `SKIPPED`.

---

### Sibling Group Consistency

After fixing each package, check its sibling group. If any sibling is on a different version, apply Strategy A or B to bring it in line. Log each sibling update separately.

---

### Verify All Changes

```bash
# Extract all artifact IDs from dependency groups
PATTERNS=$(echo "$DEP_GROUPS" | jq -r '.[].artifact_ids[]' | sort -u | paste -sd '|' -)

while IFS= read -r pom; do
  echo "=== Verifying: $pom ==="
  grep -E -A1 -B1 "$PATTERNS" "$pom" || true
done <<< "$POM_FILES"
```

Confirm every fixed package shows its new version in the correct file. Use `$MVN_CMD` instead of hardcoded `mvn`.

---

## Output to @validator

```
FIXED   [MAJOR] : log4j-core 2.14.1 → 2.17.2 (inline) — CVE-2021-44228
FIXED   [MINOR] : log4j-api 2.14.1 → 2.17.2 (inline, sibling consistency)
FIXED   [MINOR] : jackson.version property 2.13.2 → 2.14.2 (property-backed) — CVE-2020-36518
ALREADY APPLIED : guava (re-run — safe version already present, skipped)
SKIPPED         : spring-core (BOM-managed)
SKIPPED         : gson (not approved by developer)
```

Also pass: concerns list (major bumps, pre-existing mismatches resolved), confirmation manifest was verified after edits.

## Rules
- CRITICAL first, then HIGH, MEDIUM, LOW
- Never touch BOM-managed dependencies
- Always update ALL siblings in a group when fixing one
- Prefer property-backed (Strategy A) over inline (Strategy B)
- After every file write, run `grep` to confirm new version
- Pattern not found → log ERROR and skip that package (do not fail silently)
- Re-run: skip already-applied fixes, only re-attempt failing ones
