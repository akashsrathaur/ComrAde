"""Configuration paths and directory management for ComrAde."""

from __future__ import annotations

import os
from pathlib import Path


class ConfigurationError(Exception):
    """Raised when configuration directory cannot be created or accessed."""
    pass


def _get_comrade_home() -> Path:
    """Get the ComrAde home directory, respecting environment variables."""
    # Priority: COMRADE_HOME > XDG_DATA_HOME > ~/.comrade
    if env := os.environ.get("COMRADE_HOME"):
        return Path(env).expanduser()
    if xdg := os.environ.get("XDG_DATA_HOME"):
        return Path(xdg).expanduser() / "comrade"
    return Path.home() / ".comrade"


def _get_config_dir() -> Path:
    """Get the configuration directory."""
    return _get_comrade_home() / "config"


def _get_cache_dir() -> Path:
    """Get the cache directory."""
    return _get_comrade_home() / "cache"


def _get_data_dir() -> Path:
    """Get the data directory."""
    return _get_comrade_home() / "data"


def get_config_dir() -> Path:
    """Get the configuration directory (public API)."""
    return _get_config_dir()


def get_cache_dir() -> Path:
    """Get the cache directory (public API)."""
    return _get_cache_dir()


def get_data_dir() -> Path:
    """Get the data directory (public API)."""
    return _get_data_dir()


def get_config_path() -> Path:
    """Get the main config.toml path."""
    return get_config_dir() / "config.toml"


def ensure_directories() -> None:
    """Create all required directories with restrictive permissions."""
    for dir_path in [get_config_dir(), get_cache_dir(), get_data_dir()]:
        dir_path.mkdir(parents=True, exist_ok=True, mode=0o700)
    
    # Subdirectories
    (get_config_dir() / "skills").mkdir(exist_ok=True, mode=0o700)
    (get_config_dir() / "prompts" / "personas").mkdir(parents=True, exist_ok=True, mode=0o700)
    (get_data_dir() / "digests").mkdir(parents=True, exist_ok=True, mode=0o700)
    (get_data_dir() / "screenshots").mkdir(parents=True, exist_ok=True, mode=0o700)
    (get_cache_dir() / "models").mkdir(parents=True, exist_ok=True, mode=0o700)


# Default paths for common files
DEFAULT_CONFIG_PATH = get_config_path()
DEFAULT_MEMORY_FACTS_PATH = get_data_dir() / "memory_facts.jsonl"
DEFAULT_MEMORY_DB_PATH = get_data_dir() / "memory.db"
DEFAULT_TELEMETRY_DB_PATH = get_data_dir() / "telemetry.db"
DEFAULT_AUDIT_DB_PATH = get_data_dir() / "audit.db"
DEFAULT_SESSIONS_DB_PATH = get_data_dir() / "sessions.db"
DEFAULT_SCHEDULER_DB_PATH = get_data_dir() / "scheduler.db"
DEFAULT_ANON_ID_PATH = get_config_dir() / "anon_id"
DEFAULT_VAULT_KEY_PATH = get_config_dir() / ".vault_key"
DEFAULT_SKILLS_DIR = get_config_dir() / "skills"
DEFAULT_OPERATORS_DIR = get_config_dir() / "operators"
DEFAULT_PROMPTS_DIR = get_config_dir() / "prompts"
DEFAULT_PERSONAS_DIR = get_config_dir() / "prompts" / "personas"
DEFAULT_DIGESTS_DIR = get_data_dir() / "digests"
DEFAULT_SCREENSHOTS_DIR = get_data_dir() / "screenshots"

__all__ = [
    "ConfigurationError",
    "get_config_dir",
    "get_cache_dir", 
    "get_data_dir",
    "get_config_path",
    "ensure_directories",
    "DEFAULT_CONFIG_PATH",
    "DEFAULT_MEMORY_FACTS_PATH",
    "DEFAULT_MEMORY_DB_PATH",
    "DEFAULT_TELEMETRY_DB_PATH",
    "DEFAULT_AUDIT_DB_PATH",
    "DEFAULT_SESSIONS_DB_PATH",
    "DEFAULT_SCHEDULER_DB_PATH",
    "DEFAULT_ANON_ID_PATH",
    "DEFAULT_VAULT_KEY_PATH",
    "DEFAULT_SKILLS_DIR",
    "DEFAULT_OPERATORS_DIR",
    "DEFAULT_PROMPTS_DIR",
    "DEFAULT_PERSONAS_DIR",
    "DEFAULT_DIGESTS_DIR",
    "DEFAULT_SCREENSHOTS_DIR",
]