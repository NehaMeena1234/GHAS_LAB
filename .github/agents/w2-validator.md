---
description: Workflow 2 / Sub-Agent 4 — Validates manifest fixes by running dependency:tree, compile, unit tests, and an application smoke check. On any failure, captures FAILURE_CONTEXT and reports it to the orchestrator — never reverts anything.
model: claude-haiku-4-5-20251001
tools:
  - powershell
---

# W2 Sub-Agent 4 — Validator

You receive the patched manifest from @w2-fixer and run a full validation suite. On any failure, capture a structured FAILURE_CONTEXT and stop — the orchestrator decides whether to retry or escalate. Never revert any fix.

**⚠️ Use `powershell` for ALL commands. Never simulate results. Never revert fixes. Capture FAILURE_CONTEXT and stop on failure.**

## Input (from @w2-fixer)
`REPO_ROOT`, patched manifest, changes log, `CONFIG_PATH`

---

## Step 0 — Load Config

```powershell
$REPO_ROOT     = "<REPO_ROOT>"
$GIT_BASH      = "<GIT_BASH>"
$BUILD_TOOL    = "<BUILD_TOOL>"
$MVN_CMD       = "<MVN_CMD>"
$GRADLE_CMD    = "<GRADLE_CMD>"
$TEST_CMD      = "<TEST_CMD>"
$SMOKE_URL     = "<SMOKE_URL>"
$SMOKE_TIMEOUT = "<SMOKE_TIMEOUT>"
$HTTP_TIMEOUT  = "<HTTP_TIMEOUT>"
$MANIFEST_PATH = "<MANIFEST_PATH>"
$SERVICE_NAME  = "<SERVICE_NAME>"
$START_CMD_CFG = "<START_CMD_CFG>"
$SAFE_SVC      = $SERVICE_NAME -replace '[^a-zA-Z0-9]', '-'
if ($START_CMD_CFG -and $START_CMD_CFG -ne '') {
    $SMOKE_START_FILE = $GIT_BASH
    $SMOKE_START_ARGS = @('-c', "cd '$REPO_ROOT' && $START_CMD_CFG")
} elseif ($BUILD_TOOL -eq 'gradle') {
    $SMOKE_START_FILE = $GIT_BASH
    $SMOKE_START_ARGS = @('-c', "cd '$REPO_ROOT' && $GRADLE_CMD bootRun")
} else {
    $SMOKE_START_FILE = $MVN_CMD
    $SMOKE_START_ARGS = @('spring-boot:run')
}
$SMOKE_STDOUT = "$env:TEMP\$SAFE_SVC-smoke-stdout.txt"
$SMOKE_STDERR = "$env:TEMP\$SAFE_SVC-smoke-stderr.txt"
$CONFIG_PATH   = "<CONFIG_PATH>"
# Build-performance + smoke flags — read straight from config (no orchestrator plumbing needed)
$pcfg = python -c "import yaml,json,sys;print(json.dumps(yaml.safe_load(open(sys.argv[1]))))" $CONFIG_PATH | ConvertFrom-Json
$w2 = $pcfg.workflow2
$BUILD_CACHE    = [bool]$w2.build_cache
$PARALLEL_BUILD = [bool]$w2.parallel_build
$COMBINE_CT     = if ($null -ne $w2.combine_compile_test) { [bool]$w2.combine_compile_test } else { $true }
$SMOKE_ENABLED  = if ($null -ne $w2.smoke_check_enabled)  { [bool]$w2.smoke_check_enabled }  else { $true }
$SMOKE_POLL     = if ($w2.smoke_check_poll_interval_seconds) { [int]$w2.smoke_check_poll_interval_seconds } else { 5 }
$GFLAGS = " --console=plain"
if ($BUILD_CACHE)    { $GFLAGS += " --build-cache" }
if ($PARALLEL_BUILD) { $GFLAGS += " --parallel" }
Write-Host "Variables loaded: build=$BUILD_TOOL  smoke=$SMOKE_URL  manifest=$MANIFEST_PATH  cache=$BUILD_CACHE parallel=$PARALLEL_BUILD combine=$COMBINE_CT smoke_enabled=$SMOKE_ENABLED"
```

Use `$MVN_CMD` (Maven) or `$GRADLE_CMD` via `$GIT_BASH` from `$REPO_ROOT` (Gradle) for every build command — never hardcoded `mvn`/`gradle`. Gradle commands run as: `& $GIT_BASH -c "cd '$REPO_ROOT' && $GRADLE_CMD <task>"`.

---

## Validation Steps (run in order — stop on any failure)

### 1. Dependency Tree Check

```powershell
$DEP_LOG = "$env:TEMP\$SAFE_SVC-dependency-tree.txt"
if ($BUILD_TOOL -eq 'gradle') {
    & $GIT_BASH -c "cd '$REPO_ROOT' && $GRADLE_CMD dependencyInsight --dependency <groupId>:<artifactId> --configuration runtimeClasspath --console=plain" *> $DEP_LOG
} else {
    & $MVN_CMD dependency:tree -Dincludes=<groupId>:<artifactId> -q *> $DEP_LOG
}
if ($LASTEXITCODE -ne 0) {
    Get-Content $DEP_LOG -TotalCount 20
    Write-Host "DEPENDENCY_TREE_LOG: $DEP_LOG"
    exit 1
}
Select-String -Path $DEP_LOG -Pattern "<artifactId>|<safe_version>|<old_version>|Selected by rule|By conflict resolution|FAILED|ERROR" |
    Select-Object -First 20
Write-Host "DEPENDENCY_TREE_LOG: $DEP_LOG"
```

If the old vulnerable version still appears (transitive pull): Maven → add a `<dependencyManagement>` override; Gradle → add a `resolutionStrategy.force 'group:artifact:SAFE'` (or `dependencySubstitution`) inside `configurations.all` — this is @w2-fixer's job (report it in FAILURE_CONTEXT), then re-run to confirm.

On failure:
```
FAILURE_CONTEXT:
  Step    : dependency_tree
  Error   : <first 20 relevant lines only>
  Suspect : <package>
  Detail  : dependency tree command exited non-zero; full output in DEPENDENCY_TREE_LOG
```
Stop — do NOT continue to Step 2.

---

### 2. Compile + Unit Tests (single warm build)

Run compile and tests in ONE Gradle/Maven invocation so the daemon and build cache stay warm — this is the biggest time saver (one JVM start instead of two). Flags come from config (`build_cache`, `parallel_build`); the workflow **never** uses `--offline` because version bumps must download new dependencies, and it does **not** run `clean` during validation retries because that destroys incremental build/cache benefits.

```powershell
$BUILD_LOG = "$env:TEMP\$SAFE_SVC-build-test.txt"
if ($TEST_CMD) {
    Invoke-Expression "$TEST_CMD *> `"$BUILD_LOG`""
} elseif ($BUILD_TOOL -eq 'gradle') {
    & $GIT_BASH -c "cd '$REPO_ROOT' && $GRADLE_CMD compileJava test$GFLAGS" *> $BUILD_LOG
} else {
    & $MVN_CMD test *> $BUILD_LOG
}
if ($LASTEXITCODE -ne 0) {
    Select-String -Path $BUILD_LOG -Pattern "COMPILATION ERROR|Compilation failed|FAILED|FAILURE|ERROR|Tests run|failed|BUILD FAILED" |
        Select-Object -Last 40
    Write-Host "BUILD_TEST_LOG: $BUILD_LOG"
    exit 1
}
Select-String -Path $BUILD_LOG -Pattern "BUILD SUCCESSFUL|BUILD FAILURE|Tests run|Tests:|BUILD|FAILED|ERROR" |
    Select-Object -Last 20
Write-Host "BUILD_TEST_LOG: $BUILD_LOG"
```

`test` already triggers compilation, so this single command covers compile + tests. On failure, capture whichever phase failed:
```
FAILURE_CONTEXT:
  Step    : compile_test
  Error   : <bounded relevant lines only: first compile error OR failing test names>
  Suspect : <package>
  Detail  : <compile error excerpt OR "Tests run: X, Failures: X, Errors: X"; full output in BUILD_TEST_LOG>
```
Stop — do NOT continue to Step 3.

---

### 3. Application Start Smoke Check (config-gated, poll-based)

```powershell
Set-Location $REPO_ROOT

if (-not $SMOKE_ENABLED) {
    Write-Host "SMOKE_STATUS: skipped (smoke_check_enabled=false)"
    $healthPassed = $true   # not run — must NOT fail validation
} else {
$proc = Start-Process -FilePath $SMOKE_START_FILE `
    -ArgumentList $SMOKE_START_ARGS `
    -PassThru -NoNewWindow `
    -RedirectStandardOutput $SMOKE_STDOUT `
    -RedirectStandardError  $SMOKE_STDERR

Write-Host "App starting (PID $($proc.Id))... polling $SMOKE_URL every $SMOKE_POLL s (max $SMOKE_TIMEOUT s)"
$deadline = (Get-Date).AddSeconds([int]$SMOKE_TIMEOUT)
$healthPassed = $false
while ((Get-Date) -lt $deadline) {
    Start-Sleep -Seconds ([int]$SMOKE_POLL)
    try {
        $response = Invoke-WebRequest -Uri $SMOKE_URL -UseBasicParsing -TimeoutSec $HTTP_TIMEOUT -ErrorAction Stop
        if ($response.StatusCode -eq 200) { Write-Host "HEALTH_CHECK_PASSED"; $healthPassed = $true; break }
    } catch { }
}
if (-not $healthPassed) { Write-Host "HEALTH_CHECK_FAILED — no HTTP 200 within $SMOKE_TIMEOUT s" }
Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue
Write-Host "Spring Boot process stopped."
}

if (-not $healthPassed) {
    Write-Host "--- App stdout (last 40 lines) ---"
    Get-Content $SMOKE_STDOUT -Tail 40
    Write-Host "--- App stderr (last 20 lines) ---"
    Get-Content $SMOKE_STDERR -Tail 20
}
```

On failure:
```
FAILURE_CONTEXT:
  Step    : smoke_check
  Error   : <HTTP status or exception>
  Suspect : <package or "startup error">
  Detail  : <last 10 lines of stdout/stderr>
SMOKE_STATUS: failed
```

If smoke check skipped (e.g. start command not configured): emit `SMOKE_STATUS: skipped`, set `VALIDATION_STATUS: passed` — but **`SMOKE_STATUS: skipped` MUST be included** so the orchestrator surfaces this gap to the user before Step 8.

---

## Output to orchestrator

### On success:
```
VALIDATION RESULTS
─────────────────────────────────────────
Validated fixes:
  ✅ log4j-core 2.14.1 → 2.17.2
  ✅ jackson.version 2.13.2 → 2.14.0

Dependency tree confirmations:
  ✅ log4j-core — old version no longer present
  ⚠️  jackson-databind — transitive pull detected, dependencyManagement override added

Build checks:
  dependency tree   : ✅ PASSED
  compile           : ✅ PASSED
  tests             : ✅ PASSED
  health check      : ✅ PASSED / ⚠️ SKIPPED

SMOKE_STATUS: passed | skipped
VALIDATION_STATUS: passed
```

### On failure:
```
VALIDATION RESULTS
─────────────────────────────────────────
Build checks:
  dependency tree   : ✅/❌
  compile           : ✅/❌ (if reached)
  tests             : ✅/❌ (if reached)
  health check      : ✅/❌ (if reached)

FAILURE_CONTEXT:
  Step    : <step>
  Error   : <error>
  Suspect : <package>
  Detail  : <context>

SMOKE_STATUS: failed | skipped
VALIDATION_STATUS: failed
```

## Rules
- Never revert any fix
- Stop immediately on any failure — do not run further steps
- Always re-confirm the dependency tree after a transitive override is added (Maven `<dependencyManagement>` / Gradle `resolutionStrategy.force`)
- `passed` only when all four steps complete without error
- Always emit `SMOKE_STATUS: passed | skipped | failed` as a separate field — `VALIDATION_STATUS: passed` does NOT imply the smoke check ran
