# lakeFS S3 Gateway Integration

> Access lakeFS-versioned data through the S3-compatible gateway, enabling seamless integration with Spark, DuckDB, Athena, and any S3-compatible tool.

## Overview

### What is this?

lakeFS provides a Git-like version control layer on top of object storage (S3, GCS, Azure Blob). It exposes an **S3-compatible gateway** that allows any application that speaks the S3 protocol to read and write versioned data without modification. This workflow demonstrates how to configure, read, write, and manage versioned data through that gateway.

### Why use this?

Data teams already have tools that know how to talk to S3 — Spark, DuckDB, Presto, Athena, pandas, and hundreds of others. Without the S3 gateway, integrating these tools with lakeFS would require rewriting data access code to use the lakeFS REST API. The gateway eliminates that burden: you point your existing tool at the lakeFS endpoint, swap in lakeFS credentials, and your data becomes versioned automatically.

### When to use this?

Use this workflow when you need to:

- Connect **existing S3-compatible tools** to lakeFS-managed data without code changes
- Query **specific versions** of your data from SQL engines or notebooks
- Build **CI/CD pipelines for data** that read and write through standard S3 operations
- Let data scientists use **familiar S3 URIs** (`s3://repo/branch/path`) to access versioned datasets

**Example use cases:**
- Running Spark ETL jobs that read from and write to lakeFS branches
- Querying Parquet files in DuckDB across different data versions
- Uploading ML training data to a feature branch before merging to production
- Reading data snapshots from specific tags or commits in Athena

---

## Quick Start

### Prerequisites

- Python 3.10+
- A running [lakeFS](https://docs.lakefs.io/quickstart/) server (local or remote)
- lakeFS access credentials (access key ID and secret access key)

### Installation

```bash
git clone https://github.com/leeroopedia/workflow-treeverse-lakefs-s3-gateway-integration.git
cd workflow-treeverse-lakefs-s3-gateway-integration
pip install -r requirements.txt
```

### Configuration

Copy and edit the default config with your lakeFS credentials:

```bash
cp config/default.yaml config/local.yaml
# Edit config/local.yaml with your endpoint and credentials
```

Or use environment variables:

```bash
export LAKEFS_ENDPOINT="http://localhost:8000"
export LAKEFS_ACCESS_KEY_ID="your-access-key"
export LAKEFS_SECRET_ACCESS_KEY="your-secret-key"
export LAKEFS_REPO_NAME="my-repo"
```

### Basic Usage

```bash
# Run the full workflow (configure → write → read → commit)
python scripts/run_workflow.py --config config/local.yaml

# Or step by step:

# Upload a file
python scripts/write_data.py --repo my-repo --branch main --path data/file.csv --file ./local.csv

# Read it back
python scripts/read_data.py --repo my-repo --ref main --path data/file.csv

# List objects
python scripts/read_data.py --repo my-repo --ref main --list --prefix data/

# Commit the changes
python scripts/commit_changes.py --repo my-repo --branch main -m "Add data file"
```

---

## Project Structure

```
workflow-treeverse-lakefs-s3-gateway-integration/
├── README.md
├── requirements.txt
├── .gitignore
├── config/
│   └── default.yaml            # Connection and gateway settings
├── src/
│   ├── __init__.py
│   ├── gateway/                 # S3 gateway client and path mapping
│   │   ├── __init__.py
│   │   ├── client.py            # boto3 S3 client configured for lakeFS
│   │   └── path_mapper.py       # lakeFS ↔ S3 address translation
│   ├── operations/              # S3 read/write operations
│   │   ├── __init__.py
│   │   ├── reader.py            # GetObject, HeadObject, ListObjects
│   │   └── writer.py            # PutObject, multipart upload, delete
│   ├── lakefs_api/              # lakeFS REST API for version control
│   │   ├── __init__.py
│   │   └── version_control.py   # commit, merge, branch, tag operations
│   └── utils/
│       ├── __init__.py
│       └── config.py            # YAML config + env var loading
├── scripts/                     # CLI entry points
│   ├── run_workflow.py          # Full end-to-end workflow
│   ├── read_data.py             # Read/list objects via S3 gateway
│   ├── write_data.py            # Upload files via S3 gateway
│   └── commit_changes.py        # Commit, tag, and merge via lakeFS API
├── examples/                    # Tool-specific integration examples
│   ├── spark_integration.py     # PySpark + lakeFS S3 gateway
│   └── duckdb_integration.py    # DuckDB + lakeFS S3 gateway
└── tests/
    ├── __init__.py
    ├── test_path_mapper.py      # Path mapping unit tests
    └── test_config.py           # Config loading unit tests
```

**Why this structure?**

The S3 gateway integration has two distinct concerns: **data I/O** (reading and writing through S3) and **version control** (commits, merges, branches through the REST API). The `src/` layout reflects this split — `gateway/` and `operations/` handle S3 traffic, while `lakefs_api/` handles versioning. The `examples/` directory provides copy-paste configuration for popular tools (Spark, DuckDB) since tool configuration is the primary value this workflow delivers.

---

## Configuration

All settings live in `config/default.yaml` and can be overridden with environment variables.

### Key Parameters

| Parameter | Env Variable | Description | Default |
|-----------|-------------|-------------|---------|
| `lakefs.endpoint` | `LAKEFS_ENDPOINT` | lakeFS server URL | `http://localhost:8000` |
| `lakefs.access_key_id` | `LAKEFS_ACCESS_KEY_ID` | lakeFS access key | — |
| `lakefs.secret_access_key` | `LAKEFS_SECRET_ACCESS_KEY` | lakeFS secret key | — |
| `s3_gateway.use_ssl` | `LAKEFS_S3_USE_SSL` | Use HTTPS for S3 gateway | `false` |
| `s3_gateway.force_path_style` | — | Must be `true` for lakeFS | `true` |
| `s3_gateway.region` | `LAKEFS_S3_REGION` | AWS region placeholder | `us-east-1` |
| `repository.name` | `LAKEFS_REPO_NAME` | Default repository name | `example-repo` |
| `repository.storage_namespace` | `LAKEFS_STORAGE_NAMESPACE` | Backing store URI | `s3://my-bucket/repos/example-repo` |
| `repository.default_branch` | `LAKEFS_DEFAULT_BRANCH` | Default working branch | `main` |

---

## Detailed Usage

### Step-by-Step Guide

**Step 1 — Configure the S3 gateway client.** The lakeFS server exposes an S3-compatible API on its main port (typically 8000). Configure your S3 client with the lakeFS endpoint and credentials. Path-style addressing must be enabled.

**Step 2 — Map repository and branch to S3 paths.** lakeFS uses the S3 bucket name as the repository and the first key segment as the branch: `s3://<repo>/<branch>/<path>`.

**Step 3 — Read data via S3 protocol.** Use standard S3 operations (`GetObject`, `ListObjectsV2`, `HeadObject`) to access any branch, tag, or commit.

**Step 4 — Write data via S3 protocol.** Use `PutObject` or multipart upload. Writes are staged on the branch until committed. Only mutable branches accept writes (not tags or commits).

**Step 5 — Commit and manage via lakeFS API.** The S3 gateway does not expose commit/merge/branch operations. Use the lakeFS REST API, Python SDK, or `lakectl` CLI to commit changes, create branches, merge, and tag.

### Tool Integration

**Spark:**
```python
spark = SparkSession.builder \
    .config("spark.hadoop.fs.s3a.endpoint", "http://localhost:8000") \
    .config("spark.hadoop.fs.s3a.access.key", "<access-key>") \
    .config("spark.hadoop.fs.s3a.secret.key", "<secret-key>") \
    .config("spark.hadoop.fs.s3a.path.style.access", "true") \
    .getOrCreate()

df = spark.read.parquet("s3a://my-repo/main/data/")
```

**DuckDB:**
```sql
SET s3_endpoint='localhost:8000';
SET s3_access_key_id='<access-key>';
SET s3_secret_access_key='<secret-key>';
SET s3_use_ssl=false;
SET s3_url_style='path';

SELECT * FROM read_parquet('s3://my-repo/main/data/*.parquet');
```

**AWS CLI:**
```bash
aws s3 ls s3://my-repo/main/data/ --endpoint-url http://localhost:8000
aws s3 cp ./file.csv s3://my-repo/dev/data/file.csv --endpoint-url http://localhost:8000
```

### Advanced Options

```bash
# Run with debug logging
python scripts/run_workflow.py --verbose

# Use an existing repository (skip creation)
python scripts/run_workflow.py --skip-create --repo existing-repo

# Write large files with custom part size (20 MiB parts)
python scripts/write_data.py --repo my-repo --branch dev --path bigfile.bin --file big.bin --part-size 20971520

# Commit with metadata and merge
python scripts/commit_changes.py --repo my-repo --branch dev -m "New data" \
    --metadata '{"pipeline":"etl-v2"}' --merge-into main --tag v1.0
```

---

## Development

### Running Tests

```bash
pytest tests/ -v
```

### Code Style

This project uses standard Python conventions: type hints on all signatures, docstrings in Google style, and `logging` instead of print statements.

---

## References

- [lakeFS Documentation](https://docs.lakefs.io)
- [lakeFS S3 Gateway](https://docs.lakefs.io/understand/architecture.html)
- [lakeFS Python SDK](https://pydocs-lakefs.lakefs.io/)
- [lakeFS Source Repository](https://github.com/treeverse/lakeFS)
- [boto3 S3 Client Documentation](https://boto3.amazonaws.com/v1/documentation/api/latest/reference/services/s3.html)

---

## License

Apache License 2.0 — see the [lakeFS license](https://github.com/treeverse/lakeFS/blob/master/LICENSE) for the original project.
