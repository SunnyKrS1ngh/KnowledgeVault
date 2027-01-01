"""Windows global hotkey support (optional).

Uses Win32 RegisterHotKey via ctypes and a Qt native event filter.
No AutoHotkey required. Best-effort: failures are reported but do not break the app.
"""
from __future__ import annotations

import sys
from dataclasses import dataclass
from typing import Callable, Optional

from services.logging_service import get_logger

log = get_logger()

WM_HOTKEY = 0x0312

# Modifier flags (Win32)
MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008
MOD_NOREPEAT = 0x4000

# Common virtual keys
VK_MAP: dict[str, int] = {
    **{chr(c): c for c in range(ord("A"), ord("Z") + 1)},
    **{str(d): ord(str(d)) for d in range(0, 10)},
    **{f"F{i}": 0x6F + i for i in range(1, 13)},  # F1=0x70
    "SPACE": 0x20,
    "TAB": 0x09,
    "ENTER": 0x0D,
    "RETURN": 0x0D,
    "ESC": 0x1B,
    "ESCAPE": 0x1B,
    "UP": 0x26,
    "DOWN": 0x28,
    "LEFT": 0x25,
    "RIGHT": 0x27,
    "INSERT": 0x2D,
    "DELETE": 0x2E,
    "HOME": 0x24,
    "END": 0x23,
    "PAGEUP": 0x21,
    "PAGEDOWN": 0x22,
}


@dataclass
class HotkeyBinding:
    modifiers: int
    vk: int
    display: str


def parse_hotkey(text: str) -> HotkeyBinding:
    raw = (text or "").strip()
    if not raw:
        raise ValueError("Hotkey is empty.")
    parts = [p.strip() for p in raw.replace("+", " ").split() if p.strip()]
    if not parts:
        raise ValueError("Hotkey is empty.")

    modifiers = 0
    key_part: Optional[str] = None
    for part in parts:
        upper = part.upper()
        if upper in {"CTRL", "CONTROL"}:
            modifiers |= MOD_CONTROL
        elif upper == "SHIFT":
            modifiers |= MOD_SHIFT
        elif upper == "ALT":
            modifiers |= MOD_ALT
        elif upper in {"WIN", "WINDOWS", "META", "SUPER"}:
            modifiers |= MOD_WIN
        else:
            if key_part is not None:
                raise ValueError(f"Multiple keys specified in hotkey: {raw}")
            key_part = upper

    if key_part is None:
        raise ValueError(f"No key specified in hotkey: {raw}")
    if modifiers == 0:
        raise ValueError("Global hotkey must include at least one modifier (Ctrl/Alt/Shift/Win).")

    vk = VK_MAP.get(key_part)
    if vk is None and len(key_part) == 1:
        vk = ord(key_part)
    if vk is None:
        raise ValueError(f"Unsupported hotkey key: {key_part}")

    # Build normalized display.
    display_parts: list[str] = []
    if modifiers & MOD_CONTROL:
        display_parts.append("Ctrl")
    if modifiers & MOD_SHIFT:
        display_parts.append("Shift")
    if modifiers & MOD_ALT:
        display_parts.append("Alt")
    if modifiers & MOD_WIN:
        display_parts.append("Win")
    display_parts.append(key_part.upper())
    return HotkeyBinding(modifiers=modifiers, vk=vk, display="+".join(display_parts))


def _is_windows() -> bool:
    return sys.platform.startswith("win")


class GlobalHotkeyManager:
    """Registers a single global hotkey on Windows and invokes a callback."""

    def __init__(self, callback: Callable[[], None]) -> None:
        self.callback = callback
        self._hotkey_id = 1
        self._registered = False
        self._binding: Optional[HotkeyBinding] = None
        self._filter = None
        self._app = None

    @property
    def is_registered(self) -> bool:
        return self._registered

    @property
    def binding(self) -> Optional[HotkeyBinding]:
        return self._binding

    def register(self, hotkey: str) -> tuple[bool, str]:
        if not _is_windows():
            return False, "Global hotkeys are only supported on Windows."

        try:
            from PySide6.QtCore import QAbstractNativeEventFilter, QAbstractEventDispatcher
            from PySide6.QtWidgets import QApplication
            import ctypes
            from ctypes import wintypes
        except Exception as e:
            return False, f"Hotkey support unavailable: {e}"

        try:
            binding = parse_hotkey(hotkey)
        except Exception as e:
            return False, str(e)

        self.unregister()

        user32 = ctypes.windll.user32
        # MOD_NOREPEAT avoids repeated events when key is held.
        modifiers = binding.modifiers | MOD_NOREPEAT
        ok = bool(user32.RegisterHotKey(None, self._hotkey_id, modifiers, binding.vk))
        if not ok:
            err = ctypes.get_last_error()
            if err == 1409:  # ERROR_HOTKEY_ALREADY_REGISTERED
                return False, f"Hotkey {binding.display} is already registered by another application."
            return False, f"Could not register hotkey {binding.display} (Windows error {err})."

        manager = self

        class _Filter(QAbstractNativeEventFilter):
            def nativeEventFilter(self, eventType, message):  # noqa: N802
                try:
                    if eventType not in ("windows_generic_MSG", "windows_dispatcher_MSG"):
                        return False, 0
                    msg = wintypes.MSG.from_address(int(message))
                    if msg.message == WM_HOTKEY and int(msg.wParam) == manager._hotkey_id:
                        log.info("Global hotkey triggered")
                        try:
                            manager.callback()
                        except Exception:
                            log.exception("Hotkey callback failed")
                        return False, 0
                except Exception:
                    # Never break Qt event dispatch.
                    return False, 0
                return False, 0

        self._filter = _Filter()
        self._app = QApplication.instance()
        dispatcher = QAbstractEventDispatcher.instance()
        if dispatcher is None and self._app is None:
            user32.UnregisterHotKey(None, self._hotkey_id)
            return False, "Qt event dispatcher is not available."

        # Install on application.
        if self._app is not None:
            self._app.installNativeEventFilter(self._filter)
        else:
            # Fallback: should not normally happen.
            user32.UnregisterHotKey(None, self._hotkey_id)
            return False, "QApplication instance is not available."

        self._registered = True
        self._binding = binding
        log.info("Registered global hotkey: %s", binding.display)
        return True, f"Registered {binding.display}"

    def unregister(self) -> None:
        if not _is_windows():
            self._registered = False
            self._binding = None
            return
        try:
            import ctypes
            user32 = ctypes.windll.user32
            if self._registered:
                user32.UnregisterHotKey(None, self._hotkey_id)
        except Exception:
            pass

        try:
            if self._app is not None and self._filter is not None:
                self._app.removeNativeEventFilter(self._filter)
        except Exception:
            pass

        self._registered = False
        self._binding = None
        self._filter = None
