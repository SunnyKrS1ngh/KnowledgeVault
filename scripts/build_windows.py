"""Build the portable Windows distribution of KnowledgeDrop.

Run: uv run python scripts/build_windows.py

Produces:
  dist/KnowledgeDrop.exe
  dist/KnowledgeDrop-Portable.zip
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
EXE = DIST / "KnowledgeDrop.exe"
PORTABLE_DIR = DIST / "KnowledgeDrop-Portable"
ZIP_PATH = DIST / "KnowledgeDrop-Portable.zip"

PORTABLE_README = """KnowledgeDrop (Portable Windows build)
=====================================

No Python installation required. Run KnowledgeDrop.exe directly.

First launch:
  - A short setup dialog lets you pick where your knowledge is stored
    (default: %USERPROFILE%\\Documents\\KnowledgeDrop) and choose desktop options.
  - Settings are saved to %APPDATA%\\KnowledgeDrop\\config.json, so the executable
    can be moved to another folder without losing your configuration or notes.

To move everything to another PC:
  - Copy your chosen data folder (Inbox, Knowledge, Attachments, database.sqlite).
  - In Settings on the new PC, point the data directory to the copied folder.

Self-test (optional):
  KnowledgeDrop.exe --self-test

Original captured content is always preserved. Organisation moves require approval.
"""


def run(cmd: list[str], *, cwd: Path, env: dict[str, str] | None = None) -> None:
    print("+", " ".join(cmd), flush=True)
    subprocess.run(cmd, cwd=cwd, env=env, check=True)


def main() -> int:
    if sys.platform != "win32":
        print("This build script targets Windows.", file=sys.stderr)
        return 1

    DIST.mkdir(exist_ok=True)
    # Build via uv so the pyinstaller extra is available without changing dev deps.
    run(["uv", "run", "--extra", "build", "pyinstaller", "--noconfirm", "--clean", "KnowledgeDrop.spec"], cwd=ROOT)
    if not EXE.exists():
        print(f"Expected executable not found: {EXE}", file=sys.stderr)
        return 1

    # Verify the packaged executable boots with isolated environment.
    with tempfile.TemporaryDirectory(prefix="kd_buildtest_") as raw:
        env = os.environ.copy()
        env["APPDATA"] = str(Path(raw) / "appdata")
        env["QT_QPA_PLATFORM"] = "offscreen"
        run([str(EXE), "--self-test"], cwd=ROOT, env=env)

    if PORTABLE_DIR.exists():
        shutil.rmtree(PORTABLE_DIR)
    PORTABLE_DIR.mkdir()
    shutil.copy2(EXE, PORTABLE_DIR / EXE.name)
    (PORTABLE_DIR / "README.txt").write_text(PORTABLE_README, encoding="utf-8")

    if ZIP_PATH.exists():
        ZIP_PATH.unlink()
    with zipfile.ZipFile(ZIP_PATH, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for file in PORTABLE_DIR.iterdir():
            zf.write(file, arcname=f"KnowledgeDrop-Portable/{file.name}")

    size_mb = ZIP_PATH.stat().st_size / (1024 * 1024)
    print(f"Built {ZIP_PATH} ({size_mb:.1f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
