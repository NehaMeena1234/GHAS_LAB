#!/usr/bin/env python3
"""
Workflow 2 Config Loader
Reads ghas-w2-config.yml and outputs bash export statements for all variables.
Usage: eval "$(python3 load_w2_config.py path/to/ghas-w2-config.yml)"
"""
import yaml
import sys
import os

def shell_escape(value):
    """Escape value for bash export."""
    if value is None:
        return ""
    return str(value).replace('"', '\\"').replace('$', '\\$')

def main():
    if len(sys.argv) < 2:
        print("Usage: load_w2_config.py <config.yml>", file=sys.stderr)
        sys.exit(1)

    config_path = sys.argv[1]

    try:
        with open(config_path, 'r') as f:
            cfg = yaml.safe_load(f)
    except Exception as e:
        print(f"ERROR: Failed to load config: {e}", file=sys.stderr)
        sys.exit(1)

    # Environment
    env = cfg.get('environment', {})
    print(f'export REPO_OWNER="{shell_escape(env.get("repo_owner", ""))}"')
    print(f'export REPO_NAME="{shell_escape(env.get("repo_name", ""))}"')
    print(f'export SERVICE_NAME="{shell_escape(env.get("service_name", ""))}"')
    print(f'export REPO_ROOT="{shell_escape(env.get("repo_root", ""))}"')
    print(f'export BASE_BRANCH="{shell_escape(env.get("base_branch", "main"))}"')

    # Tools
    tools = cfg.get('tools', {})
    print(f'export GH_CMD="{shell_escape(tools.get("gh", "gh"))}"')
    print(f'export PYTHON_CMD="{shell_escape(tools.get("python", "python3"))}"')
    print(f'export MVN_CMD="{shell_escape(tools.get("maven", "mvn"))}"')

    # Jira
    jira = cfg.get('jira', {})
    print(f'export JIRA_PROJECT="{shell_escape(jira.get("project_key", ""))}"')
    print(f'export JIRA_SITE_URL="{shell_escape(jira.get("site_url", ""))}"')

    # Get first label as base label
    labels = jira.get('labels', [])
    base_label = labels[0] if labels else ""
    print(f'export BASE_LABEL="{shell_escape(base_label)}"')

    # Open status categories (join with comma)
    open_statuses = jira.get('open_status_categories', [])
    print(f'export OPEN_STATUSES="{shell_escape(", ".join(open_statuses))}"')

    # Transitions
    print(f'export TRANSITION_DONE="{shell_escape(jira.get("transition_done", "Done"))}"')
    print(f'export TRANSITION_REVIEW="{shell_escape(jira.get("transition_in_review", "In Review"))}"')

    # Scripts (convert to absolute paths)
    scripts = cfg.get('scripts', {})
    repo_root = env.get('repo_root', '')

    jira_script = scripts.get('jira_ticket_manager', '.github/scripts/jira_ticket_manager.py')
    jira_script_abs = os.path.join(repo_root, jira_script.replace('/', os.sep)) if repo_root else jira_script
    print(f'export JIRA_SCRIPT="{shell_escape(jira_script_abs)}"')

    # CSV
    csv_cfg = cfg.get('csv', {})
    csv_glob = csv_cfg.get('glob_pattern', 'github_alerts_*.csv')
    csv_glob_abs = os.path.join(repo_root, csv_glob) if repo_root else csv_glob
    print(f'export CSV_GLOB_PATH="{shell_escape(csv_glob_abs)}"')

    # Workflow2
    w2 = cfg.get('workflow2', {})
    print(f'export BUILD_TOOL="{shell_escape(w2.get("build_tool", "maven"))}"')
    print(f'export GRADLE_PATH="{shell_escape(w2.get("gradle_path", "./gradlew"))}"')
    print(f'export TEST_CMD="{shell_escape(w2.get("test_command") or "")}"')

    # Start command with auto-detect fallback
    start_cmd = w2.get('start_command')
    if not start_cmd:
        build_tool = w2.get('build_tool', 'maven')
        start_cmd = 'bootRun' if build_tool == 'gradle' else 'spring-boot:run'
    print(f'export START_CMD="{shell_escape(start_cmd)}"')

    # Manifest path (absolute)
    manifest = w2.get('manifest_path', 'pom.xml')
    manifest_abs = os.path.join(repo_root, manifest.replace('/', os.sep)) if repo_root else manifest
    print(f'export MANIFEST_PATH="{shell_escape(manifest_abs)}"')

    # Source root (absolute)
    source = w2.get('source_root', 'src/main/java')
    source_abs = os.path.join(repo_root, source.replace('/', os.sep)) if repo_root else source
    print(f'export SOURCE_ROOT="{shell_escape(source_abs)}"')

    # Smoke check
    print(f'export SMOKE_URL="{shell_escape(w2.get("smoke_check_url", ""))}"')
    print(f'export SMOKE_TIMEOUT="{shell_escape(w2.get("smoke_check_timeout_seconds", 60))}"')
    print(f'export HTTP_TIMEOUT="{shell_escape(w2.get("smoke_check_request_timeout_seconds", 15))}"')

    # Auto-approve flags
    print(f'export AUTO_MINOR="{shell_escape(str(w2.get("auto_approve_minor", False)).lower())}"')
    print(f'export AUTO_CRITICAL="{shell_escape(str(w2.get("auto_approve_critical", False)).lower())}"')

    # Pagination
    print(f'export PAGE_SIZE="{shell_escape(w2.get("dependabot_api_page_size", 100))}"')

    # Branch naming
    branch = cfg.get('branch', {})
    print(f'export BRANCH_BASE="{shell_escape(branch.get("base_branch", "main"))}"')
    print(f'export BRANCH_NAMING_SINGLE="{shell_escape(branch.get("naming_single", "{jira_id}-GHAS-{primary_package}"))}"')
    print(f'export BRANCH_NAMING_MULTI="{shell_escape(branch.get("naming_multi", "{jira_id}-GHAS-{primary_package}-and-{extra_count}-more"))}"')

    # Retry limits with defaults
    retry = cfg.get('retry_limits', {})
    print(f'export MAX_PLAN_REVISION="{shell_escape(retry.get("plan_revision_max", 3))}"')
    print(f'export MAX_BUILD_FAILURE="{shell_escape(retry.get("build_failure_max", 3))}"')
    print(f'export MAX_VERIFY_FIX="{shell_escape(retry.get("verify_fix_max", 3))}"')
    print(f'export MAX_REVIEW_FIX="{shell_escape(retry.get("review_fix_max", 3))}"')

    # Dependency groups as JSON
    import json
    dep_groups = cfg.get('dependency_groups', [])
    print(f'export DEP_GROUPS_JSON=\'{json.dumps(dep_groups)}\'')

if __name__ == '__main__':
    main()
