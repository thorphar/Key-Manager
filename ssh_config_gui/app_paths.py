"""Persisted file-location preferences."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSettings

from ssh_config_gui.aws_config_io import default_aws_config_path, default_aws_credentials_path
from ssh_config_gui.config_io import default_config_path

SSH_CONFIG_PATH_KEY = "paths/ssh_config"
AWS_CONFIG_PATH_KEY = "paths/aws_config"
AWS_CREDENTIALS_PATH_KEY = "paths/aws_credentials"


def _read_path(settings: QSettings, key: str, fallback: Path) -> Path:
    value = settings.value(key, "")
    if isinstance(value, str) and value.strip():
        return Path(value).expanduser()
    return fallback


def load_ssh_config_path(settings: QSettings, override: Path | None = None) -> Path:
    if override is not None:
        return override.expanduser()
    return _read_path(settings, SSH_CONFIG_PATH_KEY, default_config_path())


def load_aws_config_path(settings: QSettings, override: Path | None = None) -> Path:
    if override is not None:
        return override.expanduser()
    return _read_path(settings, AWS_CONFIG_PATH_KEY, default_aws_config_path())


def load_aws_credentials_path(settings: QSettings, override: Path | None = None) -> Path:
    if override is not None:
        return override.expanduser()
    return _read_path(settings, AWS_CREDENTIALS_PATH_KEY, default_aws_credentials_path())


def save_file_paths(
    settings: QSettings,
    *,
    ssh_config: Path,
    aws_config: Path,
    aws_credentials: Path,
) -> None:
    settings.setValue(SSH_CONFIG_PATH_KEY, str(ssh_config.expanduser()))
    settings.setValue(AWS_CONFIG_PATH_KEY, str(aws_config.expanduser()))
    settings.setValue(AWS_CREDENTIALS_PATH_KEY, str(aws_credentials.expanduser()))


def paths_equal(a: Path, b: Path) -> bool:
    return str(a.expanduser()) == str(b.expanduser())
