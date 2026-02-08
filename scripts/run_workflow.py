#!/usr/bin/env python3
"""
Run the full lakeFS S3 Gateway Integration workflow.

Demonstrates the end-to-end flow:
  1. Configure the S3 gateway client
  2. Create a repository and branch
  3. Write data via the S3 protocol
  4. Read data back via the S3 protocol
  5. Commit and merge via the lakeFS REST API

Usage:
    python scripts/run_workflow.py
    python scripts/run_workflow.py --config config/default.yaml
    python scripts/run_workflow.py --repo my-repo --branch dev
    python scripts/run_workflow.py --help
"""

import argparse
import logging
import sys
from pathlib import Path

# Ensure the project root is on sys.path so ``src`` is importable.
_project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_project_root))

from src.gateway.client import S3GatewayClient
from src.gateway.path_mapper import LakeFSPathMapper
from src.lakefs_api.version_control import LakeFSVersionControl
from src.operations.reader import S3DataReader
from src.operations.writer import S3DataWriter
from src.utils.config import load_config

logger = logging.getLogger("run_workflow")


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--config", default=None,
        help="Path to YAML config file (default: config/default.yaml)",
    )
    parser.add_argument("--repo", default=None, help="Override repository name")
    parser.add_argument("--branch", default=None, help="Working branch name (default: from config)")
    parser.add_argument(
        "--storage-namespace", default=None,
        help="Storage namespace for new repos (e.g. s3://bucket/path)",
    )
    parser.add_argument(
        "--skip-create", action="store_true",
        help="Skip repository/branch creation (use existing)",
    )
    parser.add_argument("--verbose", "-v", action="store_true", help="Enable debug logging")
    args = parser.parse_args()

    # --- Configuration ---
    config = load_config(args.config)
    log_level = logging.DEBUG if args.verbose else config.get("logging", {}).get("level", "INFO")
    logging.basicConfig(
        level=log_level,
        format=config.get("logging", {}).get(
            "format", "%(asctime)s | %(levelname)s | %(name)s | %(message)s"
        ),
    )

    repo_name = args.repo or config["repository"]["name"]
    branch = args.branch or config["repository"]["default_branch"]
    storage_ns = args.storage_namespace or config["repository"]["storage_namespace"]

    # --- Step 1: Configure S3 Gateway Endpoint ---
    logger.info("Step 1: Configuring S3 gateway client")
    gateway = S3GatewayClient.from_config(config)
    s3 = gateway.client
    logger.info("S3 gateway client ready (endpoint: %s)", config["lakefs"]["endpoint"])

    # --- lakeFS API client for version-control operations ---
    vc = LakeFSVersionControl.from_config(config)

    if not args.skip_create:
        # --- Step 1b: Create repository ---
        logger.info("Creating repository '%s'", repo_name)
        try:
            vc.create_repository(repo_name, storage_ns, default_branch=branch)
            logger.info("Repository '%s' created", repo_name)
        except Exception as exc:
            if "already exists" in str(exc).lower() or "409" in str(exc):
                logger.info("Repository '%s' already exists, continuing", repo_name)
            else:
                raise

    # --- Step 2: Map repository and branch to S3 paths ---
    logger.info("Step 2: Mapping lakeFS addresses to S3 paths")
    mapper = LakeFSPathMapper()
    bucket, prefix = mapper.to_s3(repo_name, branch, "")
    logger.info("S3 mapping: bucket=%s  key_prefix=%s/", bucket, prefix)
    logger.info("S3 URI form: %s", mapper.to_s3_uri(repo_name, branch, "data/example.csv"))

    # --- Step 3 & 4: Write data via S3 protocol ---
    logger.info("Step 4: Writing sample data via S3 gateway")
    writer = S3DataWriter(s3)

    sample_csv = "id,name,value\n1,alpha,100\n2,beta,200\n3,gamma,300\n"
    writer.put_object(repo_name, branch, "data/sample.csv", sample_csv, content_type="text/csv")
    logger.info("Uploaded data/sample.csv")

    sample_json = '{"experiment": "demo", "version": 1, "status": "ok"}\n'
    writer.put_object(
        repo_name, branch, "metadata/info.json", sample_json,
        content_type="application/json",
        metadata={"created-by": "workflow-demo"},
    )
    logger.info("Uploaded metadata/info.json")

    # --- Read data back via S3 protocol ---
    logger.info("Step 3: Reading data back via S3 gateway")
    reader = S3DataReader(s3)

    content = reader.get_object(repo_name, branch, "data/sample.csv")
    logger.info("Read back %d bytes from data/sample.csv", len(content))
    logger.info("Content preview:\n%s", content.decode("utf-8")[:200])

    meta = reader.head_object(repo_name, branch, "metadata/info.json")
    logger.info(
        "HeadObject metadata/info.json: size=%s, type=%s",
        meta.get("ContentLength"), meta.get("ContentType"),
    )

    logger.info("Listing objects under data/:")
    for obj in reader.list_objects(repo_name, branch, prefix="data/"):
        logger.info("  %s  (%s bytes)", obj["Key"], obj.get("Size"))

    # --- Step 5: Commit and manage via lakeFS API ---
    logger.info("Step 5: Committing changes via lakeFS API")
    commit_result = vc.commit(
        repo_name, branch,
        message="Add sample CSV and metadata via S3 gateway",
        metadata={"workflow": "s3-gateway-integration", "source": "run_workflow.py"},
    )
    logger.info("Commit created: %s", commit_result.get("id", commit_result))

    logger.info("Workflow completed successfully!")
    logger.info(
        "View your data: %s",
        LakeFSPathMapper.to_s3_uri(repo_name, branch, "data/sample.csv"),
    )


if __name__ == "__main__":
    main()
