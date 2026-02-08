#!/usr/bin/env python3
"""
Commit staged changes and optionally merge to another branch.

After writing data through the S3 gateway, use this script to commit
the staged changes and (optionally) merge them into another branch.

Usage:
    python scripts/commit_changes.py --repo my-repo --branch dev -m "Add new data"
    python scripts/commit_changes.py --repo my-repo --branch dev -m "Add data" --merge-into main
    python scripts/commit_changes.py --help
"""

import argparse
import json
import logging
import sys
from pathlib import Path

_project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_project_root))

from src.lakefs_api.version_control import LakeFSVersionControl
from src.utils.config import load_config

logger = logging.getLogger("commit_changes")


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--config", default=None, help="Path to YAML config file")
    parser.add_argument("--repo", required=True, help="Repository name")
    parser.add_argument("--branch", required=True, help="Branch to commit on")
    parser.add_argument("-m", "--message", required=True, help="Commit message")
    parser.add_argument(
        "--metadata", default=None,
        help='JSON string of metadata, e.g. \'{"key": "value"}\'',
    )
    parser.add_argument(
        "--merge-into", default=None,
        help="Merge this branch into the given destination branch after committing",
    )
    parser.add_argument(
        "--strategy", default=None, choices=["source-wins", "dest-wins"],
        help="Merge conflict resolution strategy",
    )
    parser.add_argument("--tag", default=None, help="Create a tag on the new commit")
    parser.add_argument("--verbose", "-v", action="store_true")
    args = parser.parse_args()

    config = load_config(args.config)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else "INFO",
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )

    vc = LakeFSVersionControl.from_config(config)
    metadata = json.loads(args.metadata) if args.metadata else None

    # Commit
    commit_result = vc.commit(args.repo, args.branch, args.message, metadata=metadata)
    commit_id = commit_result.get("id", "unknown")
    logger.info("Commit created: %s", commit_id)
    print(f"Committed on {args.repo}/{args.branch}: {commit_id}")

    # Tag (optional)
    if args.tag:
        vc.create_tag(args.repo, args.tag, commit_id)
        logger.info("Tag '%s' created on commit %s", args.tag, commit_id)
        print(f"Tagged: {args.tag} → {commit_id}")

    # Merge (optional)
    if args.merge_into:
        merge_result = vc.merge(
            args.repo, source_ref=args.branch, dest_branch=args.merge_into,
            message=f"Merge {args.branch} into {args.merge_into}",
            strategy=args.strategy,
        )
        logger.info("Merge result: %s", merge_result)
        print(f"Merged {args.branch} → {args.merge_into}")


if __name__ == "__main__":
    main()
