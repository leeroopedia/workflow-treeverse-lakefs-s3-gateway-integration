"""
Configuration loader for the lakeFS S3 Gateway integration.

Reads YAML configuration files and merges them with environment variable
overrides for flexible deployment.
"""

import os
import logging
from pathlib import Path
from typing import Any

import yaml

logger = logging.getLogger(__name__)

_DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent.parent.parent / "config" / "default.yaml"


def load_config(config_path: str | None = None) -> dict[str, Any]:
    """Load configuration from a YAML file with environment variable overrides.

    Priority (highest to lowest):
        1. Environment variables (LAKEFS_ENDPOINT, LAKEFS_ACCESS_KEY_ID, etc.)
        2. Provided config file
        3. Built-in default config

    Args:
        config_path: Path to a YAML configuration file. If None, uses
            ``config/default.yaml``.

    Returns:
        Merged configuration dictionary.

    Raises:
        FileNotFoundError: If the specified config file does not exist.
    """
    path = Path(config_path) if config_path else _DEFAULT_CONFIG_PATH
    if not path.exists():
        raise FileNotFoundError(f"Configuration file not found: {path}")

    with open(path) as f:
        config = yaml.safe_load(f)

    _apply_env_overrides(config)
    return config


def _apply_env_overrides(config: dict[str, Any]) -> None:
    """Override configuration values with environment variables when set."""
    env_map = {
        "LAKEFS_ENDPOINT": ("lakefs", "endpoint"),
        "LAKEFS_ACCESS_KEY_ID": ("lakefs", "access_key_id"),
        "LAKEFS_SECRET_ACCESS_KEY": ("lakefs", "secret_access_key"),
        "LAKEFS_S3_USE_SSL": ("s3_gateway", "use_ssl"),
        "LAKEFS_S3_REGION": ("s3_gateway", "region"),
        "LAKEFS_REPO_NAME": ("repository", "name"),
        "LAKEFS_STORAGE_NAMESPACE": ("repository", "storage_namespace"),
        "LAKEFS_DEFAULT_BRANCH": ("repository", "default_branch"),
        "LAKEFS_LOG_LEVEL": ("logging", "level"),
    }

    for env_var, (section, key) in env_map.items():
        value = os.environ.get(env_var)
        if value is not None:
            if key == "use_ssl":
                value = value.lower() in ("true", "1", "yes")
            config.setdefault(section, {})[key] = value
            logger.debug("Override %s.%s from env %s", section, key, env_var)
