#!/usr/bin/env python3
"""
Write data to lakeFS via the S3 gateway.

Upload local files or piped stdin content to a lakeFS branch through the
S3-compatible gateway.  For large files the script automatically uses
multipart upload.

Usage:
    python scripts/write_data.py --repo my-repo --branch dev --path data/file.csv --file ./local.csv
    echo '{"key":"value"}' | python scripts/write_data.py --repo my-repo --branch dev --path meta.json
    python scripts/write_data.py --help
"""

import argparse
import logging
import sys
from pathlib import Path

_project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_project_root))

from src.gateway.client import S3GatewayClient
from src.operations.writer import S3DataWriter
from src.utils.config import load_config

logger = logging.getLogger("write_data")

# Threshold above which multipart upload is used (10 MiB).
_MULTIPART_THRESHOLD = 10 * 1024 * 1024


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--config", default=None, help="Path to YAML config file")
    parser.add_argument("--repo", required=True, help="Repository name")
    parser.add_argument("--branch", default="main", help="Target branch (default: main)")
    parser.add_argument("--path", required=True, help="Destination object path in lakeFS")
    parser.add_argument("--file", default=None, help="Local file to upload (reads stdin if omitted)")
    parser.add_argument("--content-type", default="application/octet-stream", help="MIME type")
    parser.add_argument("--part-size", type=int, default=5 * 1024 * 1024, help="Multipart part size in bytes")
    parser.add_argument("--verbose", "-v", action="store_true")
    args = parser.parse_args()

    config = load_config(args.config)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else "INFO",
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )

    gateway = S3GatewayClient.from_config(config)
    writer = S3DataWriter(gateway.client)

    if args.file:
        data = Path(args.file).read_bytes()
    else:
        data = sys.stdin.buffer.read()

    if len(data) > _MULTIPART_THRESHOLD:
        logger.info("File size %d exceeds threshold; using multipart upload", len(data))
        result = writer.multipart_upload(
            args.repo, args.branch, args.path, data,
            part_size=args.part_size, content_type=args.content_type,
        )
    else:
        result = writer.put_object(
            args.repo, args.branch, args.path, data,
            content_type=args.content_type,
        )

    logger.info("Upload complete: %s", result.get("ETag", "ok"))
    print(f"Uploaded to s3://{args.repo}/{args.branch}/{args.path}")


if __name__ == "__main__":
    main()
