#!/usr/bin/env python3
"""
enrich_csv.py — CSV Enrichment and Alert Breakdown

Reads the latest github_alerts_*.csv for a service and prints:
- Dependabot/Code Scanning/Secret Scanning alert counts
- Overdue alerts (nonCompliant = 1)
- Severity breakdown
- Individual alert details

Usage:
    python enrich_csv.py <CSV_GLOB> <SERVICE_NAME>
"""

import csv
import glob
import os
import sys


def main():
    if len(sys.argv) < 3:
        print("Usage: python enrich_csv.py <CSV_GLOB> <SERVICE_NAME>", file=sys.stderr)
        sys.exit(1)

    csv_glob = sys.argv[1]
    service_name = sys.argv[2]

    files = sorted(glob.glob(csv_glob), key=os.path.getmtime, reverse=True)
    if not files:
        print("[WARN] No github_alerts_*.csv found — skipping CSV enrichment")
        sys.exit(0)

    csv_path = files[0]
    print(f"[INFO] Reading CSV: {csv_path}")

    with open(csv_path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    service_rows = [r for r in rows if r.get("service", "").strip().lower() == service_name.lower()]
    dep_rows = [r for r in service_rows if r.get("type") == "dependabot"]
    cs_rows = [r for r in service_rows if r.get("type") == "code-scanning"]
    ss_rows = [r for r in service_rows if r.get("type") == "secret-scanning"]

    print(f"Dependabot rows : {len(dep_rows)}")
    print(f"Code Scanning   : {len(cs_rows)}")
    print(f"Secret Scanning : {len(ss_rows)}")

    overdue = [r for r in dep_rows if r.get("nonCompliant", "0") == "1"]
    print(f"Overdue (past SLA): {len(overdue)}")

    for r in dep_rows:
        print(f'  [{r["severity"].upper()}] {r["cve_id"]} | age={r["ageDays"]}d | due={r["due"]} | overdue={r["nonCompliant"]}')

    cs_counts = {}
    for r in cs_rows:
        sev = r.get("severity", "unknown").upper()
        cs_counts[sev] = cs_counts.get(sev, 0) + 1
    print(f"Code Scanning by severity: {cs_counts}")

    for r in cs_rows:
        print(f'  [{r["severity"].upper()}] {r["title"]} | {r["url"]}')

    print(f"Secret Scanning alerts: {len(ss_rows)}")
    for r in ss_rows:
        print(f'  {r["title"]} | {r["url"]}')


if __name__ == "__main__":
    main()
