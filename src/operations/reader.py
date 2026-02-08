"""
S3 read operations through the lakeFS gateway.

Provides helpers around ``GetObject``, ``HeadObject``, and ``ListObjectsV2``
that are aware of the lakeFS path conventions (bucket = repository,
key = ``<ref>/<path>``).
"""

import io
import logging
from typing import Any, Iterator

from src.gateway.path_mapper import LakeFSPathMapper

logger = logging.getLogger(__name__)


class S3DataReader:
    """Read versioned data from lakeFS through the S3 gateway.

    Args:
        s3_client: A boto3 S3 client configured for the lakeFS gateway.

    Example::

        reader = S3DataReader(gateway.client)

        # Read a single object
        content = reader.get_object("my-repo", "main", "data/file.csv")

        # List objects under a prefix
        for obj in reader.list_objects("my-repo", "main", prefix="data/"):
            print(obj["Key"], obj["Size"])
    """

    def __init__(self, s3_client: Any) -> None:
        self._s3 = s3_client
        self._mapper = LakeFSPathMapper()

    def get_object(
        self,
        repository: str,
        ref: str,
        path: str,
    ) -> bytes:
        """Download an object and return its content as bytes.

        Args:
            repository: lakeFS repository name.
            ref: Branch, tag, or commit ID.
            path: Object path within the ref.

        Returns:
            Raw bytes of the object body.

        Raises:
            botocore.exceptions.ClientError: On S3-level errors (404, etc.).
        """
        bucket, key = self._mapper.to_s3(repository, ref, path)
        logger.info("GetObject s3://%s/%s", bucket, key)
        response = self._s3.get_object(Bucket=bucket, Key=key)
        body: bytes = response["Body"].read()
        logger.debug("GetObject returned %d bytes", len(body))
        return body

    def get_object_stream(
        self,
        repository: str,
        ref: str,
        path: str,
    ) -> io.IOBase:
        """Return a streaming file-like object for the requested path.

        Useful for large files where loading everything into memory is
        impractical.

        Args:
            repository: lakeFS repository name.
            ref: Branch, tag, or commit ID.
            path: Object path within the ref.

        Returns:
            A readable stream (``StreamingBody``).
        """
        bucket, key = self._mapper.to_s3(repository, ref, path)
        logger.info("GetObject (stream) s3://%s/%s", bucket, key)
        response = self._s3.get_object(Bucket=bucket, Key=key)
        return response["Body"]

    def head_object(
        self,
        repository: str,
        ref: str,
        path: str,
    ) -> dict[str, Any]:
        """Retrieve object metadata without downloading the body.

        Args:
            repository: lakeFS repository name.
            ref: Branch, tag, or commit ID.
            path: Object path within the ref.

        Returns:
            Dictionary with keys such as ``ContentLength``, ``ContentType``,
            ``ETag``, ``LastModified``, and ``Metadata``.
        """
        bucket, key = self._mapper.to_s3(repository, ref, path)
        logger.info("HeadObject s3://%s/%s", bucket, key)
        return self._s3.head_object(Bucket=bucket, Key=key)

    def list_objects(
        self,
        repository: str,
        ref: str,
        prefix: str = "",
        delimiter: str = "",
        max_keys: int = 1000,
    ) -> Iterator[dict[str, Any]]:
        """List objects under a prefix, with automatic pagination.

        Args:
            repository: lakeFS repository name.
            ref: Branch, tag, or commit ID.
            prefix: Filter results to keys beginning with this prefix
                (relative to the ref, e.g. ``data/``).
            delimiter: Grouping delimiter (use ``/`` for directory-like listing).
            max_keys: Maximum keys per API request (pagination page size).

        Yields:
            Dicts with ``Key``, ``Size``, ``LastModified``, ``ETag`` etc.
        """
        bucket = repository
        full_prefix = f"{ref}/{prefix}" if prefix else f"{ref}/"
        logger.info("ListObjectsV2 s3://%s/%s*", bucket, full_prefix)

        paginator = self._s3.get_paginator("list_objects_v2")
        pages = paginator.paginate(
            Bucket=bucket,
            Prefix=full_prefix,
            Delimiter=delimiter,
            PaginationConfig={"PageSize": max_keys},
        )
        for page in pages:
            for obj in page.get("Contents", []):
                yield obj
