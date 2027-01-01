"""Phase 1 tests for storage, config, and capture behavior."""
from __future__ import annotations

from pathlib import Path

from app.config import AppConfig, ConfigManager
from app.constants import CONTENT_PDF, CONTENT_TEXT, STATUS_INBOX
from capture.file_capture import CaptureService
from storage.database import Database
from storage.markdown_storage import MarkdownStorage
from storage.repository import ItemRepository


def make_services(tmp_path: Path):
    data_dir = tmp_path / "data"
    md_store = MarkdownStorage(data_dir)
    md_store.ensure_layout()
    db = Database(data_dir / "database.sqlite")
    db.initialize()
    repo = ItemRepository(db)
    service = CaptureService(db=db, repo=repo, md_store=md_store)
    return data_dir, md_store, db, repo, service


def test_config_load_save_roundtrip(tmp_path: Path) -> None:
    config_path = tmp_path / "config.json"
    manager = ConfigManager(config_path=config_path)

    cfg = manager.load()
    assert cfg.data_dir
    assert config_path.exists()

    updated = manager.update_data_dir(str(tmp_path / "MyData"))
    assert updated.data_dir.endswith("MyData")

    reloaded = manager.load()
    assert reloaded.data_dir == str(tmp_path / "MyData")


def test_database_initializes_and_repo_crud(tmp_path: Path) -> None:
    data_dir, md_store, db, repo, service = make_services(tmp_path)

    # capture via service creates DB row + markdown file
    result = service.capture_text("Hello world\nThis is a test.", title="My Note")
    item = result.item

    assert item.id
    assert item.title == "My Note"
    assert item.status == STATUS_INBOX
    assert item.content_type == CONTENT_TEXT
    assert item.inbox_path is not None

    inbox_file = Path(item.inbox_path)
    assert inbox_file.exists()
    assert inbox_file.parent == data_dir / "Inbox"

    # DB read
    fetched = repo.get(item.id)
    assert fetched is not None
    assert fetched.title == "My Note"
    assert fetched.original_content == "Hello world\nThis is a test."

    # list
    items = repo.list_by_status(STATUS_INBOX)
    assert len(items) == 1
    assert items[0].id == item.id


def test_markdown_note_preserves_original_content_on_update(tmp_path: Path) -> None:
    data_dir, md_store, db, repo, service = make_services(tmp_path)
    result = service.capture_text("Original content line 1\nLine 2", title="Note A")
    item = result.item
    note_path = Path(item.inbox_path)

    # Simulate a future AI summary appended after original content.
    raw = note_path.read_text(encoding="utf-8")
    raw_with_summary = raw + "\n---\n\n# AI Summary\n\nSummary text that should be preserved.\n"
    note_path.write_text(raw_with_summary, encoding="utf-8")

    updated = service.update_item_content(item.id, title="Note A edited", original_content="Original content line 1\nLine 2\nLine 3")
    assert updated.title == "Note A edited"

    meta, original = md_store.read_note(note_path)
    assert meta["title"] == "Note A edited"
    assert original == "Original content line 1\nLine 2\nLine 3"

    saved_text = note_path.read_text(encoding="utf-8")
    assert "# Original Content" in saved_text
    assert "# AI Summary" in saved_text
    assert "Summary text that should be preserved." in saved_text
    assert "Line 3" in saved_text


def test_capture_file_copies_binary_and_creates_reference_note(tmp_path: Path) -> None:
    data_dir, md_store, db, repo, service = make_services(tmp_path)

    # Create a fake PDF (content doesn't need to be a real PDF for storage test).
    src_pdf = tmp_path / "paper.pdf"
    src_pdf.write_bytes(b"%PDF-1.4 fake pdf bytes")

    result = service.capture_file(src_pdf)
    item = result.item

    assert item.content_type == CONTENT_PDF
    assert item.source_filename == "paper.pdf"
    assert item.inbox_path is not None

    note_path = Path(item.inbox_path)
    assert note_path.exists()

    meta, original = md_store.read_note(note_path)
    assert meta["source_filename"] == "paper.pdf"
    assert "attachment_path" in meta

    attachment = Path(str(meta["attachment_path"]))
    assert attachment.exists()
    assert attachment.parent == data_dir / "Attachments" / "PDFs"
    assert attachment.read_bytes() == b"%PDF-1.4 fake pdf bytes"
    assert "Original file preserved as attachment." in original

    # Original source remains untouched.
    assert src_pdf.exists()


def test_delete_removes_db_record_note_and_attachment(tmp_path: Path) -> None:
    data_dir, md_store, db, repo, service = make_services(tmp_path)

    src_pdf = tmp_path / "to_delete.pdf"
    src_pdf.write_bytes(b"pdf")
    result = service.capture_file(src_pdf)
    item = result.item

    note_path = Path(item.inbox_path)
    meta, _ = md_store.read_note(note_path)
    attachment = Path(str(meta["attachment_path"]))

    assert note_path.exists()
    assert attachment.exists()
    assert repo.get(item.id) is not None

    service.delete_item(item.id)

    assert repo.get(item.id) is None
    assert not note_path.exists()
    assert not attachment.exists()


def test_capture_text_file_preserves_content(tmp_path: Path) -> None:
    data_dir, md_store, db, repo, service = make_services(tmp_path)

    src = tmp_path / "notes.md"
    src.write_text("# My notes\n\nSome content here.", encoding="utf-8")

    result = service.capture_file(src)
    item = result.item

    assert item.content_type == "markdown"
    assert item.original_content == "# My notes\n\nSome content here."
    meta, original = md_store.read_note(Path(item.inbox_path))
    assert original == "# My notes\n\nSome content here."
