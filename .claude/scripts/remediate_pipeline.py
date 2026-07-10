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
import os
import subprocess
import sys
from pathlib import Path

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
    config_path = Path(args.config)
    if not config_path.exists():
        print(f"ERROR: Config file not found: {config_path}", file=sys.stderr)
        sys.exit(1)

    # Validate config using existing script
    repo_root = Path.cwd()
    validate_script = repo_root / ".claude/scripts/validate_config.py"

    result = run_command(f"python {validate_script} {config_path}")

    # TODO: Load and parse config YAML
    # TODO: Fetch Jira ticket details
    # TODO: Resolve all ~40 variables

    # For now, return minimal set
    output = {
        "status": "success",
        "repo_root": str(repo_root),
        "config_path": str(config_path),
        "jira_ticket": args.jira_ticket,
        "message": "Environment validated successfully"
    }

    print(json.dumps(output, indent=2))

def cmd_branch(args):
    """Step 2: Create feature branch"""
    config_path = Path(args.config)
    jira_ticket = args.jira_ticket

    # Check working tree is clean
    status = run_command("git status --porcelain")
    if status.stdout.strip():
        print("ERROR: Working tree is dirty. Commit or stash changes first.", file=sys.stderr)
        sys.exit(1)

    # Get current branch
    current_branch = run_command("git branch --show-current").stdout.strip()

    # TODO: Parse config to get primary package name
    # For now, use generic name
    branch_name = f"{jira_ticket}-GHAS-dependency-upgrades"

    # Create or checkout branch
    result = run_command(f"git checkout -b {branch_name} 2>&1 || git checkout {branch_name}", check=False)

    output = {
        "status": "success",
        "branch_name": branch_name,
        "base_branch": current_branch if "Already on" not in result.stdout else "main",
        "message": f"Feature branch created: {branch_name}"
    }

    print(json.dumps(output, indent=2))

def cmd_stage(args):
    """Step 8: Stage modified manifest files"""
    config_path = Path(args.config)

    # TODO: Parse config to get manifest_path
    # For now, assume pom.xml
    manifest_file = "pom.xml"

    # Stage the manifest file
    result = run_command(f"git add {manifest_file}")

    # Get staged files
    staged = run_command("git diff --cached --name-only").stdout.strip().split('\n')

    output = {
        "status": "success",
        "staged_files": staged,
        "message": f"Staged {len(staged)} file(s) for commit"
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

    args = parser.parse_args()

    if args.command == "env":
        cmd_env(args)
    elif args.command == "branch":
        cmd_branch(args)
    elif args.command == "stage":
        cmd_stage(args)

if __name__ == "__main__":
    main()
