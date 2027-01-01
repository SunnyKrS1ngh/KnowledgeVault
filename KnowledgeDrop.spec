# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for a single-file, windowed Windows build.

Build with: uv run --extra build pyinstaller --noconfirm --clean KnowledgeDrop.spec
"""
from pathlib import Path

ROOT = Path(SPECPATH)
ICON = str(ROOT / "resources" / "icons" / "knowledgedrop.ico")

a = Analysis(
    [str(ROOT / "main.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=[
        (str(ROOT / "resources" / "icons" / "knowledgedrop.ico"), "resources/icons"),
        (str(ROOT / "resources" / "icons" / "knowledgedrop.png"), "resources/icons"),
    ],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="KnowledgeDrop",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=ICON,
)
