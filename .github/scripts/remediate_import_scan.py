#!/usr/bin/env python3
"""
remediate_import_scan.py — Scan source for package imports

Usage:
  python remediate_import_scan.py --source-root <path> --packages <json-file> --output <json-file>

Returns: JSON with import usage by package
"""

import argparse
import json
import sys
from pathlib import Path

def scan_for_imports(source_root, packages):
    """Scan Java source files for package imports"""
    source_path = Path(source_root)
    if not source_path.exists():
        return {}

    usage = {}
    for package in packages:
        # Convert Maven coords to Java package (simplified)
        # e.g., com.fasterxml.jackson.core:jackson-databind -> com.fasterxml.jackson
        if ":" in package:
            java_package = package.split(":")[0]
        else:
            java_package = package

        files_using = []
        # Search for import statements
        for java_file in source_path.rglob("*.java"):
            try:
                with open(java_file, 'r', encoding='utf-8') as f:
                    content = f.read()
                    if f"import {java_package}" in content or f"import static {java_package}" in content:
                        files_using.append(str(java_file))
            except Exception:
                pass  # Skip files that can't be read

        usage[package] = {
            "used": len(files_using) > 0,
            "files": files_using[:10]  # Limit to first 10
        }

    return usage

def main():
    parser = argparse.ArgumentParser(description="Scan source for package imports")
    parser.add_argument("--source-root", required=True, help="Source root directory")
    parser.add_argument("--packages", required=True, help="JSON file with package list")
    parser.add_argument("--output", required=True, help="Output JSON file")
    args = parser.parse_args()

    # Load packages
    with open(args.packages, 'r') as f:
        data = json.load(f)
        packages = data.get("packages", [])

    # Scan for imports
    usage = scan_for_imports(args.source_root, packages)

    result = {
        "status": "success",
        "usage": usage,
        "packages_scanned": len(packages),
        "packages_used": sum(1 for u in usage.values() if u["used"])
    }

    # Write output
    with open(args.output, 'w') as f:
        json.dump(result, f, indent=2)

    print(json.dumps({"status": "success", "output_file": args.output}))

if __name__ == "__main__":
    main()
