#!/usr/bin/env python3
"""
remediate_manifest_patch.py — Deterministic manifest edits + verify

Usage:
  python remediate_manifest_patch.py --manifest <path> --changes <json-file>

Changes JSON format:
{
  "changes": [
    {"groupId": "org.apache.logging.log4j", "artifactId": "log4j-core", "oldVersion": "2.14.1", "newVersion": "2.24.3"},
    ...
  ]
}

Exit codes:
  0 - Success
  1 - General error
  3 - Pattern not found (manifest doesn't contain expected dependency)
"""

import argparse
import json
import re
import sys
from pathlib import Path

def patch_pom(manifest_path, changes):
    """Apply version changes to pom.xml"""
    with open(manifest_path, 'r', encoding='utf-8') as f:
        content = f.read()

    original_content = content
    applied = []
    not_found = []

    for change in changes:
        group_id = change["groupId"]
        artifact_id = change["artifactId"]
        old_version = change["oldVersion"]
        new_version = change["newVersion"]

        # Pattern to match dependency block
        pattern = (
            rf"(<dependency>\s*"
            rf"<groupId>{re.escape(group_id)}</groupId>\s*"
            rf"<artifactId>{re.escape(artifact_id)}</artifactId>\s*"
            rf"<version>){re.escape(old_version)}(</version>)"
        )

        if re.search(pattern, content, re.DOTALL):
            content = re.sub(pattern, rf"\g<1>{new_version}\g<2>", content, flags=re.DOTALL)
            applied.append(f"{group_id}:{artifact_id}")
        else:
            not_found.append(f"{group_id}:{artifact_id}")

    if not_found:
        print(f"ERROR: Pattern not found for: {', '.join(not_found)}", file=sys.stderr)
        sys.exit(3)

    # Write changes
    if content != original_content:
        with open(manifest_path, 'w', encoding='utf-8') as f:
            f.write(content)

    return applied

def main():
    parser = argparse.ArgumentParser(description="Patch manifest with dependency updates")
    parser.add_argument("--manifest", required=True, help="Path to pom.xml or build.gradle")
    parser.add_argument("--changes", required=True, help="JSON file with changes to apply")
    args = parser.parse_args()

    manifest_path = Path(args.manifest)
    if not manifest_path.exists():
        print(f"ERROR: Manifest not found: {manifest_path}", file=sys.stderr)
        sys.exit(1)

    # Load changes
    with open(args.changes, 'r') as f:
        data = json.load(f)
        changes = data.get("changes", [])

    # Apply patches
    applied = patch_pom(manifest_path, changes)

    result = {
        "status": "success",
        "manifest": str(manifest_path),
        "changes_applied": len(applied),
        "packages": applied
    }

    print(json.dumps(result, indent=2))

if __name__ == "__main__":
    main()
