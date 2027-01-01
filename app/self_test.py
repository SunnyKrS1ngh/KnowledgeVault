"""Self-test for packaged builds (offscreen, isolated temp data)."""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

from app.config import AppConfig, ConfigManager
from app.resources import icon_path


def run_self_test() -> int:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    with tempfile.TemporaryDirectory(prefix="kd_selftest_") as raw:
        tmp = Path(raw)
        cfg_path = tmp / "config.json"
        ConfigManager(cfg_path).save(AppConfig(data_dir=str(tmp / "data")))

        from app.application import create_application

        app, window = create_application(
            [sys.argv[0]],
            config_manager=ConfigManager(cfg_path),
            show_first_run=False,
        )
        try:
            assert cfg_path.exists(), "Config was not persisted"
            loaded = ConfigManager(cfg_path).load()
            assert Path(loaded.data_dir) == tmp / "data", "Data dir not persisted"
            assert icon_path().exists(), "Bundled icon missing"
            assert not window.windowIcon().isNull(), "Window icon not loaded"
            window.refresh_all()
            print("KnowledgeDrop self-test OK")
            print("  config:", cfg_path)
            print("  data:", loaded.data_dir)
            print("  icon:", icon_path())
            return 0
        finally:
            window._quitting = True
            window.close()
            app.processEvents()
            # Release the log file handle before TemporaryDirectory cleanup on Windows.
            import logging
            logger = logging.getLogger("knowledgedrop")
            for handler in list(logger.handlers):
                if isinstance(handler, logging.FileHandler):
                    logger.removeHandler(handler)
                    handler.close()
