"""Capture service: turns user input/files into inbox items."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from app.constants import (
    CONTENT_IMAGE,
    CONTENT_MARKDOWN,
    CONTENT_OTHER,
    CONTENT_PDF,
    CONTENT_TEXT,
    MAX_TEXT_LOAD_BYTES,
    STATUS_INBOX,
)
from services.logging_service import get_logger
from storage.database import Database
from storage.markdown_storage import MarkdownStorage, detect_content_type, generate_item_id, now_iso
from storage.models import Item, NewItem
from storage.repository import ItemRepository

log = get_logger()


@dataclass
class CaptureResult:
    item: Item


class CaptureService:
    def __init__(self, db: Database, repo: ItemRepository, md_store: MarkdownStorage) -> None:
        self.db = db
        self.repo = repo
        self.md_store = md_store

    def capture_text(self, text: str, title: Optional[str] = None) -> CaptureResult:
        """Capture raw text/clipboard content into the inbox."""
        clean = text.replace("\r\n", "\n").replace("\r", "\n").strip("\n")
        if not clean.strip():
            raise ValueError("Cannot capture empty text.")
        item_id = generate_item_id()
        ts = now_iso()
        item_title = (title or self._title_from_text(clean)).strip() or "Untitled note"
        note_path = self.md_store.write_inbox_note(
            item_id=item_id,
            title=item_title,
            content_type=CONTENT_TEXT,
            captured_at=ts,
            original_content=clean,
            status=STATUS_INBOX,
        )
        new_item = NewItem(
            id=item_id,
            title=item_title,
            original_content=clean,
            source_filename=None,
            content_type=CONTENT_TEXT,
            inbox_path=str(note_path),
            status=STATUS_INBOX,
            created_at=ts,
            updated_at=ts,
        )
        self._insert_with_cleanup(new_item, note_path)
        log.info("Captured text item %s", item_id)
        return CaptureResult(item=self._require_item(item_id))

    def capture_file(self, source_path: str | Path) -> CaptureResult:
        """Capture a supported file into the inbox."""
        source = Path(source_path)
        if not source.exists() or not source.is_file():
            raise FileNotFoundError(f"File not found: {source}")

        content_type = detect_content_type(source)
        if content_type in {CONTENT_TEXT, CONTENT_MARKDOWN}:
            return self._capture_text_file(source, content_type)
        if content_type in {CONTENT_PDF, CONTENT_IMAGE, CONTENT_OTHER}:
            return self._capture_binary_file(source, content_type)
        # Fallback (should not happen)
        return self._capture_binary_file(source, CONTENT_OTHER)

    def _capture_text_file(self, source: Path, content_type: str) -> CaptureResult:
        text = self.md_store.read_text_file(source, max_bytes=MAX_TEXT_LOAD_BYTES)
        item_id = generate_item_id()
        ts = now_iso()
        title = source.stem.replace("_", " ").replace("-", " ").strip() or source.name
        note_path = self.md_store.write_inbox_note(
            item_id=item_id,
            title=title,
            content_type=content_type,
            captured_at=ts,
            original_content=text,
            source_filename=source.name,
            status=STATUS_INBOX,
        )
        new_item = NewItem(
            id=item_id,
            title=title,
            original_content=text,
            source_filename=source.name,
            content_type=content_type,
            inbox_path=str(note_path),
            status=STATUS_INBOX,
            created_at=ts,
            updated_at=ts,
        )
        self._insert_with_cleanup(new_item, note_path)
        log.info("Captured %s file %s as %s", content_type, source, item_id)
        return CaptureResult(item=self._require_item(item_id))

    def _capture_binary_file(self, source: Path, content_type: str) -> CaptureResult:
        item_id = generate_item_id()
        ts = now_iso()
        title = source.stem.replace("_", " ").replace("-", " ").strip() or source.name

        copied_path = self.md_store.copy_attachment(source, content_type)
        # Store a stable, user-meaningful reference in the note content.
        try:
            rel_attachment = copied_path.relative_to(self.md_store.data_dir)
            attachment_display = str(rel_attachment).replace("\\", "/")
        except Exception:
            attachment_display = str(copied_path)

        original_content = (
            f"Original file preserved as attachment.\n\n"
            f"- Source file: {source.name}\n"
            f"- Stored at: {attachment_display}\n"
        )
        note_path = self.md_store.write_inbox_note(
            item_id=item_id,
            title=title,
            content_type=content_type,
            captured_at=ts,
            original_content=original_content,
            source_filename=source.name,
            attachment_path=str(copied_path),
            status=STATUS_INBOX,
        )

        new_item = NewItem(
            id=item_id,
            title=title,
            original_content=original_content,
            source_filename=source.name,
            content_type=content_type,
            inbox_path=str(note_path),
            status=STATUS_INBOX,
            created_at=ts,
            updated_at=ts,
        )
        try:
            self._insert_with_cleanup(new_item, note_path)
        except Exception:
            # Also clean up copied attachment if DB/note insertion fails.
            try:
                if copied_path.exists():
                    copied_path.unlink()
            except Exception:
                log.warning("Failed to clean up attachment after capture error: %s", copied_path)
            raise
        log.info("Captured binary file %s as %s", source, item_id)
        return CaptureResult(item=self._require_item(item_id))

    def delete_item(self, item_id: str) -> None:
        """Delete an item from DB and remove its inbox markdown file (and attachment if referenced)."""
        item = self.repo.get(item_id)
        if item is None:
            return

        # Remove DB record first inside a transaction-like boundary? Deleting file after DB
        # is safer against orphan DB rows. But we also don't want DB gone while file remains
        # without trace; either way is small risk. Prefer: delete DB row, then files.
        attachment_path = self._extract_attachment_path(item)
        self.repo.delete(item_id)

        if item.inbox_path:
            try:
                self.md_store.delete_file(Path(item.inbox_path))
            except Exception as e:
                log.warning("Failed to delete inbox file %s: %s", item.inbox_path, e)

        if attachment_path:
            try:
                p = Path(attachment_path)
                # Only delete attachments inside our data dir.
                if self._is_within_data_dir(p) and p.exists():
                    p.unlink()
            except Exception as e:
                log.warning("Failed to delete attachment %s: %s", attachment_path, e)
        log.info("Deleted item %s", item_id)

    def update_item_content(self, item_id: str, *, title: str, original_content: str) -> Item:
        item = self.repo.get(item_id)
        if item is None:
            raise ValueError(f"Item not found: {item_id}")
        ts = now_iso()
        # Update markdown file first (source of readable truth), then DB.
        if item.inbox_path:
            note_path = Path(item.inbox_path)
            self.md_store.update_note(
                note_path,
                title=title,
                original_content=original_content,
                updated_at=ts,
                status=item.status,
            )
        self.repo.update_content(item_id, title=title, original_content=original_content, updated_at=ts)
        updated = self._require_item(item_id)
        log.info("Updated item %s", item_id)
        return updated

    def _insert_with_cleanup(self, new_item: NewItem, note_path: Path) -> None:
        try:
            self.repo.create(new_item)
        except Exception:
            # Best-effort cleanup to avoid orphan files.
            try:
                if note_path.exists():
                    note_path.unlink()
            except Exception:
                log.warning("Failed to clean up note after DB error: %s", note_path)
            raise

    def _require_item(self, item_id: str) -> Item:
        item = self.repo.get(item_id)
        if item is None:
            raise RuntimeError(f"Captured item not found after insert: {item_id}")
        return item

    def _title_from_text(self, text: str) -> str:
        for line in text.splitlines():
            stripped = line.strip()
            if stripped:
                # Use first meaningful line, trimmed.
                return stripped[:80]
        return "Untitled note"

    def _extract_attachment_path(self, item: Item) -> Optional[str]:
        if not item.inbox_path:
            return None
        p = Path(item.inbox_path)
        if not p.exists():
            return None
        try:
            meta, _ = self.md_store.read_note(p)
        except Exception:
            return None
        value = meta.get("attachment_path")
        return str(value) if value else None

    def _is_within_data_dir(self, path: Path) -> bool:
        try:
            path.resolve().relative_to(self.md_store.data_dir.resolve())
            return True
        except Exception:
            return False
