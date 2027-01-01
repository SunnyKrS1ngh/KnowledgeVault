# KnowledgeDrop Handover

This file is for future agents with no prior conversation context. Read it first, then read `plan.md`.

## Project summary

KnowledgeDrop is a local-first Windows desktop app (PySide6) for capturing information into an inbox, reviewing it, and organising it into a Markdown knowledge base. No browser, no local server, no cloud dependency.

- Spec: `plan.md` (treat as source of truth)
- Workspace: `C:\Users\prior\Desktop\projects\KnowledgeVault`
- Package/env manager: `uv`
- Python: `>=3.10` in `pyproject.toml` (plan asked for 3.11+; `uv` resolved Python 3.11.16 in `.venv`)

## Current status

All 5 planned phases are implemented (Phase 4 is pragmatic/local-first; some AI features require local Ollama).

### Phase 1 (done)
- PySide6 desktop app (`uv run python main.py`), no server.
- Inbox capture: drag/drop, import dialog, clipboard paste dialog, text note dialog.
- Supported inputs: plain text, `.txt`, `.md/.markdown`, `.pdf`, images, other files.
- Persistence: SQLite metadata + Markdown inbox notes + copied attachments for binary files.
- Preview/edit/save/delete with confirmation.

### Phase 2 (done)
- Category/topic DB management + defaults + Settings manager dialog.
- "Organise Selected" review/approval flow (no silent moves).
- Hybrid heuristic classifier (keyword/phrase + TF-IDF, stdlib only), confidence/fallback/manual review.
- Safe approved move into `Knowledge/<Category>/<Topic>/`; classification history recorded.

### Phase 3 (done)
- System tray (show/hide/capture/quit), minimize-to-tray, restore.
- Optional global clipboard hotkey (Windows RegisterHotKey, no AutoHotkey).
- Notifications (tray/status).
- Optional Windows startup (HKCU Run, current user).
- Configurable desktop settings.

### Phase 4 (done, local-first/modular)
- `services/ai_provider.py`: pluggable AI interfaces (`TextGenerationProvider`/`EmbeddingProvider`), `Null*` providers, local `OllamaProvider` (localhost HTTP), and `AiService` facade. No cloud required.
- AI settings in config/UI: enable local AI, Ollama URL, model.
- **AI summaries:** Preview "Generate Summary (AI)" uses local provider; summary saved to note under `# AI Summary` while preserving `# Original Content`.
- **Tag extraction:** Preview "Suggest Tags (AI)" uses local provider (shows suggestions).
- **Related-note suggestions:** offline TF-IDF similarity against organised notes; shown in organisation review reason.
- **New topic suggestions:** heuristic suggestion on low-confidence/fallback; shown in review reason; never auto-created.
- **Local embedding support / semantic matching foundation:** `OllamaProvider.embed()` and `classification/semantic_classifier.py` (`EmbeddingSemanticMatcher`) added as modular local embedding support. Default classifier still uses TF-IDF; semantic matcher is available for optional/future wiring.

### UI polish (after Phase 4)
- Knowledge Base is now a hierarchical tree (`Category -> Topic -> Item`) with counts, spacing, and readable columns; replaces the old flat table.
- Recently Organised shows readable rows (Title, Category, Topic, Type, Location) with padded cards and row height.
- Settings has separated card-style sections with margins/spacing, wrapped helper text, fixed mojibake bullets in the Notes section, and a scroll area so controls are never squished on smaller windows.
- All three views use explicit light-theme foreground+background styles (theme-independent), fixing invisible white-on-white text under Windows dark mode (text only appeared when selected).
- Category management remains in **Settings → Manage Categories...** (no classifier changes in this pass).
- Visual verification tooling: offscreen Qt screenshots + pixel/contrast/geometry inspection under both light and dark palettes (`C:\Users\prior\AppData\Local\Temp\opencode\ui_inspect.py`, `ui_pixels.py`, `ui_geometry.py`).

### Phase 5 (done)
- `resources/icons/knowledgedrop.ico` + `.png`: generated via `scripts/generate_icon.py` (Pillow, only needed to regenerate), embedded in the exe and used for window + tray icon via `app/resources.py` (handles PyInstaller `_MEIPASS`).
- `ui/first_run_dialog.py`: one-time welcome/setup dialog when no config exists; picks data dir and desktop options; existing configs are unaffected.
- `KnowledgeDrop.spec` + `scripts/build_windows.py`: single-file windowed PyInstaller build, packs `dist/KnowledgeDrop-Portable.zip` (~46 MB) with `README.txt`; no Python install needed.
- `app/self_test.py` + `--self-test` CLI: boots the app offscreen with isolated temp config/data, verifies config persistence, bundled icon and window creation; used by the build script to validate the packaged exe.
- `pyproject.toml` `build` extra (`pyinstaller>=6.0`); `README.md` updated for all phases + packaging.

## Verified

- `uv run pytest -q` => **21 passed**
  - `tests/test_phase1_storage.py`
  - `tests/test_phase2_organisation.py`
  - `tests/test_phase3_settings.py`
  - `tests/test_phase4_ai.py`
  - `tests/test_phase5_packaging.py`
- Packaged build verified: `uv run python scripts/build_windows.py` built `dist/KnowledgeDrop.exe` and `dist/KnowledgeDrop-Portable.zip`, and `dist/KnowledgeDrop.exe --self-test` passed with isolated `APPDATA`.
- First-run dialog offscreen smoke test passed (config written to chosen data dir, app started cleanly).
- Offscreen Qt smoke checks passed for Phase 1-4 flows and the Knowledge Base tree / Recently Organised / Settings UI pass (isolated temp data dir).
- No browser/server modules.

**Not fully automated:** real Ollama model calls, Windows global hotkey registration, and HKCU startup registry side effects (OS/external dependency).

## How to run

```powershell
uv sync --extra dev
uv run python main.py
uv run pytest -q
```

## How to build the portable Windows exe

```powershell
uv run python scripts/build_windows.py
# output: dist/KnowledgeDrop.exe and dist/KnowledgeDrop-Portable.zip
```

## Data/config paths

- Config: `%APPDATA%\KnowledgeDrop\config.json`
- Default data dir: `%USERPROFILE%\Documents\KnowledgeDrop\`
- Layout: `Inbox/`, `Knowledge/<Category>/<Topic>/`, `Attachments/PDFs|Images|Other/`, `database.sqlite`, `logs/`

## Key code map

- `app/` bootstrap/config/constants/resources/self_test
- `ui/` main window, inbox, preview, organisation, category manager, first-run dialog
- `scripts/` build_windows.py, generate_icon.py
- `resources/icons/` application icon (ico + png)
- `KnowledgeDrop.spec` PyInstaller spec
- `capture/file_capture.py` capture/update/delete orchestration
- `classification/` heuristic classifier + semantic matcher foundation
- `organisation/organiser.py` approval-gated organisation
- `storage/` sqlite + markdown/attachments + repos
- `services/` logging, hotkey, startup, AI provider facade
- `tests/` pytest suite

## Important notes / gotchas

- Avoid PowerShell `Set-Content/Out-File -Encoding utf8` for source files (can add BOM). Use Python/`write` tool UTF-8.
- Organisation never moves without explicit approval.
- Original content is preserved; AI summary is appended/replaced in `# AI Summary` only.
- AI features are optional and local-first (Ollama). If unavailable, UI shows friendly errors.
- Embedding semantic matcher exists but is not the default path yet; TF-IDF remains default offline matcher.

## Next (beyond plan)

- Optional full installer (NSIS/Inno Setup) if desired; portable zip currently satisfies the plan.
- Wire `EmbeddingSemanticMatcher` into the default classifier path with `nomic-embed-text` on local Ollama (on hold per user).
- Code signing for distribution if needed.

## Constraints to preserve

- No web server / no browser UI.
- No cloud API requirement.
- Keep AI integration modular/future-only.
- Do not silently move files; low-confidence results must be flagged.
- Preserve original captured content/attachments.
