"""KnowledgeDrop entry point."""
from __future__ import annotations

import sys
from pathlib import Path

# Ensure project root is importable when launched from another working directory.
ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.application import run  # noqa: E402


if __name__ == "__main__":
    raise SystemExit(run())
