"""Configuration management.

Stores a small JSON config in the user's app-data directory. The actual
knowledge data (Inbox/Knowledge/Attachments/database) lives in `data_dir`,
which is user-configurable and defaults to ~/Documents/KnowledgeDrop.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any

from app.constants import APP_NAME


def _default_data_dir() -> Path:
    # Prefer Documents on Windows; fall back to home.
    home = Path.home()
    documents = home / "Documents"
    base = documents if documents.exists() else home
    return base / APP_NAME


def _config_dir() -> Path:
    appdata = os.environ.get("APPDATA")
    if appdata:
        return Path(appdata) / APP_NAME
    # Non-Windows fallback / safety
    xdg = os.environ.get("XDG_CONFIG_HOME")
    if xdg:
        return Path(xdg) / APP_NAME.lower()
    return Path.home() / f".{APP_NAME.lower()}"


@dataclass
class AppConfig:
    data_dir: str

    @classmethod
    def default(cls) -> "AppConfig":
        return cls(data_dir=str(_default_data_dir()))

    def data_path(self) -> Path:
        return Path(self.data_dir).expanduser()


class ConfigManager:
    def __init__(self, config_path: Path | None = None) -> None:
        self.config_path = config_path or (_config_dir() / "config.json")

    def load(self) -> AppConfig:
        if not self.config_path.exists():
            cfg = AppConfig.default()
            self.save(cfg)
            return cfg
        try:
            raw = json.loads(self.config_path.read_text(encoding="utf-8"))
        except Exception:
            # Corrupt config: back it up and fall back to defaults.
            backup = self.config_path.with_suffix(".json.broken")
            try:
                self.config_path.replace(backup)
            except Exception:
                pass
            cfg = AppConfig.default()
            self.save(cfg)
            return cfg
        data_dir = raw.get("data_dir")
        if not isinstance(data_dir, str) or not data_dir.strip():
            data_dir = str(_default_data_dir())
        cfg = AppConfig(data_dir=data_dir)
        # Ensure any new keys are persisted.
        self.save(cfg)
        return cfg

    def save(self, config: AppConfig) -> None:
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        payload: dict[str, Any] = asdict(config)
        tmp = self.config_path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self.config_path)

    def update_data_dir(self, new_dir: str) -> AppConfig:
        cfg = AppConfig(data_dir=new_dir)
        self.save(cfg)
        return cfg
