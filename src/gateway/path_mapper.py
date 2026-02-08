"""
lakeFS ↔ S3 path mapping utilities.

The lakeFS S3 gateway exposes repositories as S3 buckets and uses the first
path segment of the object key as the branch (or commit/tag) reference::

    s3://<repository>/<branch>/<object-path>

This module provides helpers that translate between the lakeFS logical
namespace (repository, branch, path) and the flat S3 namespace (bucket, key).
"""

import logging
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class LakeFSAddress:
    """Parsed representation of a lakeFS object address.

    Attributes:
        repository: lakeFS repository name.
        ref: Branch name, tag, or commit ID.
        path: Object path within the branch.
    """

    repository: str
    ref: str
    path: str


class LakeFSPathMapper:
    """Bidirectional mapper between lakeFS addresses and S3 bucket/key pairs.

    Example::

        mapper = LakeFSPathMapper()

        # lakeFS → S3
        bucket, key = mapper.to_s3("my-repo", "main", "data/file.parquet")
        # bucket="my-repo", key="main/data/file.parquet"

        # S3 → lakeFS
        addr = mapper.from_s3("my-repo", "main/data/file.parquet")
        # addr.repository="my-repo", addr.ref="main", addr.path="data/file.parquet"
    """

    @staticmethod
    def to_s3(repository: str, ref: str, path: str) -> tuple[str, str]:
        """Convert a lakeFS address to an S3 bucket and key.

        Args:
            repository: lakeFS repository name (becomes the S3 bucket).
            ref: Branch, tag, or commit ID (becomes the first key segment).
            path: Object path within the ref.

        Returns:
            A ``(bucket, key)`` tuple.
        """
        key = f"{ref}/{path}" if path else ref
        logger.debug("to_s3: repo=%s ref=%s path=%s → bucket=%s key=%s",
                      repository, ref, path, repository, key)
        return repository, key

    @staticmethod
    def from_s3(bucket: str, key: str) -> LakeFSAddress:
        """Parse an S3 bucket/key pair into a :class:`LakeFSAddress`.

        The bucket maps to the repository and the first ``/``-delimited
        segment of the key maps to the branch/ref.

        Args:
            bucket: S3 bucket name (the lakeFS repository).
            key: S3 object key (``<ref>/<path>``).

        Returns:
            Parsed :class:`LakeFSAddress`.

        Raises:
            ValueError: If the key does not contain at least a ref segment.
        """
        if "/" not in key:
            raise ValueError(
                f"S3 key must contain at least '<ref>/<path>'; got '{key}'"
            )
        ref, _, path = key.partition("/")
        logger.debug("from_s3: bucket=%s key=%s → repo=%s ref=%s path=%s",
                      bucket, key, bucket, ref, path)
        return LakeFSAddress(repository=bucket, ref=ref, path=path)

    @staticmethod
    def to_s3_uri(repository: str, ref: str, path: str) -> str:
        """Return the full ``s3://`` URI for a lakeFS object.

        Args:
            repository: lakeFS repository name.
            ref: Branch, tag, or commit ID.
            path: Object path within the ref.

        Returns:
            URI string in the form ``s3://<repo>/<ref>/<path>``.
        """
        return f"s3://{repository}/{ref}/{path}"

    @staticmethod
    def from_s3_uri(uri: str) -> LakeFSAddress:
        """Parse an ``s3://`` URI into a :class:`LakeFSAddress`.

        Args:
            uri: S3 URI (e.g. ``s3://my-repo/main/data/file.csv``).

        Returns:
            Parsed :class:`LakeFSAddress`.

        Raises:
            ValueError: If the URI scheme is not ``s3`` or the path is too short.
        """
        if not uri.startswith("s3://"):
            raise ValueError(f"Expected s3:// URI; got '{uri}'")
        remainder = uri[len("s3://"):]
        parts = remainder.split("/", 2)
        if len(parts) < 3:
            raise ValueError(
                f"URI must have the form s3://<repo>/<ref>/<path>; got '{uri}'"
            )
        return LakeFSAddress(repository=parts[0], ref=parts[1], path=parts[2])
