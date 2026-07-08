#!/usr/bin/env python3
"""
scan_source_imports.py — Source File Import Scanner

Scans Java source files for import statements matching vulnerable packages.

Usage:
    python scan_source_imports.py <SOURCE_ROOT>

Outputs:
    <package>: FOUND | NOT_FOUND
      <matching file paths>
"""

import os
import re
import sys


def main():
    if len(sys.argv) < 2:
        print("Usage: python scan_source_imports.py <SOURCE_ROOT>", file=sys.stderr)
        sys.exit(1)

    source_root = sys.argv[1]

    patterns = {
        "log4j": r"import org\.apache\.logging\.log4j",
        "commons-collections": r"import org\.apache\.commons\.collections",
        "jackson-databind": r"import com\.fasterxml\.jackson",
        "guava": r"import com\.google\.common",
        "gson": r"import com\.google\.gson",
        "commons-text": r"import org\.apache\.commons\.text",
        "snakeyaml": r"import org\.yaml\.snakeyaml",
        "h2": r"import org\.h2",
        "xstream": r"import com\.thoughtworks\.xstream",
        "netty": r"import io\.netty",
    }

    results = {pkg: [] for pkg in patterns}

    for root, _, files in os.walk(source_root):
        for f in files:
            if not f.endswith(".java"):
                continue
            path = os.path.join(root, f)
            try:
                with open(path, encoding="utf-8", errors="ignore") as file:
                    content = file.read()
            except OSError:
                continue

            for pkg, pat in patterns.items():
                if re.search(pat, content):
                    results[pkg].append(path)

    for pkg, files in results.items():
        status = "FOUND" if files else "NOT_FOUND"
        print(f"{pkg}: {status}")
        for fp in files:
            print(f"  {fp}")


if __name__ == "__main__":
    main()
