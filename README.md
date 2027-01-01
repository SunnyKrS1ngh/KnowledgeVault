# KnowledgeDrop

KnowledgeDrop is a local-first Windows desktop application for capturing information into an inbox, reviewing it, and (in later phases) organising it into a Markdown knowledge base.

## Phase 1 (current)

Phase 1 implements the functional desktop inbox:

- Native PySide6 desktop UI (no browser, no local server)
- Drag-and-drop file capture
- Text capture dialog
- Clipboard paste capture
- SQLite metadata storage
- Markdown inbox notes with preserved original content
- Item preview/edit/delete
- Persistent local storage across restarts

## Requirements

- Python 3.10+ (3.11+ recommended by the project plan)
- `uv` for dependency/environment management

## Run (development)

```powershell
uv sync
uv run python main.py
```

## Run tests

```powershell
uv run pytest -q
```

## Data storage

By default, KnowledgeDrop stores data in:

`%USERPROFILE%\Documents\KnowledgeDrop\`

Layout:

```text
KnowledgeDrop/
  Inbox/
  Knowledge/
  Attachments/
    PDFs/
    Images/
    Other/
  database.sqlite
  logs/
```

The data directory is configurable in **Settings**. The config file is stored in `%APPDATA%\KnowledgeDrop\config.json`.

## Notes

- Original captured content is preserved.
- Binary files (PDFs/images/other) are copied into `Attachments/` and a Markdown reference note is created in `Inbox/`.
- Phase 2+ features (classification/organisation, tray shortcut, AI) are intentionally not implemented yet.
