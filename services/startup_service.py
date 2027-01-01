"""Windows startup (HKCU Run) integration.

Optional and user-level only. No admin rights required.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

from app.constants import APP_NAME
from services.logging_service import get_logger

log = get_logger()

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def _is_windows() -> bool:
    return sys.platform.startswith("win")


def get_launch_command() -> str:
    """Return a command suitable for HKCU Run."""
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}"'
    # Development mode: use pythonw if available to avoid console window.
    exe = Path(sys.executable)
    pythonw = exe.with_name("pythonw.exe")
    launcher = pythonw if pythonw.exists() else exe
    main_py = Path(__file__).resolve().parents[1] / "main.py"
    return f'"{launcher}" "{main_py}"'


def is_startup_enabled() -> bool:
    if not _is_windows():
        return False
    try:
        import winreg  # type: ignore

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_READ) as key:
            value, _ = winreg.QueryValueEx(key, APP_NAME)
        return bool(value)
    except FileNotFoundError:
        return False
    except OSError:
        return False


def set_startup_enabled(enabled: bool) -> None:
    if not _is_windows():
        log.warning("Startup setting is only supported on Windows.")
        return
    import winreg  # type: ignore

    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
        if enabled:
            cmd = get_launch_command()
            winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, cmd)
            log.info("Enabled startup: %s", cmd)
        else:
            try:
                winreg.DeleteValue(key, APP_NAME)
                log.info("Disabled startup")
            except FileNotFoundError:
                pass
