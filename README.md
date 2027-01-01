# KnowledgeDrop

KnowledgeDrop is a local-first Windows desktop application (PySide6) for capturing information into an inbox, reviewing it, and organising it into a Markdown knowledge base. No browser, no local server, no cloud dependency.

I read a lot of tech blogs and books and in a couple of days I forget them 'cause since I have read a lot of things I will probably not remember it later. So, I have built a knowledge vault kind of thing where you can dump any knowledge (text paragraph, pdf, docx...) and it will automatically categorize them into your custom categories which you can review later so whatever you have learnt is not lost, consider it like your second brain. Everything here stays local and private, the app just creates folders and subfolders on basis of your custom categories. I couldn't find any such apps online, whatever I found were filled with bloatware and malware so, I made my own.

PS: I hope you find it useful. If you want to make any modifications, feel free to clone it, the instructions to setup are mentioned below.

## Features

- **Capture:** drag-and-drop files, import dialog, clipboard paste, text notes (`txt`, `md`, PDF, images, other files). Original content and attachments are preserved.
- **Storage:** SQLite metadata/index + Markdown notes with frontmatter in a configurable local folder.
- **Organisation:** DB-backed categories/topics, hybrid keyword/TF-IDF classifier, and an approval-gated review dialog (no silent moves).
- **Desktop convenience:** system tray, minimize-to-tray, optional Windows global clipboard hotkey, optional sign-in startup, configurable settings.
- **Optional local AI:** pluggable provider interface with local Ollama support for summaries/tag suggestions, offline related-note suggestions, and embedding-based semantic matching foundation. No cloud API required.
- **First-launch setup:** choose your data folder and desktop options on first run.
- **Portable Windows build:** single-file PyInstaller executable with an application icon; no Python installation needed.

## Run (development)

Requires Python 3.10+ and `uv`.

```powershell
uv sync --extra dev
uv run python main.py
uv run pytest -q
```

## Build portable Windows executable

```powershell
uv run python scripts/build_windows.py
```

This produces:

- `dist/KnowledgeDrop.exe` — standalone windowed executable (bundles Python + PySide6 + icon)
- `dist/KnowledgeDrop-Portable.zip` — executable plus `README.txt`, ready to copy anywhere

The build script automatically runs `dist/KnowledgeDrop.exe --self-test` with an isolated temp environment to verify startup, config persistence, and bundled resources.

To regenerate the icon source (requires Pillow, only needed when changing the icon):

```powershell
uv run --with pillow python scripts/generate_icon.py
```

## Data storage

By default, KnowledgeDrop stores data in:

`%USERPROFILE%\Documents\KnowledgeDrop\`

Layout:

```text
KnowledgeDrop/
  Inbox/
  Knowledge/<Category>/<Topic>/
  Attachments/
    PDFs/
    Images/
    Other/
  database.sqlite
  logs/
```

Settings are persisted in `%APPDATA%\KnowledgeDrop\config.json` (independent of where the executable lives), so you can move `KnowledgeDrop.exe` without losing configuration or notes.

## Notes

- Original captured content is always preserved; AI summaries are stored in a separate `# AI Summary` section.
- Binary files are copied into `Attachments/` and a Markdown reference note is created in `Inbox/`.
- Organisation only moves files after explicit user approval.
- AI features are optional and local-first (Ollama); if unavailable, the UI shows a friendly error.
