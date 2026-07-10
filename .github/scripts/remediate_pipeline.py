#!/usr/bin/env python3
"""
remediate_pipeline.py — Workflow 2 pipeline operations (env/branch/stage)

Subcommands:
  env --config <path> --jira-ticket <id>     Validate environment and resolve all config
  branch --config <path> --jira-ticket <id>  Create feature branch
  stage --config <path>                       Stage modified manifests for commit

Returns JSON to stdout for orchestrator consumption.
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path

# Import config loader from same directory
sys.path.insert(0, str(Path(__file__).parent))
from config_loader import load_config


def run_command(cmd, cwd=None, check=True):
    """Run shell command and return output"""
    result = subprocess.run(
        cmd,
        shell=True,
        cwd=cwd,
        capture_output=True,
        text=True
    )
    if check and result.returncode != 0:
        print(f"ERROR: Command failed: {cmd}", file=sys.stderr)
        print(result.stderr, file=sys.stderr)
        sys.exit(result.returncode)
    return result


def cmd_env(args):
    """Step 0: Validate environment and resolve config"""
    try:
        config = load_config(args.config)
    except Exception as e:
        print(f"ERROR: Failed to load config: {e}", file=sys.stderr)
        sys.exit(1)

    # Validate config using existing script
    if config.config_validator.exists():
        result = run_command(f"python {config.config_validator} {args.config}")
        if result.returncode != 0:
            print("ERROR: Config validation failed", file=sys.stderr)
            sys.exit(1)

    # Fetch Jira ticket details
    if config.jira_script.exists():
        result = run_command(f"python {config.jira_script} get --ticket {args.jira_ticket}")
        if result.returncode != 0:
            print(f"ERROR: Failed to fetch Jira ticket {args.jira_ticket}", file=sys.stderr)
            sys.exit(1)

        ticket_data = json.loads(result.stdout)
    else:
        ticket_data = {"key": args.jira_ticket, "status": "unknown"}

    # Return resolved config
    output = {
        "status": "success",
        "repo_root": str(config.repo_root),
        "repo_owner": config.repo_owner,
        "repo_name": config.repo_name,
        "service_name": config.service_name,
        "build_tool": config.build_tool,
        "manifest_path": str(config.manifest_path),
        "source_root": str(config.source_root),
        "base_branch": config.base_branch,
        "jira_ticket": args.jira_ticket,
        "jira_status": ticket_data.get("status", "unknown"),
        "jira_project": config.jira_project,
        "retry_limits": {
            "plan_revision_max": config.plan_revision_max,
            "build_failure_max": config.build_failure_max,
            "verify_fix_max": config.verify_fix_max,
            "review_fix_max": config.review_fix_max
        },
        "message": "Environment validated successfully"
    }

    print(json.dumps(output, indent=2))


def cmd_branch(args):
    """Step 2: Create feature branch"""
    try:
        config = load_config(args.config)
    except Exception as e:
        print(f"ERROR: Failed to load config: {e}", file=sys.stderr)
        sys.exit(1)

    # Check working tree is clean
    status = run_command("git status --porcelain")
    if status.stdout.strip():
        print("ERROR: Working tree is dirty. Commit or stash changes first.", file=sys.stderr)
        sys.exit(1)

    # Get current branch
    current_branch = run_command("git branch --show-current").stdout.strip()

    # Generate branch name (use generic for stub, planner will provide primary_package)
    branch_name = config.get_branch_name(args.jira_ticket, "dependency-upgrades")

    # Create or checkout branch
    result = run_command(f"git checkout -b {branch_name} 2>&1 || git checkout {branch_name}", check=False)

    output = {
        "status": "success",
        "branch_name": branch_name,
        "base_branch": config.base_branch,
        "current_branch": current_branch,
        "message": f"Feature branch created: {branch_name}"
    }

    print(json.dumps(output, indent=2))


def cmd_stage(args):
    """Step 8: Stage modified manifest files"""
    try:
        config = load_config(args.config)
    except Exception as e:
        print(f"ERROR: Failed to load config: {e}", file=sys.stderr)
        sys.exit(1)

    # Get manifest path from config
    manifest_file = config.manifest_path.name

    # Stage the manifest file
    result = run_command(f"git add {manifest_file}")

    # Get staged files
    staged = run_command("git diff --cached --name-only").stdout.strip().split('\n')
    staged = [f for f in staged if f]  # Filter empty strings

    output = {
        "status": "success",
        "staged_files": staged,
        "manifest": manifest_file,
        "message": f"Staged {len(staged)} file(s) for commit"
    }

    print(json.dumps(output, indent=2))


def cmd_cleanup(args):
    """Step 10: Cleanup - restore original branch"""
    try:
        config = load_config(args.config)
    except Exception as e:
        print(f"ERROR: Failed to load config: {e}", file=sys.stderr)
        sys.exit(1)

    # Get current branch
    current_branch = run_command("git branch --show-current").stdout.strip()

    # Switch back to base branch or specified branch
    target_branch = args.restore_to or config.base_branch

    result = run_command(f"git checkout {target_branch}")

    output = {
        "status": "success",
        "previous_branch": current_branch,
        "restored_to": target_branch,
        "message": f"Restored to branch: {target_branch}"
    }

    print(json.dumps(output, indent=2))


def main():
    parser = argparse.ArgumentParser(description="Workflow 2 pipeline operations")
    subparsers = parser.add_subparsers(dest="command", required=True)

    # env subcommand
    env_parser = subparsers.add_parser("env", help="Validate environment")
    env_parser.add_argument("--config", required=True, help="Path to ghas-w2-config.yml")
    env_parser.add_argument("--jira-ticket", required=True, help="Jira ticket ID")

    # branch subcommand
    branch_parser = subparsers.add_parser("branch", help="Create feature branch")
    branch_parser.add_argument("--config", required=True, help="Path to ghas-w2-config.yml")
    branch_parser.add_argument("--jira-ticket", required=True, help="Jira ticket ID")

    # stage subcommand
    stage_parser = subparsers.add_parser("stage", help="Stage manifest files")
    stage_parser.add_argument("--config", required=True, help="Path to ghas-w2-config.yml")

    # cleanup subcommand
    cleanup_parser = subparsers.add_parser("cleanup", help="Restore original branch after workflow")
    cleanup_parser.add_argument("--config", required=True, help="Path to ghas-w2-config.yml")
    cleanup_parser.add_argument("--restore-to", help="Branch to restore to (default: base_branch from config)")

    args = parser.parse_args()

    if args.command == "env":
        cmd_env(args)
    elif args.command == "branch":
        cmd_branch(args)
    elif args.command == "stage":
        cmd_stage(args)
    elif args.command == "cleanup":
        cmd_cleanup(args)


if __name__ == "__main__":
    main()

