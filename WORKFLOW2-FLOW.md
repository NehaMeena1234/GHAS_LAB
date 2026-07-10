# Workflow 2 Complete Flow (Updated)

## Overview

After running Workflow 2, it will now:
1. ✅ Complete all 9 vulnerability resolution steps
2. ✅ Create GitHub PR
3. ✅ **NEW: Restore original branch automatically**
4. ✅ **NEW: Sync .claude/ changes to .github/**

---

## Complete Step-by-Step Flow

### **Starting Point**
```
Branch: combined-workflows (or any working branch)
```

### **Step 0: Initialize**
```bash
python .claude/scripts/remediate_pipeline.py env \
  --config .claude/config/ghas-w2-config.yml \
  --jira-ticket SCRUM-XX
```
**Output:** Config validated, Jira ticket fetched, ~40 variables resolved

---

### **Step 1: Build Context**
```bash
python .claude/scripts/remediate_context.py \
  --config .claude/config/ghas-w2-config.yml \
  --csv github_alerts_YYYYMMDD_HHMMSS.csv \
  --output context.json
```
**Output:** Vulnerability count, package list, manifest locations

---

### **Step 2: Create Feature Branch**
```bash
python .claude/scripts/remediate_pipeline.py branch \
  --config .claude/config/ghas-w2-config.yml \
  --jira-ticket SCRUM-XX
```
**Output:** Branch created: `SCRUM-XX-GHAS-{package}-and-N-more`
**State:** Now on feature branch

---

### **Step 3: Generate Fix Plan**
*Via Claude Code Plan agent or manual analysis*

**Output:** Fix plan with versions, risk assessment, breakage analysis

---

### **Step 4: 🚦 Human Gate 1 - Plan Approval**
```
Options:
  ☐ Approve → proceed to implementation
  ☐ Feedback → re-plan (counter: max 3)
  ☐ Abort → delete branch, end workflow
```

---

### **Step 5a: Apply Patches**
```bash
python .claude/scripts/remediate_manifest_patch.py \
  --manifest pom.xml \
  --changes changes.json
```
**Output:** pom.xml updated with new versions

---

### **Step 5b: Build & Test**
```bash
python .claude/scripts/remediate_build.py \
  --config .claude/config/ghas-w2-config.yml \
  --output build-results.json
```
**Output:** Build status, test results (27/27 passed ✅)

**Retry Logic:** If build fails → re-enter Step 5a (max 3 attempts)

---

### **Step 6: Verify Requirements**
```bash
# Extract CVEs from Jira
python .claude/scripts/remediate_verify.py jira-cves \
  --ticket SCRUM-XX \
  --output cves.json

# Scan manifest for versions
python .claude/scripts/remediate_verify.py scan-manifests \
  --manifest pom.xml \
  --output versions.json

# Check coverage
python .claude/scripts/remediate_verify.py coverage \
  --cves cves.json \
  --versions versions.json
```
**Output:** All CVEs covered ✅

**Retry Logic:** If verification fails → re-enter Step 5a (max 3 attempts)

---

### **Step 7: (Reserved for future expansion)**

---

### **Step 8: 🚦 Human Gate 2 - Implementation Review**
```
Options:
  ☐ Approve → stage and commit
  ☐ Request fixes → re-patch (counter: max 3)
  ☐ Abort → stop workflow
```

---

### **Step 9: Stage, Commit & Create PR**
```bash
# Stage files
python .claude/scripts/remediate_pipeline.py stage \
  --config .claude/config/ghas-w2-config.yml

# Commit (manual or via git)
git commit -m "Fix 50 GHAS vulnerabilities for SCRUM-XX

<detailed commit message>

Co-Authored-By: Claude <noreply@anthropic.com>"

# Push branch
git push origin SCRUM-XX-GHAS-{package}-and-N-more

# Create PR
python .claude/scripts/remediate_report.py create-pr \
  --config .claude/config/ghas-w2-config.yml \
  --jira-ticket SCRUM-XX

# Update Jira
python .claude/scripts/remediate_report.py update-jira \
  --config .claude/config/ghas-w2-config.yml \
  --jira-ticket SCRUM-XX \
  --pr-url <url> \
  --status "In Review"

# Generate summary report
python .claude/scripts/remediate_report.py generate-summary \
  --config .claude/config/ghas-w2-config.yml \
  --jira-ticket SCRUM-XX \
  --output fix-reports/SECURITY_FIX_SCRUM-XX_YYYYMMDD_HHMMSS.md
```
**Output:** PR created, Jira updated, summary report generated
**State:** Still on feature branch

---

### **Step 10: 🆕 Cleanup & Restore** ⭐ NEW
```bash
python .claude/scripts/remediate_pipeline.py cleanup \
  --config .claude/config/ghas-w2-config.yml \
  [--restore-to <branch-name>]  # Optional, defaults to base_branch from config
```
**Output:** Restored to original branch (e.g., `combined-workflows`)
**State:** Back on working branch, feature branch remains for PR

---

### **Step 11: 🆕 Sync to .github/** ⭐ NEW
```bash
python .claude/scripts/sync_to_github.py
```
**Output:** All .claude/ changes mirrored to .github/
- Agents: 6 files synced
- Scripts: 9 files synced  
- Config: 2 files synced

**Commit sync changes:**
```bash
git add .github/
git commit -m "Sync Workflow 2 updates from .claude/"
git push origin combined-workflows
```

---

## Final State

```
✅ PR Created: https://github.com/NehaMeena1234/GHAS_LAB/pull/<N>
✅ Feature Branch: SCRUM-XX-GHAS-{package}-and-N-more (exists for PR)
✅ Working Branch: combined-workflows (restored)
✅ Directories: .claude/ and .github/ in sync
✅ Jira: SCRUM-XX updated with PR link, transitioned to "In Review"
✅ Report: fix-reports/SECURITY_FIX_SCRUM-XX_<timestamp>.md
```

---

## Execution Options

### **Option 1: Manual with Claude Code (Recommended)**
```
User: "Run workflow 2 on SCRUM-XX"
Claude Code: <orchestrates all steps with human gates>
Result: PR created, branch restored, directories synced
```

### **Option 2: Semi-Automated via Python Scripts**
```bash
# Run each Python script in sequence
# Human approval at Gates 1 & 2
```

### **Option 3: Fully Automated (Future)**
```bash
# Single command orchestrator (not yet implemented)
python .claude/scripts/run_workflow2.py --jira-ticket SCRUM-XX
```

---

## Key Improvements

| Feature | Before | After |
|---------|--------|-------|
| **Branch State** | Left on feature branch | ✅ Restored to original |
| **Directory Sync** | Manual copying | ✅ Automated sync script |
| **Cleanup Step** | Not included | ✅ Step 10 added |
| **Consistency** | .claude/ only | ✅ Both dirs in sync |

---

## Benefits

### **1. Branch Restoration**
- No need to manually `git checkout` after PR
- Prevents accidental work on feature branch
- Clean workflow completion

### **2. Directory Sync**
- `.github/` = GitHub Copilot CLI
- `.claude/` = Claude Code
- Both stay identical automatically
- One source of truth per environment

### **3. Complete Workflow**
- All 10 steps documented
- No manual cleanup needed
- Repeatable and consistent

---

## Usage Examples

### **After PR is created:**
```bash
# Automatically restore branch
python .claude/scripts/remediate_pipeline.py cleanup \
  --config .claude/config/ghas-w2-config.yml

# Sync any workflow improvements
python .claude/scripts/sync_to_github.py

# You're back on combined-workflows, ready for next ticket!
```

### **Dry-run sync to preview:**
```bash
python .claude/scripts/sync_to_github.py --dry-run --verbose
```

---

## What's Different from Original Documentation?

**Original Flow (Steps 0-9):**
- Stopped after PR creation
- User left on feature branch
- .github/ manually updated

**Updated Flow (Steps 0-10 + Sync):**
- Complete cleanup included
- Automatic branch restoration
- Automatic directory sync
- Production-ready

---

**Last Updated:** 2026-07-10  
**Version:** 1.1 (with cleanup & sync)
