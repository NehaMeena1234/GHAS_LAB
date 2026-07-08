#!/usr/bin/env python3
"""
extract_jira_cves.py — Extract CVE IDs from Jira Ticket

Uses jira_ticket_manager.py to fetch ticket details and extract CVE/GHSA IDs
from the description.

Usage:
    python extract_jira_cves.py <JIRA_TICKET_ID> <JIRA_SCRIPT_PATH>

Outputs:
    One CVE/GHSA ID per line (uppercase, deduplicated)
"""

import json
import re
import subprocess
import sys


def main():
    if len(sys.argv) < 3:
        print("Usage: python extract_jira_cves.py <JIRA_TICKET_ID> <JIRA_SCRIPT_PATH>", file=sys.stderr)
        sys.exit(1)

    jira_ticket_id = sys.argv[1]
    jira_script = sys.argv[2]

    try:
        result = subprocess.run(
            ["python", jira_script, "get", "--ticket", jira_ticket_id],
            capture_output=True,
            text=True,
            check=True
        )
        ticket_detail = json.loads(result.stdout)
        desc_text = ticket_detail.get("description_text", "")
    except (subprocess.CalledProcessError, json.JSONDecodeError, KeyError) as e:
        print(f"[WARN] Jira unreachable or invalid response: {e}", file=sys.stderr)
        sys.exit(1)

    # Extract CVE and GHSA IDs
    cve_pattern = r"(CVE-\d{4}-\d+|GHSA-[a-z0-9]+-[a-z0-9]+-[a-z0-9]+)"
    matches = re.findall(cve_pattern, desc_text, re.IGNORECASE)
    cves = sorted(set(m.upper() for m in matches))

    for cve in cves:
        print(cve)


if __name__ == "__main__":
    main()
