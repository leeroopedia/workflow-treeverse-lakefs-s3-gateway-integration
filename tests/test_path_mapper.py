"""Tests for LakeFSPathMapper."""

import pytest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.gateway.path_mapper import LakeFSPathMapper, LakeFSAddress


class TestToS3:
    def test_basic(self) -> None:
        bucket, key = LakeFSPathMapper.to_s3("my-repo", "main", "data/file.csv")
        assert bucket == "my-repo"
        assert key == "main/data/file.csv"

    def test_nested_path(self) -> None:
        bucket, key = LakeFSPathMapper.to_s3("repo", "dev", "a/b/c/d.parquet")
        assert bucket == "repo"
        assert key == "dev/a/b/c/d.parquet"

    def test_empty_path(self) -> None:
        bucket, key = LakeFSPathMapper.to_s3("repo", "main", "")
        assert bucket == "repo"
        assert key == "main"


class TestFromS3:
    def test_basic(self) -> None:
        addr = LakeFSPathMapper.from_s3("my-repo", "main/data/file.csv")
        assert addr == LakeFSAddress(repository="my-repo", ref="main", path="data/file.csv")

    def test_deep_path(self) -> None:
        addr = LakeFSPathMapper.from_s3("repo", "dev/a/b/c.txt")
        assert addr.repository == "repo"
        assert addr.ref == "dev"
        assert addr.path == "a/b/c.txt"

    def test_no_slash_raises(self) -> None:
        with pytest.raises(ValueError, match="at least"):
            LakeFSPathMapper.from_s3("repo", "main")


class TestS3Uri:
    def test_to_uri(self) -> None:
        uri = LakeFSPathMapper.to_s3_uri("repo", "main", "data/file.csv")
        assert uri == "s3://repo/main/data/file.csv"

    def test_from_uri(self) -> None:
        addr = LakeFSPathMapper.from_s3_uri("s3://repo/main/data/file.csv")
        assert addr == LakeFSAddress(repository="repo", ref="main", path="data/file.csv")

    def test_from_uri_bad_scheme(self) -> None:
        with pytest.raises(ValueError, match="s3://"):
            LakeFSPathMapper.from_s3_uri("http://repo/main/file")

    def test_from_uri_too_short(self) -> None:
        with pytest.raises(ValueError, match="s3://"):
            LakeFSPathMapper.from_s3_uri("s3://repo/main")

    def test_roundtrip(self) -> None:
        original = LakeFSAddress(repository="test", ref="feature", path="path/to/obj")
        uri = LakeFSPathMapper.to_s3_uri(original.repository, original.ref, original.path)
        recovered = LakeFSPathMapper.from_s3_uri(uri)
        assert recovered == original
