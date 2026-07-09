# Workflow 2 Inconsistencies Report

**Analysis Date:** 2026-07-09  
**Branch:** combined-workflows  
**Status:** 7 inconsistencies found

---

## 🔴 Critical Inconsistencies (Must Fix)

### 1. **Build Tool Mismatch in Config** ⚠️ CRITICAL
**Location:** `.github/config/ghas-w2-config.yml`  
**Lines:** 90, 111

**Issue:**
```yaml
build_tool: gradle                # Says Gradle
manifest_path: build.gradle       # Says build.gradle
```

**Reality:**
- Project uses **Maven** (has `pom.xml`, no `build.gradle`)
- All workflow steps reference Maven commands

**Impact:**
- Workflow will fail immediately when trying to read `build.gradle`
- Validator will run wrong commands (`gradle test` instead of `mvn test`)

**Fix Required:**
```yaml
build_tool: maven                 # Change to maven
manifest_path: pom.xml            # Change to pom.xml
```

---

### 2. **CLAUDE.md Has Outdated Workflow Description** ⚠️ CRITICAL
**Location:** `CLAUDE.md`  
**Lines:** 272-294

**Issue:**
- Still describes the OLD 6-agent, 9-step workflow
- References deleted agents: `context-builder`, `verifier`
- Has old step numbering (Steps 0-9 instead of 0-6)
- Describes verification loop that no longer exists

**Current (Wrong):**
```
1. context-builder (Sub-Agent 1) — fetches open alerts...
...
6. verifier (Sub-Agent 5) — Jira cross-check...
7. Verification loop...
8. Human reviews implementation...
9. reporter (Sub-Agent 6)...
```

**Should Be:**
```
0. Initialize
1. Create feature branch
2. planner — fetches alerts, reads manifests, plans
3. User approval gate
4. fixer + validator loop
5. Human reviews implementation
6. reporter
```

**Impact:**
- Developers reading CLAUDE.md will be completely confused
- Instructions don't match actual workflow
- Will try to invoke deleted agents

**Fix Required:**
- Rewrite Workflow 2 section to match new 4-agent, 7-step workflow
- Remove references to context-builder and verifier
- Update step numbers and descriptions

---

### 3. **Init Script Has Wrong Step Count** ⚠️ MEDIUM
**Location:** `.github/scripts/init_w2_orchestrator.sh`  
**Line:** 20

**Issue:**
```bash
echo "🔄 [W2] Step 0/9 — Loading config: $CONFIG_PATH"
```

**Reality:**
- Workflow now has 7 steps (0-6), not 9

**Impact:**
- Progress indicators will be confusing
- User will think there are 9 steps when there are only 7

**Fix Required:**
```bash
echo "🔄 [W2] Step 0/6 — Loading config: $CONFIG_PATH"
```

---

## 🟡 Medium Inconsistencies (Should Fix)

### 4. **Orchestrator Sub-Step Numbering is Wrong**
**Location:** `.claude/agents/vuln-resolver-orchestrator.md`  
**Lines:** 169, 189

**Issue:**
```
## Step 4 — Implement + Validate Loop
### 5a — @fixer           ← WRONG: should be 4a
### 4b — @validator       ← WRONG: should be 4b but out of order
```

**Impact:**
- Confusing numbering (5a comes before 4b?)
- Substeps should be 4a, 4b, 4c (matching parent Step 4)

**Fix Required:**
```
## Step 4 — Implement + Validate Loop
### 4a — @fixer
### 4b — @validator
### 4c — Handle Failure
```

---

### 5. **Deleted Retry Counter Still Listed**
**Location:** `.claude/agents/vuln-resolver-orchestrator.md`  
**Line:** 31

**Issue:**
```
| Counter | Trigger | Escalation |
| VERIFY_FIX_ATTEMPTS | Verifier issues | "Manual code review required" |
```

**Reality:**
- `VERIFY_FIX_ATTEMPTS` counter was removed when verifier was deleted
- Orchestrator even notes this at line 235: "The old VERIFY_FIX_ATTEMPTS counter is no longer used"

**Impact:**
- Documentation says there are 4 counters when there are only 3
- Confuses developers about what counters exist

**Fix Required:**
- Remove `VERIFY_FIX_ATTEMPTS` from the retry counters table
- Update count from "Four counters" to "Three counters"

---

### 6. **Config Loader Exports Deleted Variables**
**Location:** `.github/scripts/load_w2_config.py`  
**Lines:** 106-107

**Issue:**
```python
print(f'export AUTO_MINOR="{...}"')
print(f'export AUTO_CRITICAL="{...}"')
```

**Reality:**
- `auto_approve_minor` and `auto_approve_critical` config flags were deleted
- `check_auto_approve.sh` script that used these was deleted
- These variables are never used by any agent

**Impact:**
- Exports unused environment variables
- Tries to read config keys that don't exist (will default to False)
- Unnecessary code

**Fix Required:**
- Remove lines 106-107 from `load_w2_config.py`
- Or keep with hardcoded `False` if needed for backward compatibility

---

## 🟢 Minor Inconsistencies (Nice to Fix)

### 7. **Table Formatting in Orchestrator**
**Location:** `.claude/agents/vuln-resolver-orchestrator.md`  
**Line:** 280

**Issue:**
Minor table formatting could be cleaner in the W2 Sub-agent reference section

**Impact:** None - purely cosmetic

---

## 📊 Summary

| Severity | Count | Status |
|----------|-------|--------|
| 🔴 Critical | 3 | **MUST FIX** |
| 🟡 Medium | 3 | **SHOULD FIX** |
| 🟢 Minor | 1 | **NICE TO FIX** |
| **Total** | **7** | |

---

## 🎯 Priority Fix Order

### Priority 1 (Critical - Blocks Workflow Execution):
1. **Fix config: Gradle → Maven** (Inconsistency #1)
   - Change `build_tool: maven`
   - Change `manifest_path: pom.xml`

### Priority 2 (Critical - Documentation Mismatch):
2. **Update CLAUDE.md** (Inconsistency #2)
   - Rewrite Workflow 2 section completely
   - Remove old agent references
   - Update to 7-step workflow

### Priority 3 (Medium - Confusing But Not Breaking):
3. **Fix init script step count** (Inconsistency #3)
   - Change "0/9" to "0/6"

4. **Fix orchestrator sub-step numbering** (Inconsistency #4)
   - Change 5a → 4a

5. **Remove VERIFY_FIX_ATTEMPTS from table** (Inconsistency #5)
   - Delete row from retry counters table

6. **Clean up load_w2_config.py** (Inconsistency #6)
   - Remove AUTO_MINOR/AUTO_CRITICAL exports

---

## ✅ What's Already Correct

- ✅ Agent files are synced between `.claude/` and `.github/`
- ✅ All agent model references are correct (Sonnet, Fable, Haiku)
- ✅ Step numbers in orchestrator main headers are correct (0-6)
- ✅ Scripts are properly deleted (check_auto_approve.sh gone)
- ✅ Config no longer has auto_approve flags
- ✅ Documentation files (WORKFLOW2_SCRIPTS_REFERENCE.md) are accurate

---

## 🔧 Recommended Actions

1. **Immediate:** Fix config build_tool (Inconsistency #1) - workflow won't run without this
2. **Before next run:** Update CLAUDE.md (Inconsistency #2) - prevents developer confusion
3. **Cleanup pass:** Fix remaining 4 inconsistencies in one commit

**Estimated time to fix all:** ~30 minutes

---

**Report generated by:** Claude Code Analysis  
**Next review:** After fixes applied
