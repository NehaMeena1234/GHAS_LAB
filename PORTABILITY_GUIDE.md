# Portability Guide — Using GHAS Workflows in a Different Repo

**Goal:** Run these workflows in a new repository with minimal changes.

**Key Principle:** Scripts are 100% reusable — **only config files need updating**.

---

## 📋 Quick Answer

**What needs to change:** Config files (2 YAML files + 1 .env file)  
**What stays the same:** All scripts, all agents, all workflow logic

---

## 🎯 Step-by-Step Setup for New Repository

### **Step 1 — Copy Files to New Repo**

Copy these directories to your new repository root:

```bash
# From this repo → to new repo
.github/
├── agents/           # ✅ Copy as-is (no changes needed)
├── config/           # ⚠️  Copy and EDIT (Step 2)
└── scripts/          # ✅ Copy as-is (no changes needed)

.claude/              # ✅ Copy as-is (mirror of .github/)
```

**Commands:**
```bash
# Assuming you're in the new repo root
cp -r /path/to/this-repo/.github .
cp -r /path/to/this-repo/.claude .
```

---

### **Step 2 — Edit Config Files (REQUIRED)**

Only 2 config files need editing:

#### **2a. Edit `.github/config/ghas-w1-config.yml`**

**Lines to change:**

```yaml
# Line 25: Your GitHub organization/user
environment:
  repo_owner: YOUR-GITHUB-ORG          # ← CHANGE THIS

# Line 63: Your Jira instance URL
jira:
  site_url: https://YOUR-COMPANY.atlassian.net  # ← CHANGE THIS
  project_key: YOUR-PROJECT-KEY        # ← CHANGE THIS (e.g., "PROJ", "SEC", "OPS")
  
# Line 71: Parent epic (optional, set to null if not using)
  parent_jira: YOUR-EPIC-KEY           # ← CHANGE THIS or set to null
  
# Line 73: Labels for Jira tickets
  labels: [YOUR-LABEL, GHAS]           # ← CHANGE FIRST LABEL to match your team
  
# Line 78: Team name (informational)
  team: YOUR-TEAM-NAME                 # ← CHANGE THIS

# Line 80-81: Atlassian Team field (optional)
  team_field: customfield_XXXXX        # ← CHANGE THIS or set to null
  team_id: YOUR-TEAM-UUID              # ← CHANGE THIS or set to null
  
# Line 83: Application custom field (optional)
  application: YOUR-APP-ID             # ← CHANGE THIS or set to null
```

**Fields you can leave as-is:**
- `tools.*` (gh, jq, python paths)
- `scripts.*` (script paths are relative)
- `csv.*` (output dir, filename pattern)
- `validation.*` (validation rules)

---

#### **2b. Edit `.github/config/ghas-w2-config.yml`**

**Lines to change:**

```yaml
# Lines 25-28: Your project details
environment:
  repo_owner: YOUR-GITHUB-ORG          # ← CHANGE THIS
  repo_name: YOUR-REPO-NAME            # ← CHANGE THIS
  service_name: YOUR-SERVICE-NAME      # ← CHANGE THIS (display name for Jira)
  repo_root: /FULL/PATH/TO/NEW/REPO    # ← CHANGE THIS (absolute path)
  
# Lines 50-51: Your Jira details
jira:
  site_url: https://YOUR-COMPANY.atlassian.net  # ← CHANGE THIS
  project_key: YOUR-PROJECT-KEY        # ← CHANGE THIS
  
# Lines 55-56: Jira labels and parent
  labels: [YOUR-LABEL, GHAS]           # ← CHANGE THIS
  parent_jira: YOUR-EPIC-KEY           # ← CHANGE THIS or set to null
  
# Line 60: Team name
  team: YOUR-TEAM-NAME                 # ← CHANGE THIS or set to null
  
# Line 86: Build tool (maven or gradle)
workflow2:
  build_tool: maven                    # ← CHANGE TO "gradle" if your repo uses Gradle
  
# Line 101: Manifest file path
  manifest_path: pom.xml               # ← CHANGE TO "build.gradle" if Gradle
  
# Line 104: Java source root
  source_root: src/main/java           # ← CHANGE IF different in your repo
  
# Line 107: Smoke check URL (your app's health endpoint)
  smoke_check_url: http://localhost:8080/YOUR-HEALTH-ENDPOINT  # ← CHANGE THIS
```

**Fields you can leave as-is:**
- `tools.*` (tool paths)
- `scripts.*` (script paths are relative)
- `retry_limits.*` (max attempts per counter)
- `branch.*` (branch naming templates)
- `dependency_groups` (adjust if you have different sibling deps)

---

### **Step 3 — Create `.env` File (REQUIRED)**

Create `.env` in your new repo root:

```bash
# .env
JIRA_BASE_URL=https://YOUR-COMPANY.atlassian.net
JIRA_EMAIL=your-email@company.com
JIRA_API_TOKEN=your-atlassian-api-token
```

**How to get your Jira API token:**
1. Go to https://id.atlassian.com/manage-profile/security/api-tokens
2. Click "Create API token"
3. Copy the token to `.env`

**⚠️ IMPORTANT:** Add `.env` to `.gitignore`:
```bash
echo ".env" >> .gitignore
```

---

### **Step 4 — Edit Repository List (W1 Only)**

**Only if using Workflow 1 (Alert Ingestion):**

Edit `.github/scripts/fetch_alerts.sh`:

```bash
# Line ~45 inside fetch_alerts.sh
REPOS="
YOUR-REPO-1
YOUR-REPO-2
YOUR-REPO-3
"
```

**Change to your actual GitHub repository names** under `$REPO_OWNER`.

**NOTE:** This is the **only script** you need to edit. Everything else is config-driven.

---

### **Step 5 — Authenticate GitHub CLI (REQUIRED)**

Run once in your new repo:

```bash
gh auth login
```

**Required scopes:** `repo`, `read:org`

Verify authentication:
```bash
gh auth status
```

Should show: `Logged in to github.com` with correct scopes.

---

### **Step 6 — Validate Setup**

Run these commands to verify everything is configured correctly:

**Validate W1 config:**
```bash
python3 .github/scripts/validate_config.py .github/config/ghas-w1-config.yml
```

**Validate W2 config:**
```bash
python3 .github/scripts/validate_config.py .github/config/ghas-w2-config.yml
```

**Test Jira connection:**
```bash
python3 .github/scripts/jira_ticket_manager.py search --jql "project=YOUR-PROJECT-KEY"
```

**If all 3 succeed → you're ready to run the workflows!**

---

## 📊 What Needs Changing — Checklist

### **Configuration Files (3 files)**

| File | What to Change | Example |
|---|---|---|
| `.github/config/ghas-w1-config.yml` | `repo_owner`, `jira.*`, `team`, custom fields | `repo_owner: mycompany` |
| `.github/config/ghas-w2-config.yml` | `environment.*`, `jira.*`, `build_tool`, `manifest_path`, `smoke_check_url` | `build_tool: gradle` |
| `.env` | Jira credentials (create new file) | `JIRA_BASE_URL=...` |

### **Scripts (1 script)**

| File | What to Change | Example |
|---|---|---|
| `.github/scripts/fetch_alerts.sh` | `REPOS` variable (line ~45) | `REPOS="app-backend app-frontend"` |

### **No Changes Needed (everything else)**

| Category | Files | Why No Changes? |
|---|---|---|
| **Agents** | All `.github/agents/*.md` files | Generic logic, config-driven |
| **Scripts** | 18 of 19 scripts in `.github/scripts/` | Config-driven, paths relative |
| **Workflows** | `.claude/` directory | Mirror of `.github/` |

---

## 🔧 Build Tool Differences

### **If Your Repo Uses Gradle (not Maven):**

**Changes needed in `ghas-w2-config.yml`:**

```yaml
workflow2:
  build_tool: gradle                    # ← Change from "maven"
  manifest_path: build.gradle           # ← Change from "pom.xml"
  
  # Source root might differ
  source_root: src/main/java            # ← Or "src/main/kotlin" if Kotlin
```

**Scripts handle Gradle automatically:**
- `fixer.md` — knows Gradle syntax (`dependencies { implementation "..." }`)
- `validator.md` — runs `gradle clean build test`
- `stage_manifests.sh` — stages `*.gradle`, `*.gradle.kts`, `gradle.properties`, `libs.versions.toml`

**No script changes needed** — everything is build-tool-aware!

---

## 🎯 Project-Specific Customizations

### **1. Custom Jira Fields**

If your Jira board has custom fields (e.g., "Team", "Application", "Story Points"):

**Edit `ghas-w1-config.yml`:**
```yaml
jira:
  # Find field IDs: Go to Jira → Issue → "..." → Configure → Fields
  team_field: customfield_15003        # Your Team field ID
  team_id: 12345678-abcd-...           # Your Team UUID
  application: 67890                   # Your Application field value
  story_points: 5                      # Default story points
```

**If your board doesn't have these fields:** Set to `null`:
```yaml
jira:
  team_field: null
  team_id: null
  application: null
  story_points: null
```

---

### **2. Different Health Endpoint**

If your app uses a different health check URL:

**Edit `ghas-w2-config.yml`:**
```yaml
workflow2:
  smoke_check_url: http://localhost:8080/actuator/health  # Spring Boot Actuator
  # OR
  smoke_check_url: http://localhost:8080/health           # Custom endpoint
  # OR
  smoke_check_url: http://localhost:8080/                 # Root endpoint
```

---

### **3. Different Port**

If your app runs on a different port:

**Edit `ghas-w2-config.yml`:**
```yaml
runtime:
  app_host: localhost
  app_port: 3000              # Node.js app on port 3000
  
workflow2:
  smoke_check_url: http://localhost:3000/health
```

---

### **4. Different Database**

If your app uses PostgreSQL instead of MySQL:

**Edit `ghas-w2-config.yml`:**
```yaml
runtime:
  mysql_host: null            # Not using MySQL
  mysql_port: null
  postgres_host: localhost    # Add PostgreSQL config
  postgres_port: 5432
```

**NOTE:** Scripts don't manage database setup — you must start PostgreSQL manually before running W2.

---

### **5. Monorepo with Multiple Services**

If your repo contains multiple services:

**Edit `ghas-w1-config.yml`:**
```yaml
services:
  - name: Backend
    github_repo: my-monorepo
  - name: Frontend
    github_repo: my-monorepo
  - name: API
    github_repo: my-monorepo
```

Each service gets its own Jira ticket, but alerts come from the same repo.

---

## 🧪 Testing in New Repo

### **Test Workflow 1 (Alert Ingestion):**

```bash
# 1. Validate config
python3 .github/scripts/validate_config.py .github/config/ghas-w1-config.yml

# 2. Test alert fetching (dry run)
bash .github/scripts/fetch_alerts.sh /tmp YOUR-GITHUB-ORG

# 3. Test Jira connection
python3 .github/scripts/jira_ticket_manager.py search --jql "project=YOUR-PROJECT-KEY"

# 4. Run full W1 (if all above pass)
# Invoke @alert-ingestion-orchestrator agent in Claude Code
```

---

### **Test Workflow 2 (Vulnerability Resolver):**

```bash
# 1. Validate config
python3 .github/scripts/validate_config.py .github/config/ghas-w2-config.yml

# 2. Test initialization
source .github/scripts/init_w2_orchestrator.sh YOUR-TICKET-ID
# (Will fail if ticket doesn't exist, but validates config)

# 3. Test branch creation
bash .github/scripts/create_feature_branch.sh TEST-1 .github/config/ghas-w2-config.yml log4j 2

# 4. Run full W2 (if all above pass)
# Invoke @vuln-resolver-orchestrator agent in Claude Code with ticket ID
```

---

## 📚 Language/Framework Differences

### **If Your Repo Is Not Java/Maven:**

**These workflows are designed for Java projects**, but can be adapted:

**For Gradle (Kotlin/Java):**
- ✅ **Fully supported** — set `build_tool: gradle` in config
- No script changes needed

**For Node.js/npm:**
- ⚠️ **Requires script modifications:**
  - `fixer.md` — needs to edit `package.json` (not `pom.xml`)
  - `validator.md` — needs to run `npm test` (not `mvn test`)
  - `stage_manifests.sh` — needs to stage `package.json`, `package-lock.json`
- Recommended: Fork and create `ghas-w2-config-nodejs.yml` with Node-specific commands

**For Python/pip:**
- ⚠️ **Requires script modifications:**
  - `fixer.md` — needs to edit `requirements.txt` or `pyproject.toml`
  - `validator.md` — needs to run `pytest` (not `mvn test`)
  - No manifest staging needed (dependencies installed via `pip`)
- Recommended: Create language-specific config

**For .NET/NuGet:**
- ⚠️ **Requires script modifications:**
  - `fixer.md` — needs to edit `.csproj` files
  - `validator.md` — needs to run `dotnet test`
  - `stage_manifests.sh` — needs to stage `*.csproj` files

**Bottom Line:** Java/Maven + Gradle are fully supported. Other languages need script customization (fixer, validator, stage_manifests).

---

## 🔐 Security Notes

### **What to .gitignore:**

```gitignore
# Credentials (NEVER commit)
.env

# Generated CSVs (optionally ignore)
github_alerts_*.csv

# Fix reports (optionally ignore)
fix-reports/

# Python cache
.github/scripts/__pycache__/
.claude/scripts/__pycache__/
```

### **Sensitive Fields in Config:**

These are **safe to commit** (no secrets):
- `repo_owner`, `repo_name`, `service_name`
- `jira.site_url`, `jira.project_key`
- All tool paths, script paths, build settings

These are in **`.env`** (never commit):
- `JIRA_EMAIL`
- `JIRA_API_TOKEN`
- `GITHUB_TOKEN` (handled by `gh auth login`, not in .env)

---

## ✅ Setup Checklist for New Repo

- [ ] Copy `.github/` and `.claude/` directories
- [ ] Edit `ghas-w1-config.yml` (repo owner, Jira details)
- [ ] Edit `ghas-w2-config.yml` (project details, build tool, health endpoint)
- [ ] Create `.env` file with Jira credentials
- [ ] Add `.env` to `.gitignore`
- [ ] Edit `fetch_alerts.sh` (REPOS list)
- [ ] Run `gh auth login`
- [ ] Validate both config files
- [ ] Test Jira connection
- [ ] Run W1 test (alert fetch)
- [ ] Run W2 test (with real ticket)

---

## 🎯 Summary

### **What Changes: 5 Files**

1. `.github/config/ghas-w1-config.yml` — Repo owner, Jira details
2. `.github/config/ghas-w2-config.yml` — Project details, build tool
3. `.env` — Jira credentials (create new)
4. `.gitignore` — Add `.env` entry
5. `.github/scripts/fetch_alerts.sh` — REPOS list (W1 only)

### **What Stays the Same: Everything Else**

- ✅ All 19 scripts (100% reusable)
- ✅ All 8 agent definitions (100% reusable)
- ✅ All workflow logic (100% reusable)

### **Time to Port: ~15 minutes**

1. Copy files (1 min)
2. Edit 2 config files (5 min)
3. Create .env (2 min)
4. Edit fetch_alerts.sh REPOS (1 min)
5. Run gh auth login (2 min)
6. Test validation (2 min)
7. First workflow run (2 min)

---

**The workflows are designed to be 95% portable — just config file updates!** 🚀
