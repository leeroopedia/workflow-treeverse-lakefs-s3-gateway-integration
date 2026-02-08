#!/usr/bin/env python3
"""
Example: Querying lakeFS data with DuckDB via the S3 gateway.

DuckDB can query Parquet, CSV, and JSON files directly from S3-compatible
storage.  By pointing DuckDB at the lakeFS S3 gateway you get SQL access
to any version of your data.

Prerequisites:
    - A running lakeFS server with the S3 gateway enabled
    - DuckDB Python bindings (``pip install duckdb``)
    - Data already uploaded to the target repository/branch

Usage:
    python examples/duckdb_integration.py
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
    use_ssl = config.get("s3_gateway", {}).get("use_ssl", False)

    try:
        import duckdb
    except ImportError:
        print("DuckDB is not installed.  Install it with:  pip install duckdb")
        _print_sql_snippet(endpoint, access_key, secret_key, repo, branch, use_ssl)
        return

    con = duckdb.connect()

    # Configure DuckDB to use the lakeFS S3 gateway
    con.execute("INSTALL httpfs;")
    con.execute("LOAD httpfs;")
    con.execute(f"""
        SET s3_endpoint='{endpoint.replace("http://", "").replace("https://", "")}';
        SET s3_access_key_id='{access_key}';
        SET s3_secret_access_key='{secret_key}';
        SET s3_use_ssl={'true' if use_ssl else 'false'};
        SET s3_url_style='path';
    """)

    # Query a CSV file from lakeFS
    s3_path = f"s3://{repo}/{branch}/data/sample.csv"
    print(f"Querying: {s3_path}\n")

    result = con.execute(f"SELECT * FROM read_csv_auto('{s3_path}')").fetchdf()
    print(result.to_string(index=False))

    # You can also query specific commits or tags
    print(f"\nTo query a specific tag:  s3://{repo}/<tag-name>/data/sample.csv")
    print(f"To query a commit:       s3://{repo}/<commit-id>/data/sample.csv")

    con.close()


def _print_sql_snippet(
    endpoint: str, access_key: str, secret_key: str,
    repo: str, branch: str, use_ssl: bool,
) -> None:
    """Print DuckDB SQL reference when DuckDB is not installed."""
    clean_endpoint = endpoint.replace("http://", "").replace("https://", "")
    print(f"""
DuckDB Configuration for lakeFS S3 Gateway
============================================

INSTALL httpfs;
LOAD httpfs;

SET s3_endpoint='{clean_endpoint}';
SET s3_access_key_id='{access_key}';
SET s3_secret_access_key='{secret_key}';
SET s3_use_ssl={'true' if use_ssl else 'false'};
SET s3_url_style='path';

-- Query versioned data
SELECT * FROM read_csv_auto('s3://{repo}/{branch}/data/sample.csv');

-- Query a specific tag or commit
SELECT * FROM read_csv_auto('s3://{repo}/v1.0/data/sample.csv');
""")


if __name__ == "__main__":
    main()
