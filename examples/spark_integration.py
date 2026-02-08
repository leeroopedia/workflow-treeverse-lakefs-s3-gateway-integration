#!/usr/bin/env python3
"""
Example: Reading lakeFS data from PySpark via the S3 gateway.

This script shows how to configure a Spark session so that it reads and
writes data through the lakeFS S3-compatible gateway, giving you versioned
Parquet/CSV tables with zero changes to Spark code.

Prerequisites:
    - A running lakeFS server with the S3 gateway enabled
    - PySpark installed (``pip install pyspark``)
    - Data already uploaded to the target repository/branch

Usage:
    spark-submit examples/spark_integration.py
"""

import sys
from pathlib import Path

_project_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_project_root))

from src.utils.config import load_config


def main() -> None:
    config = load_config()
    endpoint = config["lakefs"]["endpoint"]
    access_key = config["lakefs"]["access_key_id"]
    secret_key = config["lakefs"]["secret_access_key"]
    repo = config["repository"]["name"]
    branch = config["repository"]["default_branch"]

    # --- Lazy-import PySpark so the rest of the project works without it ---
    try:
        from pyspark.sql import SparkSession
    except ImportError:
        print("PySpark is not installed.  Install it with:  pip install pyspark")
        print("\nThis example shows the configuration pattern you would use:")
        _print_config_snippet(endpoint, access_key, secret_key, repo, branch)
        return

    spark = (
        SparkSession.builder
        .appName("lakeFS-S3-Gateway-Example")
        .config("spark.hadoop.fs.s3a.endpoint", endpoint)
        .config("spark.hadoop.fs.s3a.access.key", access_key)
        .config("spark.hadoop.fs.s3a.secret.key", secret_key)
        .config("spark.hadoop.fs.s3a.path.style.access", "true")
        .config("spark.hadoop.fs.s3a.impl", "org.apache.hadoop.fs.s3a.S3AFileSystem")
        .getOrCreate()
    )

    # Read a CSV file from lakeFS via the S3 gateway
    s3_path = f"s3a://{repo}/{branch}/data/sample.csv"
    print(f"Reading from {s3_path}")
    df = spark.read.csv(s3_path, header=True, inferSchema=True)
    df.show()
    df.printSchema()

    # Write processed data back to lakeFS
    output_path = f"s3a://{repo}/{branch}/output/processed.parquet"
    print(f"Writing to {output_path}")
    df.write.mode("overwrite").parquet(output_path)

    print("Done!  Remember to commit your changes via the lakeFS API:")
    print(f"  python scripts/commit_changes.py --repo {repo} --branch {branch} -m 'Spark output'")

    spark.stop()


def _print_config_snippet(
    endpoint: str, access_key: str, secret_key: str, repo: str, branch: str
) -> None:
    """Print configuration reference when PySpark is not installed."""
    print(f"""
Spark Configuration for lakeFS S3 Gateway
==========================================

spark.hadoop.fs.s3a.endpoint          = {endpoint}
spark.hadoop.fs.s3a.access.key        = {access_key}
spark.hadoop.fs.s3a.secret.key        = {secret_key}
spark.hadoop.fs.s3a.path.style.access = true
spark.hadoop.fs.s3a.impl              = org.apache.hadoop.fs.s3a.S3AFileSystem

Read path:  s3a://{repo}/{branch}/data/sample.csv
Write path: s3a://{repo}/{branch}/output/processed.parquet
""")


if __name__ == "__main__":
    main()
