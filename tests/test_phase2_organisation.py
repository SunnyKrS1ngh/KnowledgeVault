"""Phase 2 tests: classification and organisation."""
from __future__ import annotations

from pathlib import Path

from app.constants import STATUS_INBOX, STATUS_ORGANISED
from capture.file_capture import CaptureService
from classification.classifier import HybridClassifier
from organisation.organiser import ApprovedOrganisation, OrganisationService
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


def test_category_seed_and_hierarchy(tmp_path: Path) -> None:
    _, _, _, _, category_repo, _, _ = make_env(tmp_path)
    mains = category_repo.list_main_categories()
    names = {c.name for c in mains}
    assert "AI_ML" in names
    assert "Miscellaneous" in names

    ai = category_repo.get_by_name("AI_ML", None)
    assert ai is not None
    topics = category_repo.list_topics(ai.id)
    topic_names = {t.name for t in topics}
    assert "Transformers" in topic_names
    assert "RAG" in topic_names


def test_classifier_suggests_relevant_category(tmp_path: Path) -> None:
    _, _, _, _, category_repo, capture, _ = make_env(tmp_path)
    item = capture.capture_text(
        "This note explains transformer attention and self-attention in BERT and GPT models.",
        title="Transformer attention notes",
    ).item

    classifier = HybridClassifier()
    suggestion = classifier.classify_item(item, category_repo.list_all())

    assert suggestion.suggested_category == "AI_ML"
    assert suggestion.suggested_topic in {"Transformers", "Other"}
    assert suggestion.confidence > 0
    assert suggestion.needs_review is True
    assert suggestion.destination_folder.startswith("Knowledge/AI_ML/")


def test_classifier_falls_back_to_misc_for_unknown_content(tmp_path: Path) -> None:
    _, _, _, _, category_repo, capture, _ = make_env(tmp_path)
    item = capture.capture_text("Grocery list: apples, bread, milk.", title="Shopping").item

    classifier = HybridClassifier()
    suggestion = classifier.classify_item(item, category_repo.list_all())

    assert suggestion.suggested_category == "Miscellaneous"
    assert suggestion.confidence_label == "low"
    assert suggestion.is_fallback is True


def test_organisation_moves_file_updates_db_and_records_history(tmp_path: Path) -> None:
    data_dir, md_store, db, item_repo, category_repo, capture, organiser = make_env(tmp_path)
    item = capture.capture_text(
        "Notes about retrieval augmented generation and vector search for LLMs.",
        title="RAG notes",
    ).item

    suggestions = organiser.suggest_for_items([item])
    assert len(suggestions) == 1
    s = suggestions[0]

    plans = [
        ApprovedOrganisation(
            item_id=item.id,
            category=s.suggested_category,
            topic=s.suggested_topic,
            tags=s.suggested_tags,
            filename=s.suggested_filename,
            confidence=s.confidence,
            suggested_category=s.suggested_category,
            suggested_topic=s.suggested_topic,
        )
    ]
    results = organiser.apply_approved(plans)
    assert len(results) == 1
    assert results[0].success is True
    assert results[0].knowledge_path

    updated = item_repo.get(item.id)
    assert updated is not None
    assert updated.status == STATUS_ORGANISED
    assert updated.knowledge_path is not None
    assert Path(updated.knowledge_path).exists()
    assert not Path(item.inbox_path).exists()

    # metadata updated in moved note
    meta, original = md_store.read_note(Path(updated.knowledge_path))
    assert meta["status"] == STATUS_ORGANISED
    assert meta["category"] == s.suggested_category
    assert meta["topic"] == s.suggested_topic
    assert "retrieval augmented generation" in original

    # classification history recorded
    with db.connect() as conn:
        rows = conn.execute("SELECT * FROM classification_history WHERE item_id = ?", (item.id,)).fetchall()
    assert len(rows) == 1
    assert rows[0]["approved_category"] == f"{s.suggested_category}/{s.suggested_topic}"


def test_no_move_without_approval(tmp_path: Path) -> None:
    data_dir, _, _, item_repo, _, capture, organiser = make_env(tmp_path)
    item = capture.capture_text("Some content", title="No move").item
    inbox_path = Path(item.inbox_path)

    # Generate suggestions only; do not apply.
    suggestions = organiser.suggest_for_items([item])
    assert len(suggestions) == 1

    fresh = item_repo.get(item.id)
    assert fresh is not None
    assert fresh.status == STATUS_INBOX
    assert fresh.knowledge_path is None
    assert inbox_path.exists()
