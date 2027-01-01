"""Phase 5 tests: bundled resources, config persistence, first-run setup, self-test."""
from __future__ import annotations

import os
import sys
from pathlib import Path

from app.config import AppConfig, ConfigManager
from app.resources import app_icon, icon_path, resource_path


def test_icon_resource_resolves_in_source_mode(monkeypatch) -> None:
    from PySide6.QtWidgets import QApplication

    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    assert icon_path().exists()
    assert icon_path().suffix.lower() == ".ico"
    assert resource_path("resources/icons/knowledgedrop.png").exists()
    QApplication.instance() or QApplication([])
    assert not app_icon().isNull()


def test_config_persistence_survives_reload(tmp_path: Path) -> None:
    cfg_file = tmp_path / "config.json"
    manager = ConfigManager(cfg_file)
    assert manager.config_path.exists() is False  # first-run detection signal

    manager.save(AppConfig(data_dir=str(tmp_path / "knowledge")))
    assert cfg_file.exists() is True

    updated = manager.update(minimize_to_tray=False, ai_enabled=True, ollama_model="qwen2.5:3b-instruct")
    reloaded = ConfigManager(cfg_file).load()
    assert reloaded.data_dir == str(tmp_path / "knowledge")
    assert reloaded.minimize_to_tray is False
    assert reloaded.ai_enabled is True
    assert reloaded.ollama_model == "qwen2.5:3b-instruct"


def test_self_test_runs_offscreen(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    monkeypatch.setenv("APPDATA", str(tmp_path / "appdata"))
    from app.self_test import run_self_test

    assert run_self_test() == 0
