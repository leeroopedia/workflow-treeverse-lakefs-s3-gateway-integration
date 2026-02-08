#!/usr/bin/env python3
"""
Read data from lakeFS via the S3 gateway.

Demonstrates how to use the S3 protocol to read objects stored in a lakeFS
repository.  Supports reading individual files, listing directories, and
inspecting object metadata.

Usage:
    python scripts/read_data.py --repo my-repo --ref main --path data/file.csv
    python scripts/read_data.py --repo my-repo --ref main --list --prefix data/
    python scripts/read_data.py --help
"""

import argparse
import logging
import sys
from pathlib import Path

_project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_project_root))

from src.gateway.client import S3GatewayClient
from src.operations.reader import S3DataReader
from src.utils.config import load_config

logger = logging.getLogger("read_data")


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--config", default=None, help="Path to YAML config file")
    parser.add_argument("--repo", required=True, help="Repository name")
    parser.add_argument("--ref", default="main", help="Branch, tag, or commit (default: main)")
    parser.add_argument("--path", default=None, help="Object path to read")
    parser.add_argument("--list", dest="list_objects", action="store_true", help="List objects")
    parser.add_argument("--prefix", default="", help="Prefix filter for listing")
    parser.add_argument("--head", action="store_true", help="Show metadata only (HeadObject)")
    parser.add_argument("--output", "-o", default=None, help="Write output to file instead of stdout")
    parser.add_argument("--verbose", "-v", action="store_true")
    args = parser.parse_args()

    config = load_config(args.config)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else "INFO",
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )

    gateway = S3GatewayClient.from_config(config)
    reader = S3DataReader(gateway.client)

    if args.list_objects:
        logger.info("Listing objects in %s/%s (prefix=%s)", args.repo, args.ref, args.prefix)
        for obj in reader.list_objects(args.repo, args.ref, prefix=args.prefix):
            print(f"{obj.get('Size', 0):>12}  {obj['LastModified']}  {obj['Key']}")

    elif args.path and args.head:
        meta = reader.head_object(args.repo, args.ref, args.path)
        print(f"ContentLength: {meta.get('ContentLength')}")
        print(f"ContentType:   {meta.get('ContentType')}")
        print(f"ETag:          {meta.get('ETag')}")
        print(f"LastModified:  {meta.get('LastModified')}")
        user_meta = meta.get("Metadata", {})
        if user_meta:
            print("Metadata:")
            for k, v in user_meta.items():
                print(f"  {k}: {v}")

    elif args.path:
        data = reader.get_object(args.repo, args.ref, args.path)
        if args.output:
            Path(args.output).write_bytes(data)
            logger.info("Written %d bytes to %s", len(data), args.output)
        else:
            sys.stdout.buffer.write(data)

    else:
        parser.error("Specify --path to read an object or --list to list objects")


if __name__ == "__main__":
    main()
