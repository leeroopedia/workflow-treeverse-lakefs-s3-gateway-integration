"""
S3 write operations through the lakeFS gateway.

Supports ``PutObject``, multipart uploads, ``CopyObject``, and
``DeleteObject`` — all routed through the lakeFS S3-compatible gateway.

Writes are staged on the target branch and remain uncommitted until an
explicit commit is made via the lakeFS REST API (see
:mod:`src.lakefs_api.version_control`).
"""

import io
import logging
import math
from typing import Any

from src.gateway.path_mapper import LakeFSPathMapper

logger = logging.getLogger(__name__)

# Minimum part size for S3 multipart uploads (5 MiB).
_MIN_PART_SIZE = 5 * 1024 * 1024


class S3DataWriter:
    """Write data to lakeFS branches through the S3 gateway.

    Args:
        s3_client: A boto3 S3 client configured for the lakeFS gateway.

    Example::

        writer = S3DataWriter(gateway.client)
        writer.put_object("my-repo", "dev", "data/file.csv", b"col1,col2\\n1,2\\n")
        writer.delete_object("my-repo", "dev", "data/old_file.csv")
    """

    def __init__(self, s3_client: Any) -> None:
        self._s3 = s3_client
        self._mapper = LakeFSPathMapper()

    def put_object(
        self,
        repository: str,
        branch: str,
        path: str,
        body: bytes | str,
        content_type: str = "application/octet-stream",
        metadata: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        """Upload an object to a branch via PutObject.

        Args:
            repository: lakeFS repository name.
            branch: Target branch (must be mutable — not a tag or commit).
            path: Destination object path within the branch.
            body: Object content (bytes or UTF-8 string).
            content_type: MIME type of the content.
            metadata: Optional user metadata key/value pairs.

        Returns:
            PutObject response dict containing ``ETag``, ``VersionId``, etc.
        """
        bucket, key = self._mapper.to_s3(repository, branch, path)
        if isinstance(body, str):
            body = body.encode("utf-8")
        logger.info("PutObject s3://%s/%s (%d bytes)", bucket, key, len(body))

        kwargs: dict[str, Any] = {
            "Bucket": bucket,
            "Key": key,
            "Body": body,
            "ContentType": content_type,
        }
        if metadata:
            kwargs["Metadata"] = metadata
        return self._s3.put_object(**kwargs)

    def multipart_upload(
        self,
        repository: str,
        branch: str,
        path: str,
        data: bytes | io.IOBase,
        part_size: int = _MIN_PART_SIZE,
        content_type: str = "application/octet-stream",
    ) -> dict[str, Any]:
        """Upload a large object using S3 multipart upload.

        Args:
            repository: lakeFS repository name.
            branch: Target branch.
            path: Destination object path.
            data: Object content as bytes or a readable stream.
            part_size: Size of each upload part in bytes (min 5 MiB).
            content_type: MIME type of the content.

        Returns:
            CompleteMultipartUpload response dict.

        Raises:
            ValueError: If ``part_size`` is less than 5 MiB.
        """
        if part_size < _MIN_PART_SIZE:
            raise ValueError(
                f"part_size must be >= {_MIN_PART_SIZE} bytes (5 MiB); got {part_size}"
            )

        bucket, key = self._mapper.to_s3(repository, branch, path)
        logger.info("Multipart upload s3://%s/%s (part_size=%d)", bucket, key, part_size)

        # If data is bytes, wrap in BytesIO for uniform streaming.
        if isinstance(data, bytes):
            data = io.BytesIO(data)

        # Initiate
        create_resp = self._s3.create_multipart_upload(
            Bucket=bucket, Key=key, ContentType=content_type,
        )
        upload_id = create_resp["UploadId"]
        logger.debug("Initiated multipart upload %s", upload_id)

        parts: list[dict[str, Any]] = []
        part_number = 1
        try:
            while True:
                chunk = data.read(part_size)
                if not chunk:
                    break
                resp = self._s3.upload_part(
                    Bucket=bucket,
                    Key=key,
                    UploadId=upload_id,
                    PartNumber=part_number,
                    Body=chunk,
                )
                parts.append({"ETag": resp["ETag"], "PartNumber": part_number})
                logger.debug("Uploaded part %d (%d bytes)", part_number, len(chunk))
                part_number += 1

            result = self._s3.complete_multipart_upload(
                Bucket=bucket,
                Key=key,
                UploadId=upload_id,
                MultipartUpload={"Parts": parts},
            )
            logger.info("Completed multipart upload %s (%d parts)", upload_id, len(parts))
            return result

        except Exception:
            logger.warning("Aborting multipart upload %s due to error", upload_id)
            self._s3.abort_multipart_upload(
                Bucket=bucket, Key=key, UploadId=upload_id,
            )
            raise

    def copy_object(
        self,
        repository: str,
        branch: str,
        source_ref: str,
        source_path: str,
        dest_path: str,
    ) -> dict[str, Any]:
        """Copy an object within or across branches.

        Args:
            repository: lakeFS repository name.
            branch: Destination branch.
            source_ref: Source branch/tag/commit.
            source_path: Source object path.
            dest_path: Destination object path on ``branch``.

        Returns:
            CopyObject response dict.
        """
        _, src_key = self._mapper.to_s3(repository, source_ref, source_path)
        dest_bucket, dest_key = self._mapper.to_s3(repository, branch, dest_path)
        copy_source = f"{repository}/{src_key}"
        logger.info("CopyObject %s → s3://%s/%s", copy_source, dest_bucket, dest_key)
        return self._s3.copy_object(
            Bucket=dest_bucket,
            Key=dest_key,
            CopySource=copy_source,
        )

    def delete_object(
        self,
        repository: str,
        branch: str,
        path: str,
    ) -> dict[str, Any]:
        """Delete an object from a branch.

        Args:
            repository: lakeFS repository name.
            branch: Target branch.
            path: Object path to delete.

        Returns:
            DeleteObject response dict.
        """
        bucket, key = self._mapper.to_s3(repository, branch, path)
        logger.info("DeleteObject s3://%s/%s", bucket, key)
        return self._s3.delete_object(Bucket=bucket, Key=key)

    def delete_objects(
        self,
        repository: str,
        branch: str,
        paths: list[str],
    ) -> dict[str, Any]:
        """Bulk-delete multiple objects from a branch.

        Args:
            repository: lakeFS repository name.
            branch: Target branch.
            paths: List of object paths to delete.

        Returns:
            DeleteObjects response dict with ``Deleted`` and ``Errors`` lists.
        """
        bucket = repository
        objects = [
            {"Key": self._mapper.to_s3(repository, branch, p)[1]}
            for p in paths
        ]
        logger.info("DeleteObjects s3://%s/ (%d objects)", bucket, len(objects))
        return self._s3.delete_objects(
            Bucket=bucket,
            Delete={"Objects": objects, "Quiet": False},
        )
