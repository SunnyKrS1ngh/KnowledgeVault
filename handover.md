# KnowledgeDrop Handover

This file is for future agents with no prior conversation context. Read it first, then read `plan.md`.

## Project summary

KnowledgeDrop is a local-first Windows desktop app (PySide6) for capturing information into an inbox, reviewing it, and organising it into a Markdown knowledge base. No browser, no local server, no cloud dependency.

- Spec: `plan.md` (treat as source of truth)
- Workspace: `C:\Users\prior\Desktop\projects\KnowledgeVault`
- Platform target: Windows desktop
- Package/env manager: `uv`
- Python: `>=3.10` in `pyproject.toml` (plan asked for 3.11+; `uv` resolved Python 3.11.16 in `.venv`)

## Current status

Phase 1, Phase 2, and Phase 3 are implemented and smoke-tested. Phase 4+ are **not implemented yet**.

### Phase 1 (done)
- Desktop app launches with `uv run python main.py` (PySide6, no server).
- Main window with sidebar: Inbox, Knowledge Base, Recently Organised, Settings.
- Inbox capture: drag/drop files, import dialog, clipboard paste dialog, text note dialog.
- Supported inputs: plain text, `.txt`, `.md/.markdown`, `.pdf`, images, other files.
- Persistence: SQLite metadata DB + Markdown inbox notes + copied attachments for binary files.
- Inbox UI: list (checkbox/title/type/captured/status), preview/edit title+content, save, delete with confirmation.
- Settings: data directory config (saved to config; restart to apply).
- Logging to console and `<data_dir>/logs/knowledgedrop.log`.

### Phase 2 (done)
- Category/topic management (DB-backed) with default seed structure (AI_ML, Software_Engineering, Programming, Research, Miscellaneous + topics).
- Category manager dialog (Settings -> "Manage Categories...") to add/rename/delete categories/topics and edit descriptions/keywords.
- "Organise Selected" button in Inbox.
- Classification engine (independent of GUI): `classification/classifier.py`
  - Hybrid heuristic: keyword/phrase matching + lightweight TF-IDF cosine similarity (stdlib only).
  - Configurable topic descriptions/keywords come from category records.
  - Confidence labels (high/medium/low), fallback to Miscellaneous/Other, manual review flagged.
  - Not semantic understanding.
- Organisation review dialog (`ui/organisation_view.py`): editable suggestions, confidence/destination/reason shown, explicit approval before move.
- Organisation service (`organisation/organiser.py`): approval-gated apply only; safe move (write target, commit DB, remove source; rollback target on DB failure); writes classification history.
- Knowledge Base / Recently Organised views show organised items.

### Phase 3 (done)
- System tray icon/menu (Show/Hide, Capture Clipboard Now, Quit).
- Minimize-to-tray on close (configurable; falls back to normal close if tray unavailable).
- Restore from tray (click/menu).
- Optional global clipboard-capture hotkey (Windows `RegisterHotKey` + Qt native event filter; no AutoHotkey). Configurable + enable/disable.
- Tray notifications for capture success/failure and settings/hotkey status.
- Optional launch-at-Windows-sign-in (HKCU Run registry, current user only).
- Settings UI expanded for minimize-to-tray, start minimized, launch at startup, global hotkey enable + hotkey string.
- Config schema extended (`app/config.py`) with backward-compatible load/update.

## Verified

- `uv run pytest -q` => **15 passed**
  - `tests/test_phase1_storage.py` (6)
  - `tests/test_phase2_organisation.py` (5)
  - `tests/test_phase3_settings.py` (4)
- Offscreen Qt smoke tests passed for Phase 1/2 flows and Phase 3 clipboard-capture/settings path.
- No browser/server modules used.

**Not fully automated:** real Windows global-hotkey registration and HKCU startup registry side effects were not asserted in tests (OS integration). The hotkey callback path uses the same clipboard capture method that was smoke-tested.

## How to run

```powershell
uv sync --extra dev
uv run python main.py
uv run pytest -q
```

## Data/config paths

- Config: `%APPDATA%\KnowledgeDrop\config.json`
- Default data dir: `%USERPROFILE%\Documents\KnowledgeDrop\`
- Data layout:
  - `Inbox/`
  - `Knowledge/<Category>/<Topic>/`
  - `Attachments/PDFs|Images|Other/`
  - `database.sqlite`
  - `logs/`

## Code map

- `main.py` - entry point
- `app/application.py` - app wiring/bootstrap
- `app/config.py` - JSON config load/save/update
- `app/constants.py` - constants/status/content types
- `ui/main_window.py` - main window + tray + hotkey wiring + settings handlers
- `ui/inbox_view.py` - inbox list/drag-drop/actions
- `ui/item_preview.py` - preview/edit panel
- `ui/organisation_view.py` - organisation review/approval dialog
- `ui/category_manager.py` - category/topic manager dialog
- `capture/file_capture.py` - capture/update/delete orchestration
- `classification/classifier.py` - hybrid keyword+TF-IDF classifier
- `organisation/organiser.py` - suggestion/apply-move service
- `storage/database.py` - SQLite schema/init/migrations
- `storage/repository.py` - item DB CRUD
- `storage/category_repository.py` - category/topic CRUD + defaults
- `storage/markdown_storage.py` - markdown/attachment filesystem operations
- `services/hotkey_service.py` - Windows global hotkey (RegisterHotKey)
- `services/startup_service.py` - Windows HKCU startup setting
- `services/logging_service.py` - logging setup
- `tests/` - pytest tests

## Important implementation notes / gotchas

- `pyproject.toml` uses `package = false`. Run via `uv run python main.py`.
- Avoid PowerShell `Out-File`/`Set-Content -Encoding utf8` for source files (can add BOM). Use `write` tool or Python UTF-8 writes.
- Organisation is approval-gated: `suggest_for_items()` does not move; only `apply_approved()` moves.
- Move safety: target note written first, DB transaction committed, then source inbox file removed; target rolled back on DB failure.
- Global hotkey is best-effort (may conflict with another app). Failure is surfaced in UI; clipboard capture remains available in-app.
- Startup uses HKCU Run command; dev mode points to python/pythonw + `main.py` path. Packaged mode should use frozen executable path.
- `capture_clipboard_from_background()` is the shared path for tray/hotkey clipboard capture.

## Next phases (per plan)

### Phase 4 - Intelligent Organisation
- Local embedding support.
- Semantic topic matching.
- AI summaries.
- Tag extraction.
- Related-note suggestions.
- New topic suggestions.

### Phase 5 - Packaging
- PyInstaller Windows packaging.
- App icon.
- Installer/portable distribution.
- Configuration persistence.
- First-launch setup.

## Recommended next implementation (Phase 4)

1. Define an AI/provider interface (local model / remote API) with no cloud requirement by default.
2. Add local embedding backend abstraction (optional) and semantic similarity scorer that can replace/augment TF-IDF.
3. Add summary/tag extraction interface (pluggable; can start with local/Ollama or disabled stub).
4. Keep review/approval flow and original-content preservation unchanged.
5. Add tests with fake providers (no network/model dependency in CI).

## Constraints to preserve

- No web server / no browser UI.
- No cloud API requirement.
- Keep AI integration modular/future-only.
- Do not silently move files; low-confidence results must be flagged.
- Preserve original captured content/attachments.
