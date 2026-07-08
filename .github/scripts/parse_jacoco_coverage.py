#!/usr/bin/env python3
"""
parse_jacoco_coverage.py — Parse JaCoCo Coverage Report

Reads a jacoco.xml file and outputs coverage percentage and summary stats.

Usage:
    python parse_jacoco_coverage.py <JACOCO_XML_PATH>

Outputs:
    Coverage: <percentage>%
    Lines covered: <covered> / <total>
"""

import sys
import xml.etree.ElementTree as ET


def main():
    if len(sys.argv) < 2:
        print("Usage: python parse_jacoco_coverage.py <JACOCO_XML_PATH>", file=sys.stderr)
        sys.exit(1)

    jacoco_xml = sys.argv[1]

    try:
        tree = ET.parse(jacoco_xml)
        root = tree.getroot()
    except (FileNotFoundError, ET.ParseError) as e:
        print(f"[ERROR] Failed to parse JaCoCo XML: {e}", file=sys.stderr)
        sys.exit(1)

    # Find the LINE counter
    line_counter = root.find(".//counter[@type='LINE']")
    if line_counter is None:
        print("[ERROR] No LINE counter found in JaCoCo XML", file=sys.stderr)
        sys.exit(1)

    covered = int(line_counter.get("covered", 0))
    missed = int(line_counter.get("missed", 0))
    total = covered + missed

    if total == 0:
        print("Coverage: N/A (no lines)")
        sys.exit(0)

    percentage = (covered / total) * 100

    print(f"Coverage: {percentage:.1f}%")
    print(f"Lines covered: {covered} / {total}")


if __name__ == "__main__":
    main()
