#!/usr/bin/env python3
"""
generate_workflow_report.py — Workflow 2 Report Generator

Generates a comprehensive end-to-end report from structured input data.

Usage:
    python generate_workflow_report.py <INPUT_JSON> <OUTPUT_MD>

Input JSON structure:
{
  "service_name": "HMS",
  "repo_owner": "tanishq-sh17",
  "repo_name": "HMS",
  "jira_ticket_id": "HMS-16",
  "feature_branch": "HMS-16-GHAS-log4j",
  "pr_url": "https://github.com/...",
  "run_date": "2026-07-08",
  "context": {
    "inline_count": 2,
    "property_count": 3,
    "bom_count": 1,
    "sibling_audit": "Consistent ✅"
  },
  "fixes_applied": [...],
  "fixes_skipped_bom": [...],
  "fixes_skipped_unapproved": [...],
  "validation_results": {...},
  "verification_result": "passed",
  "coverage_summary": "Tests run: 45 | Failures: 0 | Errors: 0 | Coverage: 78.5%"
}
"""

import json
import sys
from datetime import datetime


def main():
    if len(sys.argv) < 3:
        print("Usage: python generate_workflow_report.py <INPUT_JSON> <OUTPUT_MD>", file=sys.stderr)
        sys.exit(1)

    input_json = sys.argv[1]
    output_md = sys.argv[2]

    try:
        with open(input_json, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError) as e:
        print(f"[ERROR] Failed to read input JSON: {e}", file=sys.stderr)
        sys.exit(1)

    # Extract data
    service_name = data.get("service_name", "N/A")
    repo_owner = data.get("repo_owner", "N/A")
    repo_name = data.get("repo_name", "N/A")
    jira_ticket_id = data.get("jira_ticket_id", "N/A")
    feature_branch = data.get("feature_branch", "N/A")
    pr_url = data.get("pr_url", "N/A")
    run_date = data.get("run_date", datetime.utcnow().strftime("%Y-%m-%d"))

    context = data.get("context", {})
    fixes_applied = data.get("fixes_applied", [])
    fixes_skipped_bom = data.get("fixes_skipped_bom", [])
    fixes_skipped_unapproved = data.get("fixes_skipped_unapproved", [])
    validation_results = data.get("validation_results", {})
    verification_result = data.get("verification_result", "unknown")
    coverage_summary = data.get("coverage_summary", "N/A")

    # Build report
    report_lines = [
        "╔══════════════════════════════════════════════════════════════════╗",
        "║          WORKFLOW 2 — END-TO-END REPORT                         ║",
        "╠══════════════════════════════════════════════════════════════════╣",
        f"║  Service       : {service_name:<48} ║",
        f"║  Repo          : {repo_owner}/{repo_name:<44} ║",
        f"║  Jira Ticket   : {jira_ticket_id:<48} ║",
        f"║  Feature Branch: {feature_branch:<48} ║",
        f"║  Pull Request  : {pr_url:<48} ║",
        f"║  Run date      : {run_date:<48} ║",
        "╚══════════════════════════════════════════════════════════════════╝",
        "",
        "────────────────────────────────────────────────────────────────────",
        "📋 CONTEXT (context-builder)",
        "────────────────────────────────────────────────────────────────────",
        f"Dependency classifications:",
        f"  Inline / Property-backed / BOM-managed (skipped) : {context.get('inline_count', 0)} / {context.get('property_count', 0)} / {context.get('bom_count', 0)}",
        "",
        f"Sibling group audit:",
        f"  {context.get('sibling_audit', 'N/A')}",
        "",
        "────────────────────────────────────────────────────────────────────",
        "🔧 FIXES APPLIED (fixer)",
        "────────────────────────────────────────────────────────────────────",
        "| Package | CVE | Severity | Upgrade | Before | After | Fix Type |",
        "|---------|-----|----------|---------|--------|-------|----------|",
    ]

    for fix in fixes_applied:
        report_lines.append(f"| {fix.get('package', '')} | {fix.get('cve', '')} | {fix.get('severity', '')} | {fix.get('upgrade', '')} | {fix.get('before', '')} | {fix.get('after', '')} | {fix.get('fix_type', '')} |")

    report_lines.extend([
        "",
        f"Skipped — BOM-managed: {', '.join(fixes_skipped_bom) if fixes_skipped_bom else 'none'}",
        "",
        "────────────────────────────────────────────────────────────────────",
        "🧪 VALIDATION (validator)",
        "────────────────────────────────────────────────────────────────────",
        "| Check           | Result |",
        "|-----------------|--------|",
        f"| dependency:tree | {validation_results.get('dependency_tree', '❌')} |",
        f"| compile         | {validation_results.get('compile', '❌')} |",
        f"| test            | {validation_results.get('test', '❌')} |",
        f"| smoke check     | {validation_results.get('smoke_check', '❌')} |",
        "",
        "────────────────────────────────────────────────────────────────────",
        "🔍 VERIFICATION (verifier)",
        "────────────────────────────────────────────────────────────────────",
        f"VERIFICATION_RESULT: {verification_result}",
        "",
        f"Coverage: {coverage_summary}",
        "",
        "────────────────────────────────────────────────────────────────────",
        "📊 SUMMARY",
        "────────────────────────────────────────────────────────────────────",
        f"  Pull Request              : {pr_url}",
        f"  Fixes applied / Skipped   : {len(fixes_applied)} / {len(fixes_skipped_bom)} (BOM-managed)",
        f"  Verification result       : {verification_result}",
        "────────────────────────────────────────────────────────────────────",
    ])

    report_text = "\n".join(report_lines)

    try:
        with open(output_md, "w", encoding="utf-8") as f:
            f.write(report_text)
        print(f"Report written to: {output_md}")
    except IOError as e:
        print(f"[ERROR] Failed to write report: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
