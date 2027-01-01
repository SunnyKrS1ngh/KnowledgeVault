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

Phase 1 and Phase 2 are implemented and smoke-tested. Phase 3+ are **not implemented yet**.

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
- Organisation review dialog (`ui/organisation_view.py`):
  - Shows suggestions per selected item (category/topic/tags/filename/confidence/destination/reason).
  - User can edit category/topic/tags/filename before approval.
  - Explicit confirmation before moving.
  - No files moved on cancel.
- Organisation service (`organisation/organiser.py`):
  - Applies approved moves only.
  - Moves inbox markdown note to `Knowledge/<Category>/<Topic>/<filename>.md`.
  - Updates frontmatter (category/topic/tags/status/organised_at), preserves original content and any tail sections.
  - Updates DB item status/knowledge_path; inserts `classification_history` record.
  - Safe move strategy: write target first, commit DB, then remove source inbox file; rolls back target on DB failure.
- Knowledge Base / Recently Organised views show organised items.

## Verified

- `uv run pytest -q` => **11 passed**
  - `tests/test_phase1_storage.py` (6 tests)
  - `tests/test_phase2_organisation.py` (5 tests)
- Offscreen Qt smoke tests passed for Phase 1 and Phase 2 flows (capture/edit/delete/organise, DB/file consistency, no server modules loaded).

## How to run

`powershell
uv sync --extra dev
uv run python main.py
uv run pytest -q
`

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
- `app/config.py` - JSON config load/save
- `app/constants.py` - constants/status/content types
- `ui/main_window.py` - main window + navigation + handlers
- `ui/inbox_view.py` - inbox list/drag-drop/actions
- `ui/item_preview.py` - preview/edit panel
- `ui/organisation_view.py` - organisation review/approval dialog
- `ui/category_manager.py` - category/topic manager dialog
- `capture/file_capture.py` - capture/update/delete orchestration
- `classification/models.py` - suggestion model
- `classification/classifier.py` - hybrid keyword+TF-IDF classifier
- `organisation/organiser.py` - suggestion/apply-move service
- `storage/database.py` - SQLite schema/init/migrations
- `storage/models.py` - dataclasses
- `storage/repository.py` - item DB CRUD
- `storage/category_repository.py` - category/topic CRUD + defaults
- `storage/markdown_storage.py` - markdown/attachment filesystem operations
- `services/logging_service.py` - logging setup
- `tests/` - pytest tests

## Important implementation notes / gotchas

- `pyproject.toml` uses `package = false`. Run via `uv run python main.py`.
- Avoid PowerShell `Out-File -Encoding utf8` for source files (adds BOM; TOML tooling breaks). Prefer Python writes / UTF-8 no BOM.
- `storage/markdown_storage.py` uses a simple frontmatter parser (no PyYAML). It preserves unknown sections after `# Original Content` by splitting on a `---` line followed by a heading.
- Captured Markdown may contain `#` headings; parser must not cut content on them (fixed).
- Text/clipboard/file text capture normalizes line endings to `\n`.
- Organisation is approval-gated: `suggest_for_items()` does not move; only `apply_approved()` moves.
- Move safety: target note written first, DB transaction committed, then source inbox file removed. On DB failure target is rolled back. This avoids data loss (worst case duplicate).
- Binary attachment files remain in `Attachments/` when the reference note is organised (original preserved).
- Category schema migration adds `keywords` column for existing DBs; defaults are seeded only when no main categories exist.

## Next phases (per plan)

### Phase 3 - Desktop Convenience
- System tray.
- Clipboard capture shortcut (global, optional/configurable).
- Notifications.
- Startup option.
- Configurable settings.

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

## Recommended next implementation (Phase 3)

1. Add system tray icon/menu (show/hide, capture clipboard, quit).
2. Add optional global hotkey for clipboard capture (Windows-compatible mechanism; no AutoHotkey). Make configurable and safe to disable.
3. Add notifications (tray/toast-style within Qt) for capture success/failure.
4. Add startup option (Windows registry/user startup setting) behind an explicit setting.
5. Expand Settings UI for these options; persist in config.
6. Add tests for config/settings logic; smoke-test tray/hotkey paths where feasible.

## Constraints to preserve

- No web server / no browser UI.
- No cloud API requirement.
- Keep AI integration modular/future-only.
- Do not silently move files; low-confidence results must be flagged.
- Preserve original captured content/attachments.
