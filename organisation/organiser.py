"""Organisation service (Phase 2).

Produces classification suggestions and applies approved moves safely.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from app.constants import STATUS_ORGANISED
from classification.classifier import HybridClassifier
from classification.models import ClassificationSuggestion
from services.logging_service import get_logger
from storage.category_repository import CategoryRepository
from storage.database import Database
from storage.markdown_storage import MarkdownStorage, now_iso, slugify_filename
from storage.models import Item
from storage.repository import ItemRepository

log = get_logger()


@dataclass
class ApprovedOrganisation:
    item_id: str
    category: str
    topic: str
    tags: list[str]
    filename: str
    confidence: float
    suggested_category: str
    suggested_topic: str


@dataclass
class OrganisationResult:
    item_id: str
    success: bool
    message: str
    knowledge_path: Optional[str] = None


class OrganisationService:
    def __init__(
        self,
        db: Database,
        item_repo: ItemRepository,
        category_repo: CategoryRepository,
        md_store: MarkdownStorage,
        classifier: Optional[HybridClassifier] = None,
    ) -> None:
        self.db = db
        self.item_repo = item_repo
        self.category_repo = category_repo
        self.md_store = md_store
        self.classifier = classifier or HybridClassifier()

    def suggest_for_items(self, items: list[Item]) -> list[ClassificationSuggestion]:
        categories = self.category_repo.list_all()
        # Existing organised items for related-note suggestions (offline).
        try:
            organised = self.item_repo.list_by_status(STATUS_ORGANISED)
        except Exception:
            organised = []
        suggestions: list[ClassificationSuggestion] = []
        for item in items:
            suggestion = self.classifier.classify_item(item, categories)
            if suggestion.is_fallback or suggestion.confidence_label == "low":
                suggestion.suggested_new_topic = self.classifier.suggest_new_topic_name(item)
            try:
                suggestion.related_item_ids = self.classifier.find_related_items(item, organised)
            except Exception:
                suggestion.related_item_ids = []
            suggestions.append(suggestion)
        return suggestions

    def apply_approved(self, suggestions: list[ApprovedOrganisation]) -> list[OrganisationResult]:
        results: list[OrganisationResult] = []
        for plan in suggestions:
            try:
                path = self._organise_one(plan)
                results.append(OrganisationResult(item_id=plan.item_id, success=True, message="Organised", knowledge_path=path))
            except Exception as e:
                log.exception("Failed to organise item %s", plan.item_id)
                results.append(OrganisationResult(item_id=plan.item_id, success=False, message=str(e)))
        return results

    def _organise_one(self, plan: ApprovedOrganisation) -> str:
        item = self.item_repo.get(plan.item_id)
        if item is None:
            raise ValueError(f"Item not found: {plan.item_id}")
        if not item.inbox_path:
            raise ValueError(f"Item has no inbox file: {plan.item_id}")

        source = Path(item.inbox_path)
        if not source.exists():
            raise FileNotFoundError(f"Inbox file not found: {source}")

        category = slugify_filename(plan.category) or "Miscellaneous"
        topic = slugify_filename(plan.topic) or "Other"
        filename = self._safe_filename(plan.filename or item.title)

        target_dir = self.md_store.knowledge_dir / category / topic
        target_dir.mkdir(parents=True, exist_ok=True)
        target = self.md_store.unique_path(target_dir, filename)

        # Read existing note to preserve structure/content.
        raw = source.read_text(encoding="utf-8")
        meta, original = self.md_store.parse_note(raw)

        # Update metadata for organised note.
        meta["title"] = item.title
        meta["category"] = category
        meta["topic"] = topic
        meta["tags"] = plan.tags
        meta["status"] = STATUS_ORGANISED
        ts = now_iso()
        meta["updated_at"] = ts
        meta["organised_at"] = ts

        # Preserve any tail sections (e.g. AI Summary) from original note.
        _, body = self.md_store._split_frontmatter(raw)
        tail = self.md_store._extract_tail_after_original(body)
        rendered = self.md_store._render_note(meta, original, tail=tail)

        # Write target first (safe). Do not delete source until DB is updated.
        self.md_store._atomic_write_text(target, rendered)

        previous_category = None
        # previous category is unknown in Phase 1; keep None.
        try:
            self._commit_db_move(
                item_id=item.id,
                knowledge_path=str(target),
                updated_at=ts,
                previous_category=previous_category,
                suggested_category=f"{plan.suggested_category}/{plan.suggested_topic}",
                approved_category=f"{category}/{topic}",
                confidence=plan.confidence,
            )
        except Exception:
            # Roll back created target file to avoid orphan knowledge files.
            try:
                if target.exists():
                    target.unlink()
            except Exception:
                log.warning("Failed to roll back target file after DB error: %s", target)
            raise

        # DB committed: remove original inbox file. If this fails, we have a duplicate but no data loss.
        try:
            if source.resolve() != target.resolve() and source.exists():
                source.unlink()
        except Exception as e:
            log.warning("Organised item %s but failed to remove inbox source %s: %s", item.id, source, e)

        log.info("Organised item %s -> %s", item.id, target)
        return str(target)

    def _commit_db_move(
        self,
        *,
        item_id: str,
        knowledge_path: str,
        updated_at: str,
        previous_category: Optional[str],
        suggested_category: str,
        approved_category: str,
        confidence: float,
    ) -> None:
        with self.db.connect() as conn:
            conn.execute(
                """
                UPDATE items
                SET status = ?, knowledge_path = ?, updated_at = ?
                WHERE id = ?
                """,
                (STATUS_ORGANISED, knowledge_path, updated_at, item_id),
            )
            conn.execute(
                """
                INSERT INTO classification_history (
                    item_id, previous_category, suggested_category, approved_category, confidence, created_at
                ) VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    item_id,
                    previous_category,
                    suggested_category,
                    approved_category,
                    float(confidence),
                    updated_at,
                ),
            )

    def _safe_filename(self, name: str) -> str:
        name = (name or "").strip()
        if not name:
            name = "untitled.md"
        # Ensure .md extension for knowledge notes.
        p = Path(name)
        stem = slugify_filename(p.stem)
        return f"{stem}.md"
