"""Tests for configuration loading."""

import os
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.utils.config import load_config


@pytest.fixture()
def config_file(tmp_path: Path) -> Path:
    content = """
lakefs:
  endpoint: "http://test:8000"
  access_key_id: "test_key"
  secret_access_key: "test_secret"
s3_gateway:
  use_ssl: false
  region: "us-west-2"
repository:
  name: "test-repo"
  storage_namespace: "s3://test-bucket/repos/test"
  default_branch: "main"
logging:
  level: "DEBUG"
"""
    p = tmp_path / "test_config.yaml"
    p.write_text(content)
    return p


def test_load_config(config_file: Path) -> None:
    cfg = load_config(str(config_file))
    assert cfg["lakefs"]["endpoint"] == "http://test:8000"
    assert cfg["lakefs"]["access_key_id"] == "test_key"
    assert cfg["repository"]["name"] == "test-repo"
    assert cfg["s3_gateway"]["region"] == "us-west-2"


def test_env_override(config_file: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LAKEFS_ENDPOINT", "http://override:9000")
    monkeypatch.setenv("LAKEFS_REPO_NAME", "env-repo")
    cfg = load_config(str(config_file))
    assert cfg["lakefs"]["endpoint"] == "http://override:9000"
    assert cfg["repository"]["name"] == "env-repo"


def test_missing_file() -> None:
    with pytest.raises(FileNotFoundError):
        load_config("/nonexistent/path/config.yaml")
