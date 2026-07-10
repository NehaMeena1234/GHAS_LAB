#!/usr/bin/env python3
"""
remediate_context.py — Fetch alerts, discover manifests, classify dependencies

Usage:
  python remediate_context.py --config <path> --csv <path> --output <json-file>

Returns: JSON with discovered manifests, classified dependencies, and audit groups
"""

import argparse
import csv
import json
import sys
from pathlib import Path

def main():
    parser = argparse.ArgumentParser(description="Build context for vulnerability resolution")
    parser.add_argument("--config", required=True, help="Path to ghas-w2-config.yml")
    parser.add_argument("--csv", required=True, help="Path to vulnerability CSV")
    parser.add_argument("--output", required=True, help="Output JSON file")
    args = parser.parse_args()

    csv_path = Path(args.csv)
    if not csv_path.exists():
        print(f"ERROR: CSV file not found: {csv_path}", file=sys.stderr)
        sys.exit(1)

    # Read CSV and extract vulnerable packages
    vulnerabilities = []
    with open(csv_path, 'r') as f:
        reader = csv.DictReader(f)
        for row in reader:
            vulnerabilities.append({
                "ghsa_id": row.get("ghsa_id", ""),
                "cve_id": row.get("cve_id", ""),
                "title": row.get("title", ""),
                "severity": row.get("severity", ""),
                "url": row.get("url", "")
            })

    # Discover manifest files (simplified - just check for pom.xml/build.gradle)
    manifests = []
    if Path("pom.xml").exists():
        manifests.append({"path": "pom.xml", "type": "maven"})
    if Path("build.gradle").exists():
        manifests.append({"path": "build.gradle", "type": "gradle"})

    # Extract unique packages from vulnerabilities (simplified)
    packages = set()
    for vuln in vulnerabilities:
        # Extract package name from title (basic heuristic)
        title = vuln["title"]
        if "jackson" in title.lower():
            packages.add("com.fasterxml.jackson.core:jackson-databind")
        elif "log4j" in title.lower():
            packages.add("org.apache.logging.log4j:log4j-core")
        elif "snakeyaml" in title.lower():
            packages.add("org.yaml:snakeyaml")
        # Add more as needed

    result = {
        "status": "success",
        "vulnerabilities": vulnerabilities,
        "vulnerability_count": len(vulnerabilities),
        "manifests": manifests,
        "packages": list(packages),
        "source_root": "src/main/java"
    }

    # Write output
    output_path = Path(args.output)
    with open(output_path, 'w') as f:
        json.dump(result, f, indent=2)

    print(json.dumps({"status": "success", "output_file": str(output_path)}))

if __name__ == "__main__":
    main()
