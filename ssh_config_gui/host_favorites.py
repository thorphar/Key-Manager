"""Persisted SSH host favorites."""

from __future__ import annotations

from PySide6.QtCore import QSettings

FAVORITES_KEY = "ssh/favorite_hosts"
FAVORITES_ONLY_KEY = "ssh/favorites_only"


def load_favorite_hosts(settings: QSettings | None = None) -> set[str]:
    store = settings if settings is not None else QSettings()
    value = store.value(FAVORITES_KEY, [])
    if isinstance(value, str):
        return {part.strip() for part in value.split(",") if part.strip()}
    if isinstance(value, list):
        return {str(item).strip() for item in value if str(item).strip()}
    return set()


def save_favorite_hosts(favorites: set[str], settings: QSettings | None = None) -> None:
    store = settings if settings is not None else QSettings()
    store.setValue(FAVORITES_KEY, sorted(favorites))


def load_favorites_only(settings: QSettings | None = None) -> bool:
    store = settings if settings is not None else QSettings()
    value = store.value(FAVORITES_ONLY_KEY, False)
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.lower() in {"1", "true", "yes"}
    return bool(value)


def save_favorites_only(enabled: bool, settings: QSettings | None = None) -> None:
    store = settings if settings is not None else QSettings()
    store.setValue(FAVORITES_ONLY_KEY, enabled)
