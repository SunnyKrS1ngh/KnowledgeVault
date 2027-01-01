"""Resolve bundled resources in both source and PyInstaller frozen modes."""
from __future__ import annotations

import sys
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from PySide6.QtGui import QIcon

SOURCE_ROOT = Path(__file__).resolve().parent.parent


def resource_path(relative: str) -> Path:
    """Return an existing path to a bundled resource (frozen or source)."""
    meipass = getattr(sys, "_MEIPASS", None)
    candidates: list[Path] = []
    if meipass:
        candidates.append(Path(meipass) / relative)
    candidates.append(SOURCE_ROOT / relative)
    candidates.append(Path.cwd() / relative)
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return candidates[0]


def icon_path() -> Path:
    return resource_path("resources/icons/knowledgedrop.ico")


def app_icon() -> "QIcon":
    from PySide6.QtGui import QIcon

    path = icon_path()
    return QIcon(str(path)) if path.exists() else QIcon()
