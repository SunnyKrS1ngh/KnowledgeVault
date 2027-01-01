"""Phase 4 tests (AI/local intelligence) - no external services required."""
from __future__ import annotations

from pathlib import Path

from capture.file_capture import CaptureService
from classification.classifier import HybridClassifier
from organisation.organiser import OrganisationService
from services.ai_provider import AiService, NullTextProvider
from storage.category_repository import CategoryRepository
from storage.database import Database
from storage.markdown_storage import MarkdownStorage
from storage.repository import ItemRepository


def make_env(tmp_path: Path):
    data_dir = tmp_path / "data"
    md_store = MarkdownStorage(data_dir)
    md_store.ensure_layout()
    db = Database(data_dir / "database.sqlite")
    db.initialize()
    item_repo = ItemRepository(db)
    category_repo = CategoryRepository(db)
    category_repo.ensure_defaults()
    capture = CaptureService(db=db, repo=item_repo, md_store=md_store)
    organiser = OrganisationService(db=db, item_repo=item_repo, category_repo=category_repo, md_store=md_store)
    return data_dir, md_store, db, item_repo, category_repo, capture, organiser


def test_ai_service_disabled_is_safe() -> None:
    svc = AiService(NullTextProvider())
    assert svc.available() is False
    res = svc.summarize("t", "c")
    assert res.ok is False
    assert "not available" in res.error.lower()


def test_related_notes_and_new_topic_suggestion(tmp_path: Path) -> None:
    data_dir, md_store, db, item_repo, category_repo, capture, organiser = make_env(tmp_path)

    # Create and organise one note so there is a related candidate.
    first = capture.capture_text("Transformers use self-attention and attention heads.", title="Transformer basics").item
    sugg = organiser.suggest_for_items([first])[0]
    from organisation.organiser import ApprovedOrganisation
    organiser.apply_approved([ApprovedOrganisation(
        item_id=first.id,
        category=sugg.suggested_category,
        topic=sugg.suggested_topic,
        tags=sugg.suggested_tags,
        filename=sugg.suggested_filename,
        confidence=sugg.confidence,
        suggested_category=sugg.suggested_category,
        suggested_topic=sugg.suggested_topic,
    )])

    second = capture.capture_text("More notes about transformer attention mechanisms.", title="Attention notes").item
    third = capture.capture_text("Random shopping list apples bread milk", title="Groceries").item

    suggestions = organiser.suggest_for_items([second, third])
    by_id = {s.item_id: s for s in suggestions}

    assert first.id in by_id[second.id].related_item_ids
    assert by_id[third.id].is_fallback is True
    assert by_id[third.id].suggested_new_topic != ""


def test_upsert_ai_summary_preserves_original(tmp_path: Path) -> None:
    data_dir, md_store, db, item_repo, category_repo, capture, organiser = make_env(tmp_path)
    item = capture.capture_text("Original content here.", title="Note").item
    path = Path(item.inbox_path)
    md_store.upsert_ai_summary(path, "- Point 1\n- Point 2", updated_at="2027-01-01T00:00:00+00:00")
    meta, original = md_store.read_note(path)
    assert original == "Original content here."
    text = path.read_text(encoding="utf-8")
    assert "# AI Summary" in text
    assert "Point 1" in text
