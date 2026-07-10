#!/usr/bin/env python3
"""
sync_to_github.py — Sync .claude/ changes to .github/ directory

This maintains consistency between Claude Code working directory (.claude/)
and GitHub Copilot directory (.github/).

Usage:
  python sync_to_github.py [--dry-run] [--verbose]

Syncs:
  .claude/agents/       → .github/agents/
  .claude/scripts/      → .github/scripts/
  .claude/config/       → .github/config/

Excludes: Python cache files, logs, temporary files
"""

import argparse
import hashlib
import shutil
import sys
from pathlib import Path


def calculate_hash(file_path):
    """Calculate SHA256 hash of file"""
    sha256 = hashlib.sha256()
    try:
        with open(file_path, 'rb') as f:
            for chunk in iter(lambda: f.read(8192), b''):
                sha256.update(chunk)
        return sha256.hexdigest()
    except Exception:
        return None


def should_exclude(path):
    """Check if path should be excluded from sync"""
    excludes = [
        '__pycache__',
        '*.pyc',
        '*.pyo',
        '*.log',
        '*.tmp',
        '.DS_Store',
        'Thumbs.db'
    ]

    path_str = str(path)
    for pattern in excludes:
        if pattern.startswith('*'):
            if path_str.endswith(pattern[1:]):
                return True
        elif pattern in path_str:
            return True
    return False


def sync_directory(source_dir, target_dir, dry_run=False, verbose=False):
    """Sync source directory to target directory"""
    source = Path(source_dir)
    target = Path(target_dir)

    if not source.exists():
        print(f"⚠️  Source not found: {source}")
        return {"skipped": 1}

    stats = {
        "copied": 0,
        "updated": 0,
        "skipped": 0,
        "deleted": 0
    }

    # Create target directory if it doesn't exist
    if not dry_run:
        target.mkdir(parents=True, exist_ok=True)

    # Copy/update files from source to target
    for source_file in source.rglob('*'):
        if source_file.is_file() and not should_exclude(source_file):
            # Calculate relative path
            rel_path = source_file.relative_to(source)
            target_file = target / rel_path

            # Check if file needs updating
            if target_file.exists():
                source_hash = calculate_hash(source_file)
                target_hash = calculate_hash(target_file)

                if source_hash != target_hash:
                    if verbose:
                        print(f"  Update: {rel_path}")
                    if not dry_run:
                        target_file.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(source_file, target_file)
                    stats["updated"] += 1
                else:
                    if verbose:
                        print(f"  Skip (unchanged): {rel_path}")
                    stats["skipped"] += 1
            else:
                if verbose:
                    print(f"  Copy: {rel_path}")
                if not dry_run:
                    target_file.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(source_file, target_file)
                stats["copied"] += 1

    # Optional: Delete files in target that don't exist in source
    # (Commented out for safety - only sync additions/updates by default)
    # for target_file in target.rglob('*'):
    #     if target_file.is_file() and not should_exclude(target_file):
    #         rel_path = target_file.relative_to(target)
    #         source_file = source / rel_path
    #         if not source_file.exists():
    #             if verbose:
    #                 print(f"  🗑️  Delete: {rel_path}")
    #             if not dry_run:
    #                 target_file.unlink()
    #             stats["deleted"] += 1

    return stats


def main():
    # Force UTF-8 output on Windows
    if sys.platform == 'win32':
        import io
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

    parser = argparse.ArgumentParser(
        description="Sync .claude/ directory to .github/",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python sync_to_github.py                  # Sync all changes
  python sync_to_github.py --dry-run        # Preview changes without applying
  python sync_to_github.py --verbose        # Show detailed progress
        """
    )
    parser.add_argument('--dry-run', action='store_true',
                       help='Preview changes without applying them')
    parser.add_argument('--verbose', '-v', action='store_true',
                       help='Show detailed progress')
    args = parser.parse_args()

    # Detect repo root
    repo_root = Path.cwd()
    while not (repo_root / '.git').exists():
        if repo_root.parent == repo_root:
            print("ERROR: Not in a git repository", file=sys.stderr)
            sys.exit(1)
        repo_root = repo_root.parent

    print(f"Repository: {repo_root}")
    if args.dry_run:
        print("DRY RUN MODE - No changes will be applied\n")

    # Directories to sync
    sync_dirs = [
        ('agents', 'Agent definitions'),
        ('scripts', 'Python scripts'),
        ('config', 'Configuration files')
    ]

    total_stats = {
        "copied": 0,
        "updated": 0,
        "skipped": 0,
        "deleted": 0
    }

    for dir_name, description in sync_dirs:
        source_dir = repo_root / '.claude' / dir_name
        target_dir = repo_root / '.github' / dir_name

        print(f"Syncing {description}: .claude/{dir_name}/ -> .github/{dir_name}/")

        stats = sync_directory(source_dir, target_dir, args.dry_run, args.verbose)

        # Update totals
        for key in total_stats:
            total_stats[key] += stats[key]

        print(f"   Copied: {stats['copied']}, "
              f"Updated: {stats['updated']}, "
              f"Skipped: {stats['skipped']}")
        if stats.get('deleted', 0) > 0:
            print(f"   Deleted: {stats['deleted']}")
        print()

    # Summary
    print("=" * 60)
    print("Summary:")
    print(f"   New files copied:       {total_stats['copied']}")
    print(f"   Existing files updated: {total_stats['updated']}")
    print(f"   Files unchanged:        {total_stats['skipped']}")
    if total_stats['deleted'] > 0:
        print(f"   Files deleted:          {total_stats['deleted']}")

    if args.dry_run:
        print("\nRun without --dry-run to apply these changes")
        sys.exit(0)

    if total_stats['copied'] + total_stats['updated'] > 0:
        print("\nSync complete! Changes applied to .github/")
        print("\nNext steps:")
        print("   1. Review changes: git diff .github/")
        print("   2. Commit if needed: git add .github/ && git commit -m 'Sync from .claude/'")
    else:
        print("\nEverything is already in sync!")


if __name__ == "__main__":
    main()
