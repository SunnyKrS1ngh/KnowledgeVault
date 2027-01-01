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
    minimize_to_tray: bool = True
    start_minimized: bool = False
    launch_at_startup: bool = False
    global_hotkey_enabled: bool = False
    global_hotkey: str = "Ctrl+Shift+K"
    # Phase 4 (optional, local-first)
    ai_enabled: bool = False
    ollama_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.2:3b"
    semantic_matching_enabled: bool = True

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

        defaults = AppConfig.default()
        data_dir = raw.get("data_dir", defaults.data_dir)
        if not isinstance(data_dir, str) or not data_dir.strip():
            data_dir = defaults.data_dir

        cfg = AppConfig(
            data_dir=data_dir,
            minimize_to_tray=bool(raw.get("minimize_to_tray", defaults.minimize_to_tray)),
            start_minimized=bool(raw.get("start_minimized", defaults.start_minimized)),
            launch_at_startup=bool(raw.get("launch_at_startup", defaults.launch_at_startup)),
            global_hotkey_enabled=bool(raw.get("global_hotkey_enabled", defaults.global_hotkey_enabled)),
            global_hotkey=str(raw.get("global_hotkey", defaults.global_hotkey) or defaults.global_hotkey),
            ai_enabled=bool(raw.get("ai_enabled", defaults.ai_enabled)),
            ollama_url=str(raw.get("ollama_url", defaults.ollama_url) or defaults.ollama_url),
            ollama_model=str(raw.get("ollama_model", defaults.ollama_model) or defaults.ollama_model),
            semantic_matching_enabled=bool(raw.get("semantic_matching_enabled", defaults.semantic_matching_enabled)),
        )
        # Ensure any new keys are persisted.
        self.save(cfg)
        return cfg

    def save(self, config: AppConfig) -> None:
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        payload: dict[str, Any] = asdict(config)
        tmp = self.config_path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self.config_path)

    def update(self, **changes: Any) -> AppConfig:
        cfg = self.load()
        for key, value in changes.items():
            if hasattr(cfg, key):
                setattr(cfg, key, value)
        self.save(cfg)
        return cfg

    def update_data_dir(self, new_dir: str) -> AppConfig:
        return self.update(data_dir=new_dir)
