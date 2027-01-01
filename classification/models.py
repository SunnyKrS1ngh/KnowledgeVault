"""Classification result models."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class ClassificationSuggestion:
    item_id: str
    title: str
    suggested_category: str
    suggested_topic: str
    suggested_tags: list[str] = field(default_factory=list)
    suggested_filename: str = ""
    summary: str = ""
    confidence: float = 0.0
    confidence_label: str = "low"  # low / medium / high
    destination_folder: str = ""
    reason: str = ""
    is_fallback: bool = False
    needs_review: bool = True
    # Resolved IDs when matched to existing categories/topics (optional)
    category_id: Optional[int] = None
    topic_id: Optional[int] = None
    # Phase 4
    related_item_ids: list[str] = field(default_factory=list)
    suggested_new_topic: str = ""
