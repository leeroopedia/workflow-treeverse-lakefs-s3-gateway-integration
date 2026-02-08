"""
S3 Gateway client factory.

Creates a ``boto3`` S3 client configured to talk to the lakeFS S3-compatible
gateway instead of AWS S3.  Path-style addressing is enforced because lakeFS
does not support virtual-hosted-style bucket names.
"""

import logging
from typing import Any

import boto3
from botocore.config import Config as BotoConfig

logger = logging.getLogger(__name__)


class S3GatewayClient:
    """Thin wrapper that builds a boto3 S3 client pointed at the lakeFS gateway.

    Args:
        endpoint_url: Full URL of the lakeFS server (e.g. ``http://localhost:8000``).
        access_key_id: lakeFS access key ID.
        secret_access_key: lakeFS secret access key.
        region: AWS region placeholder (lakeFS ignores this).
        use_ssl: Whether the endpoint uses HTTPS.

    Example::

        gw = S3GatewayClient(
            endpoint_url="http://localhost:8000",
            access_key_id="AKIAIOSFODNN7EXAMPLE",
            secret_access_key="wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY",
        )
        s3 = gw.client
        s3.list_objects_v2(Bucket="my-repo", Prefix="main/")
    """

    def __init__(
        self,
        endpoint_url: str,
        access_key_id: str,
        secret_access_key: str,
        region: str = "us-east-1",
        use_ssl: bool = False,
    ) -> None:
        self._endpoint_url = endpoint_url.rstrip("/")
        self._access_key_id = access_key_id
        self._secret_access_key = secret_access_key
        self._region = region
        self._use_ssl = use_ssl
        self._client: Any | None = None

    @property
    def client(self) -> Any:
        """Return a lazily-initialised boto3 S3 client."""
        if self._client is None:
            self._client = self._create_client()
        return self._client

    def _create_client(self) -> Any:
        """Build the boto3 S3 client with lakeFS gateway configuration."""
        logger.info(
            "Connecting to lakeFS S3 gateway at %s (SSL=%s)",
            self._endpoint_url,
            self._use_ssl,
        )
        return boto3.client(
            "s3",
            endpoint_url=self._endpoint_url,
            aws_access_key_id=self._access_key_id,
            aws_secret_access_key=self._secret_access_key,
            region_name=self._region,
            config=BotoConfig(s3={"addressing_style": "path"}),
        )

    @classmethod
    def from_config(cls, config: dict[str, Any]) -> "S3GatewayClient":
        """Construct an :class:`S3GatewayClient` from a parsed config dict.

        Args:
            config: Dictionary as returned by :func:`src.utils.config.load_config`.

        Returns:
            Configured gateway client instance.
        """
        lakefs_cfg = config["lakefs"]
        gw_cfg = config.get("s3_gateway", {})
        return cls(
            endpoint_url=lakefs_cfg["endpoint"],
            access_key_id=lakefs_cfg["access_key_id"],
            secret_access_key=lakefs_cfg["secret_access_key"],
            region=gw_cfg.get("region", "us-east-1"),
            use_ssl=gw_cfg.get("use_ssl", False),
        )
