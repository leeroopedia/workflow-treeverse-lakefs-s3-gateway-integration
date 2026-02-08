"""
lakeFS REST API client for version-control operations.

The S3 gateway handles data I/O (reads and writes) but does not expose
Git-like operations such as commit, merge, or branch management.  Those
are performed through the lakeFS REST API, wrapped here.
"""

import logging
from typing import Any

import requests

logger = logging.getLogger(__name__)


class LakeFSVersionControl:
    """Perform lakeFS version-control operations via the REST API.

    Args:
        endpoint: lakeFS server URL (e.g. ``http://localhost:8000``).
        access_key_id: lakeFS access key ID.
        secret_access_key: lakeFS secret access key.

    Example::

        vc = LakeFSVersionControl(
            endpoint="http://localhost:8000",
            access_key_id="AKIAIOSFODNN7EXAMPLE",
            secret_access_key="wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY",
        )
        vc.commit("my-repo", "dev", message="Add daily ingest data")
        vc.merge("my-repo", source_ref="dev", dest_branch="main")
    """

    def __init__(
        self,
        endpoint: str,
        access_key_id: str,
        secret_access_key: str,
    ) -> None:
        self._base_url = endpoint.rstrip("/") + "/api/v1"
        self._session = requests.Session()
        self._session.auth = (access_key_id, secret_access_key)
        self._session.headers.update({"Content-Type": "application/json"})

    @classmethod
    def from_config(cls, config: dict[str, Any]) -> "LakeFSVersionControl":
        """Construct from a parsed config dictionary.

        Args:
            config: Dictionary as returned by :func:`src.utils.config.load_config`.
        """
        lakefs_cfg = config["lakefs"]
        return cls(
            endpoint=lakefs_cfg["endpoint"],
            access_key_id=lakefs_cfg["access_key_id"],
            secret_access_key=lakefs_cfg["secret_access_key"],
        )

    # ------------------------------------------------------------------
    # Repository operations
    # ------------------------------------------------------------------

    def create_repository(
        self,
        name: str,
        storage_namespace: str,
        default_branch: str = "main",
    ) -> dict[str, Any]:
        """Create a new lakeFS repository.

        Args:
            name: Repository name (must be unique).
            storage_namespace: Backing object-store URI
                (e.g. ``s3://bucket/path``).
            default_branch: Name of the default branch.

        Returns:
            Repository metadata dict.
        """
        url = f"{self._base_url}/repositories"
        payload = {
            "name": name,
            "storage_namespace": storage_namespace,
            "default_branch": default_branch,
        }
        logger.info("Creating repository '%s' (ns=%s)", name, storage_namespace)
        resp = self._session.post(url, json=payload)
        resp.raise_for_status()
        return resp.json()

    def get_repository(self, repository: str) -> dict[str, Any]:
        """Get repository metadata.

        Args:
            repository: Repository name.

        Returns:
            Repository metadata dict.
        """
        url = f"{self._base_url}/repositories/{repository}"
        resp = self._session.get(url)
        resp.raise_for_status()
        return resp.json()

    # ------------------------------------------------------------------
    # Branch operations
    # ------------------------------------------------------------------

    def create_branch(
        self,
        repository: str,
        name: str,
        source: str = "main",
    ) -> str:
        """Create a new branch.

        Args:
            repository: Repository name.
            name: New branch name.
            source: Source branch or commit to branch from.

        Returns:
            The new branch reference string.
        """
        url = f"{self._base_url}/repositories/{repository}/branches"
        payload = {"name": name, "source": source}
        logger.info("Creating branch '%s' from '%s' in repo '%s'", name, source, repository)
        resp = self._session.post(url, json=payload)
        resp.raise_for_status()
        return resp.json()

    # ------------------------------------------------------------------
    # Commit operations
    # ------------------------------------------------------------------

    def commit(
        self,
        repository: str,
        branch: str,
        message: str,
        metadata: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        """Commit staged changes on a branch.

        All objects written through the S3 gateway are automatically staged.
        This method finalises those changes into a versioned commit.

        Args:
            repository: Repository name.
            branch: Branch to commit on.
            message: Commit message.
            metadata: Optional key/value metadata to attach to the commit.

        Returns:
            Commit object dict with ``id``, ``message``, ``creation_date``, etc.
        """
        url = f"{self._base_url}/repositories/{repository}/branches/{branch}/commits"
        payload: dict[str, Any] = {"message": message}
        if metadata:
            payload["metadata"] = metadata
        logger.info("Committing on %s/%s: %s", repository, branch, message)
        resp = self._session.post(url, json=payload)
        resp.raise_for_status()
        return resp.json()

    # ------------------------------------------------------------------
    # Diff operations
    # ------------------------------------------------------------------

    def diff(
        self,
        repository: str,
        left_ref: str,
        right_ref: str,
    ) -> list[dict[str, Any]]:
        """Compare two refs and return the list of differences.

        Args:
            repository: Repository name.
            left_ref: Source reference (branch, tag, or commit).
            right_ref: Destination reference.

        Returns:
            List of diff entry dicts with ``type``, ``path``, ``size_bytes``.
        """
        url = (
            f"{self._base_url}/repositories/{repository}"
            f"/refs/{left_ref}/diff/{right_ref}"
        )
        logger.info("Diff %s/%s..%s", repository, left_ref, right_ref)
        resp = self._session.get(url)
        resp.raise_for_status()
        return resp.json().get("results", [])

    # ------------------------------------------------------------------
    # Merge operations
    # ------------------------------------------------------------------

    def merge(
        self,
        repository: str,
        source_ref: str,
        dest_branch: str,
        message: str | None = None,
        strategy: str | None = None,
    ) -> dict[str, Any]:
        """Merge a source ref into a destination branch.

        Args:
            repository: Repository name.
            source_ref: Source branch or commit.
            dest_branch: Destination branch to merge into.
            message: Optional merge commit message.
            strategy: Conflict resolution strategy
                (``source-wins`` or ``dest-wins``).

        Returns:
            Merge result dict with ``reference`` key.
        """
        url = (
            f"{self._base_url}/repositories/{repository}"
            f"/refs/{source_ref}/merge/{dest_branch}"
        )
        payload: dict[str, Any] = {}
        if message:
            payload["message"] = message
        if strategy:
            payload["strategy"] = strategy
        logger.info("Merging %s → %s in %s", source_ref, dest_branch, repository)
        resp = self._session.post(url, json=payload)
        resp.raise_for_status()
        return resp.json()

    # ------------------------------------------------------------------
    # Tag operations
    # ------------------------------------------------------------------

    def create_tag(
        self,
        repository: str,
        tag_id: str,
        ref: str,
    ) -> str:
        """Create a tag pointing at a specific commit.

        Args:
            repository: Repository name.
            tag_id: Tag name.
            ref: Commit ID or branch head to tag.

        Returns:
            Tag reference string.
        """
        url = f"{self._base_url}/repositories/{repository}/tags"
        payload = {"id": tag_id, "ref": ref}
        logger.info("Creating tag '%s' → '%s' in '%s'", tag_id, ref, repository)
        resp = self._session.post(url, json=payload)
        resp.raise_for_status()
        return resp.json()
