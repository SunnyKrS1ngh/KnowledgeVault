"""Repository for item persistence."""
from __future__ import annotations

from typing import Optional

from storage.database import Database
from storage.models import Item, NewItem


class ItemRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def create(self, item: NewItem) -> None:
        with self.db.connect() as conn:
            conn.execute(
                """
                INSERT INTO items (
                    id, title, original_content, source_filename, content_type,
                    inbox_path, knowledge_path, status, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, NULL, ?, ?, ?)
                """,
                (
                    item.id,
                    item.title,
                    item.original_content,
                    item.source_filename,
                    item.content_type,
                    item.inbox_path,
                    item.status,
                    item.created_at,
                    item.updated_at,
                ),
            )

    def list_by_status(self, status: str) -> list[Item]:
        with self.db.connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM items
                WHERE status = ?
                ORDER BY datetime(created_at) DESC, rowid DESC
                """,
                (status,),
            ).fetchall()
        return [self._row_to_item(r) for r in rows]

    def list_all(self) -> list[Item]:
        with self.db.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM items ORDER BY datetime(created_at) DESC, rowid DESC"
            ).fetchall()
        return [self._row_to_item(r) for r in rows]

    def get(self, item_id: str) -> Optional[Item]:
        with self.db.connect() as conn:
            row = conn.execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone()
        return self._row_to_item(row) if row else None

    def update_content(self, item_id: str, *, title: str, original_content: str, updated_at: str) -> None:
        with self.db.connect() as conn:
            conn.execute(
                """
                UPDATE items
                SET title = ?, original_content = ?, updated_at = ?
                WHERE id = ?
                """,
                (title, original_content, updated_at, item_id),
            )

    def update_inbox_path(self, item_id: str, inbox_path: str, updated_at: str) -> None:
        with self.db.connect() as conn:
            conn.execute(
                "UPDATE items SET inbox_path = ?, updated_at = ? WHERE id = ?",
                (inbox_path, updated_at, item_id),
            )

    def mark_organised(self, item_id: str, *, knowledge_path: str, updated_at: str) -> None:
        with self.db.connect() as conn:
            conn.execute(
                """
                UPDATE items
                SET status = ?, knowledge_path = ?, updated_at = ?
                WHERE id = ?
                """,
                ("organised", knowledge_path, updated_at, item_id),
            )

    def delete(self, item_id: str) -> None:
        with self.db.connect() as conn:
            conn.execute("DELETE FROM items WHERE id = ?", (item_id,))

    @staticmethod
    def _row_to_item(row) -> Item:
        return Item(
            id=row["id"],
            title=row["title"],
            original_content=row["original_content"] or "",
            source_filename=row["source_filename"],
            content_type=row["content_type"],
            inbox_path=row["inbox_path"],
            knowledge_path=row["knowledge_path"],
            status=row["status"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )
