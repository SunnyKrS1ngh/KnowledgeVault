"""Data models for KnowledgeDrop."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Item:
    id: str
    title: str
    original_content: str
    source_filename: Optional[str]
    content_type: str
    inbox_path: Optional[str]
    knowledge_path: Optional[str]
    status: str
    created_at: str
    updated_at: str


@dataclass
class NewItem:
    """Payload for creating a new inbox item."""

    id: str
    title: str
    original_content: str
    source_filename: Optional[str]
    content_type: str
    inbox_path: str
    status: str
    created_at: str
    updated_at: str


@dataclass
class Category:
    id: int
    name: str
    description: str
    keywords: str
    parent_category_id: Optional[int]
    created_at: str
    children: list["Category"] = field(default_factory=list)
