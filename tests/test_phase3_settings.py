"""Phase 3 tests for settings/hotkey parsing."""
from __future__ import annotations

from pathlib import Path

from app.config import AppConfig, ConfigManager
from services.hotkey_service import parse_hotkey


def test_config_roundtrip_preserves_phase3_fields(tmp_path: Path) -> None:
    manager = ConfigManager(config_path=tmp_path / "config.json")
    cfg = manager.load()
    assert cfg.global_hotkey_enabled is False
    assert cfg.minimize_to_tray is True

    updated = manager.update(
        global_hotkey_enabled=True,
        global_hotkey="Ctrl+Alt+N",
        minimize_to_tray=False,
        start_minimized=True,
        launch_at_startup=True,
    )
    assert updated.global_hotkey_enabled is True
    assert updated.global_hotkey == "Ctrl+Alt+N"

    reloaded = manager.load()
    assert reloaded.global_hotkey_enabled is True
    assert reloaded.global_hotkey == "Ctrl+Alt+N"
    assert reloaded.minimize_to_tray is False
    assert reloaded.start_minimized is True
    assert reloaded.launch_at_startup is True


def test_update_data_dir_preserves_other_settings(tmp_path: Path) -> None:
    manager = ConfigManager(config_path=tmp_path / "config.json")
    manager.update(global_hotkey_enabled=True, global_hotkey="Ctrl+Shift+H")
    updated = manager.update_data_dir(str(tmp_path / "data2"))
    assert updated.data_dir.endswith("data2")
    assert updated.global_hotkey_enabled is True
    assert updated.global_hotkey == "Ctrl+Shift+H"


def test_parse_hotkey_normalizes() -> None:
    b = parse_hotkey("ctrl+shift+k")
    assert b.display == "Ctrl+Shift+K"
    assert b.modifiers != 0
    assert b.vk != 0


def test_parse_hotkey_rejects_invalid() -> None:
    for bad in ["", "K", "Ctrl+", "Ctrl+Shift+"]:
        try:
            parse_hotkey(bad)
            assert False, f"Expected error for {bad!r}"
        except Exception:
            pass
