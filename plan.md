# KnowledgeDrop — Desktop Knowledge Capture & Organisation System

## 1. Project Overview

Build a lightweight, local-first Windows desktop application called **KnowledgeDrop**.

The purpose of this application is to make capturing, storing and organising information extremely easy.

The user frequently collects information from different sources:
- Websites and articles
- Research papers and PDFs
- YouTube transcripts
- Technical documentation
- Code snippets
- Personal observations and notes
- Other desktop applications

Currently, collecting this information and manually organising it into a knowledge base is cumbersome.

KnowledgeDrop should solve this problem by providing a single desktop application where information can be dumped into an initial inbox, manually reviewed, and then categorised into relevant topic folders using a sorting engine.

**The application must be a native desktop application, NOT a browser-based application.**

It must work locally without requiring the user to start a server or open a browser.

---

## 2. Core Design Principles

1. Local-first: User data should remain on the local machine.
2. Minimal friction: Capturing information should require as few actions as possible.
3. Manual control: The user decides when sorting takes place.
4. Preserve originals: Never discard or overwrite original captured information.
5. Modular architecture: Capture, storage, classification and UI should be independent components.
6. Extensible: The application should support future AI-powered summarisation, semantic search and knowledge retrieval.
7. Lightweight: Avoid unnecessary frameworks, background services and complex infrastructure.
8. Offline-capable: Core capture, storage and basic sorting should work without an internet connection.

---

## 3. Technology Stack

Use the following technologies:

| Component | Technology |
|---|---|
| Language | Python 3.11+ |
| Desktop GUI | PySide6 |
| Database | SQLite |
| Knowledge storage | Markdown files |
| File processing | Python libraries |
| Classification | Modular Python classification engine |
| Semantic matching | Local embedding model (future phase) |
| Packaging | PyInstaller |
| Development environment | uv |

Use `uv` for Python dependency and environment management.

Do not use pip, virtualenv or Anaconda as the primary environment setup approach.

Do not introduce FastAPI, Flask, React, Angular or any local HTTP server.

---

## 4. Application Workflow

The main workflow:

1. User captures information.
2. Information is stored in the Inbox.
3. User manually reviews captured items.
4. User selects the items to process.
5. User clicks the Organise button.
6. Classification engine analyses the selected items.
7. Application suggests categories, topics and tags.
8. User reviews the suggested organisation.
9. User approves the changes.
10. Application moves or creates Markdown files in the appropriate knowledge folders.

The sorting process must never run automatically on every capture.

---

## 5. Desktop Application UI

Create a clean, modern, minimal desktop interface.

Avoid unnecessarily complicated dashboards.

### Main window

The main window should contain:

- Application name: KnowledgeDrop
- Sidebar navigation
- Inbox
- Knowledge Base
- Recently Organised
- Settings

### Inbox interface

This is the most important screen.

It should provide:

- A large drag-and-drop area.
- A list of captured items.
- Item title.
- Capture date.
- Content type.
- Processing status.
- Selection checkbox.
- Delete option.
- Preview option.

Supported capture types:

1. Plain text.
2. Markdown files.
3. PDF files.
4. Text files.
5. Images (preserve the original; OCR can be added later).

The user should be able to drag and drop files into the application.

For text capture, support clipboard pasting and a dedicated text-entry interface.

### Item preview

When an item is selected, display:

- Original content.
- Editable title.
- Capture timestamp.
- Suggested category, if available.
- Current status.

Allow the user to edit the content before sorting.

### Organisation interface

After clicking the Organise button, show the classification results.

For each item, display:

- Suggested main category.
- Suggested subcategory.
- Suggested tags.
- Suggested filename.
- Short summary (when summarisation is implemented).
- Classification confidence.
- Destination folder.

The user must be able to modify these suggestions before approving them.

Provide an explicit confirmation action before moving items.

---

## 6. Storage Architecture

Use SQLite for metadata and Markdown files for the actual knowledge content.

Do not store all knowledge exclusively inside the database.

Suggested directory structure:

```text
KnowledgeDrop/
│
├── Inbox/
│   ├── item_001.md
│   ├── item_002.md
│   └── item_003.md
│
├── Knowledge/
│   ├── AI_ML/
│   │   ├── Transformers/
│   │   ├── RAG/
│   │   ├── Mechanistic_Interpretability/
│   │   └── Other/
│   │
│   ├── Software_Engineering/
│   ├── Programming/
│   ├── Research/
│   └── Miscellaneous/
│
├── Attachments/
│   ├── PDFs/
│   ├── Images/
│   └── Other/
│
└── database.sqlite
```

The actual knowledge directory should be configurable by the user.

Do not hardcode absolute paths.

### Markdown format

Every captured text item should retain its original content.

Use Markdown frontmatter for metadata.

Example:

```markdown
---
id: item_001
title: Understanding Transformer Attention
category: AI_ML
topic: Transformers
tags:
  - attention
  - transformers
status: organised
captured_at: 2027-01-01T10:30:00
---

# Original Content

The original captured information goes here.

---

# AI Summary

Generated summary goes here.
```

The original captured content must remain intact when the AI summary or metadata is updated.

For binary files such as PDFs and images, preserve the original file in Attachments and store a Markdown reference to it.

---

## 7. Database Design

Use SQLite.

Create a modular database layer.

Suggested initial tables:

### Items

- id
- title
- original_content
- source_filename
- content_type
- inbox_path
- knowledge_path
- status
- created_at
- updated_at

### Categories

- id
- name
- description
- parent_category_id
- created_at

### Tags

- id
- name

### Item_Tags

- item_id
- tag_id

### Classification_History

- id
- item_id
- previous_category
- suggested_category
- approved_category
- confidence
- created_at

Use appropriate primary keys, foreign keys and indexes.

Avoid unnecessary database complexity.

---

## 8. Classification and Sorting Engine

The classification engine must be independent of the GUI.

Create a dedicated Python module responsible for classification and organisation.

### Initial classification approach

Implement a modular hybrid classification system.

The first implementation should use:

1. Configurable topic descriptions.
2. Keyword and phrase matching.
3. TF-IDF or another lightweight text similarity approach.
4. Confidence-based classification.
5. Fallback to Miscellaneous or manual review.

Do not pretend that keyword matching is equivalent to semantic understanding.

### Future semantic classification

Design an interface that allows a local embedding model to be plugged in later.

Potential future approach:

1. Extract text from the item.
2. Generate an embedding.
3. Compare it against existing category/topic descriptions.
4. Retrieve the closest matching topic.
5. Generate a confidence score.
6. Suggest an existing topic or a new topic.

Do not require an embedding model for the first working version.

### Classification rules

- Existing categories should be preferred over creating new ones.
- Low-confidence classifications must be flagged.
- New topics should be suggestions, not automatically created without approval.
- Allow manual category overrides.
- Store approved manual corrections in classification history.
- Never silently move files.

### Sorting operation

When the user clicks Organise:

1. Retrieve selected inbox items.
2. Analyse their content.
3. Generate classification suggestions.
4. Display suggestions in the GUI.
5. Wait for user approval.
6. Move the approved items to the correct folders.
7. Update database metadata.
8. Mark the items as organised.

Use safe file operations.

Avoid data loss if a file operation fails midway.

---

## 9. Clipboard and Global Capture

The application should support two capture mechanisms.

### Method A: Drag and Drop

Allow users to drag:

- Text files.
- Markdown files.
- PDFs.
- Images.

For text dragged directly from another application, support standard Qt text drag-and-drop where the source application provides it.

Do not assume that all Windows applications support dragging selected text.

### Method B: Clipboard Capture

Provide a quick capture mechanism:

1. User copies text from any application.
2. User invokes a configurable global keyboard shortcut.
3. KnowledgeDrop captures clipboard text.
4. The content is saved directly to the Inbox.
5. The application gives a small confirmation notification.

The global shortcut must be optional and configurable.

Implement it using a suitable Windows-compatible mechanism.

Do not require AutoHotkey.

Do not require the user to disable antivirus or add antivirus exclusions.

If a global shortcut cannot be implemented reliably in the initial version, keep clipboard capture available through the application UI and implement the global shortcut in a later phase.

---

## 10. System Tray and Background Behaviour

The application should support:

- Minimise to system tray.
- Restore from system tray.
- Optional launch at Windows startup.
- Configurable global capture shortcut.
- Lightweight background operation.

Do not run a web server in the background.

Do not create unnecessary Windows services.

The application should remain usable when minimised.

---

## 11. AI Integration — Future Phase

AI functionality should be modular.

Do not tightly couple the classification engine to a particular LLM provider.

Create an interface that can support:

- Local models through Ollama or another local inference runtime.
- Remote LLM APIs.
- Different embedding models.

Potential AI capabilities:

1. Automatic summarisation.
2. Topic classification.
3. Tag extraction.
4. Topic hierarchy suggestions.
5. Duplicate detection.
6. Semantic search.
7. Related-note discovery.

The user should be able to use the application without configuring an API key.

Do not make cloud APIs mandatory.

For future local inference, consider the user's hardware constraints:

- NVIDIA RTX 3050 with 4 GB VRAM.
- 16 GB system RAM.
- Intel i5-12450H.

Do not assume large models can run comfortably on this hardware.

---

## 12. Error Handling and Data Safety

Implement:

- Duplicate filename handling.
- File validation.
- Unsupported file type warnings.
- Database transaction handling.
- Safe file movement.
- Logging.
- Recovery from interrupted sorting.
- Prevention of accidental overwrites.
- Confirmation before deleting items.

The application should never lose original captured information because of a classification failure.

---

## 13. Development Phases

Build the application incrementally.

Do not attempt to implement every feature in one pass.

### Phase 1 — Functional Desktop Inbox

Priority: Highest.

Implement:

- PySide6 main window.
- Drag-and-drop file support.
- Text capture.
- Clipboard paste.
- SQLite database.
- Save captured items to Inbox.
- Display captured items.
- Preview original content.
- Delete and edit operations.
- Persistent local storage.

Acceptance criteria:

- Application opens without starting any server.
- User can drag and drop supported files.
- User can paste text into the application.
- Captured information survives application restart.
- Original content is preserved.
- Inbox displays all captured items.

### Phase 2 — Manual Organisation

Implement:

- Category management.
- Topic management.
- Item selection.
- Organise button.
- Initial classification engine.
- Classification suggestions.
- Confidence indicators.
- Manual corrections.
- Approval workflow.
- Move approved items into topic folders.

Acceptance criteria:

- User can select multiple inbox items.
- Classification suggestions are generated.
- User can override suggestions.
- No item is moved without approval.
- Database and filesystem remain consistent.

### Phase 3 — Desktop Convenience

Implement:

- System tray.
- Clipboard capture shortcut.
- Notifications.
- Startup option.
- Configurable settings.

Acceptance criteria:

- User can capture clipboard content without opening the main window.
- Application can minimise to tray.
- Application works without browser interaction.

### Phase 4 — Intelligent Organisation

Implement:

- Local embedding support.
- Semantic topic matching.
- AI summaries.
- Tag extraction.
- Related-note suggestions.
- New topic suggestions.

Acceptance criteria:

- AI suggestions are reviewable.
- Existing topics are reused where appropriate.
- Low-confidence results are flagged.
- Original content remains untouched.

### Phase 5 — Packaging

Implement:

- Windows executable packaging with PyInstaller.
- Application icon.
- Installer or portable distribution.
- Configuration persistence.
- First-launch setup.

The packaged application must not require the user to install Python separately.

---

## 14. Suggested Project Structure

Use a modular architecture similar to:

```text
knowledgedrop/
│
├── main.py
│
├── app/
│   ├── application.py
│   ├── config.py
│   └── constants.py
│
├── ui/
│   ├── main_window.py
│   ├── inbox_view.py
│   ├── item_preview.py
│   ├── organisation_view.py
│   ├── settings_view.py
│   └── components/
│
├── capture/
│   ├── clipboard.py
│   ├── drag_drop.py
│   └── file_capture.py
│
├── storage/
│   ├── database.py
│   ├── models.py
│   ├── repositories.py
│   └── markdown_storage.py
│
├── classification/
│   ├── classifier.py
│   ├── keyword_classifier.py
│   ├── similarity_classifier.py
│   └── topic_manager.py
│
├── organisation/
│   ├── organiser.py
│   └── file_manager.py
│
├── services/
│   ├── logging_service.py
│   └── notification_service.py
│
├── tests/
│
├── resources/
│   └── icons/
│
├── pyproject.toml
└── README.md
```

You may adjust the structure if there is a clear technical reason.

Avoid creating unnecessary abstractions or empty modules.

---

## 15. Instructions for OpenCode

Act as a senior Python desktop application engineer.

Before writing code:

1. Inspect the existing project directory.
2. Check whether any existing files or code should be preserved.
3. Review the requirements in this plan.
4. Propose a concise implementation architecture.
5. Identify dependencies.
6. Explain the implementation sequence.

Then implement the project incrementally.

### Important development rules

- Use `uv` for environment and dependency management.
- Use PySide6 for the native desktop interface.
- Keep business logic separate from UI logic.
- Use SQLite for metadata persistence.
- Use Markdown for readable knowledge storage.
- Write testable, modular Python code.
- Use type hints.
- Handle exceptions explicitly.
- Do not introduce a web server.
- Do not create a browser application.
- Do not introduce unnecessary AI agent frameworks.
- Do not make cloud services mandatory.
- Do not implement speculative features before the core workflow works.

**Most importantly: Start with Phase 1 only.**

Do not jump directly to AI integration, semantic search or advanced automation.

First build a reliable desktop inbox that can capture, save, display and preserve information.

After Phase 1 is functional and tested, explain what has been implemented and what remains before proceeding to Phase 2.

The goal is a practical personal knowledge tool, not an unnecessarily complex enterprise application.
