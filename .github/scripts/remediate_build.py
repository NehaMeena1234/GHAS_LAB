#!/usr/bin/env python3
"""
remediate_build.py — Build/test/smoke subprocess execution

Usage:
  python remediate_build.py --config <path> --output <json-file>

Returns: JSON with build/test/smoke results
"""

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

def run_command(cmd, cwd=None, timeout=600):
    """Run command and capture output"""
    try:
        result = subprocess.run(
            cmd,
            shell=True,
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=timeout
        )
        return {
            "success": result.returncode == 0,
            "returncode": result.returncode,
            "stdout": result.stdout,
            "stderr": result.stderr
        }
    except subprocess.TimeoutExpired:
        return {
            "success": False,
            "returncode": -1,
            "stdout": "",
            "stderr": f"Command timed out after {timeout}s"
        }

def main():
    parser = argparse.ArgumentParser(description="Run build, test, and smoke check")
    parser.add_argument("--config", required=True, help="Path to ghas-w2-config.yml")
    parser.add_argument("--output", required=True, help="Output JSON file")
    parser.add_argument("--skip-smoke", action="store_true", help="Skip smoke check")
    args = parser.parse_args()

    # TODO: Parse config to get build tool, test commands, etc.
    # For now, assume Maven
    build_tool = "maven"
    java_home = r"C:\Program Files\Java\jdk-17"

    results = {}

    # Set JAVA_HOME
    import os
    os.environ["JAVA_HOME"] = java_home

    # 1. Dependency tree
    print("Running dependency tree...", file=sys.stderr)
    results["dep_tree"] = run_command("mvn dependency:tree", timeout=120)

    # 2. Clean compile
    print("Running clean compile...", file=sys.stderr)
    results["compile"] = run_command("mvn clean compile -DskipTests", timeout=300)

    if not results["compile"]["success"]:
        # Build failed, don't run tests
        results["test"] = {"success": False, "skipped": True, "reason": "Compilation failed"}
        results["smoke"] = {"success": False, "skipped": True, "reason": "Compilation failed"}
    else:
        # 3. Tests
        print("Running tests...", file=sys.stderr)
        results["test"] = run_command("mvn test", timeout=300)

        # 4. Smoke check (optional)
        if not args.skip_smoke and results["test"]["success"]:
            print("Smoke check skipped (requires running application)", file=sys.stderr)
            results["smoke"] = {"success": True, "skipped": True, "reason": "Not implemented in stub"}
        else:
            results["smoke"] = {"success": False, "skipped": True, "reason": "Tests failed or --skip-smoke"}

    # Determine overall success
    overall_success = (
        results["compile"]["success"] and
        results["test"]["success"]
    )

    output = {
        "status": "success" if overall_success else "failure",
        "build_tool": build_tool,
        "results": results,
        "overall_success": overall_success
    }

    # Write output
    with open(args.output, 'w') as f:
        json.dump(output, f, indent=2)

    print(json.dumps({"status": "success", "output_file": args.output, "build_success": overall_success}))

    # Exit with build status
    sys.exit(0 if overall_success else 1)

if __name__ == "__main__":
    main()
