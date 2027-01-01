"""Repository for categories/topics."""
from __future__ import annotations

from typing import Optional

from storage.database import Database
from storage.markdown_storage import now_iso
from storage.models import Category


class CategoryRepository:
    def __init__(self, db: Database) -> None:
        self.db = db

    def list_all(self) -> list[Category]:
        with self.db.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM categories ORDER BY parent_category_id IS NOT NULL, name COLLATE NOCASE"
            ).fetchall()
        return [self._row_to_category(r) for r in rows]

    def list_main_categories(self) -> list[Category]:
        with self.db.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM categories WHERE parent_category_id IS NULL ORDER BY name COLLATE NOCASE"
            ).fetchall()
        return [self._row_to_category(r) for r in rows]

    def list_topics(self, parent_id: int) -> list[Category]:
        with self.db.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM categories WHERE parent_category_id = ? ORDER BY name COLLATE NOCASE",
                (parent_id,),
            ).fetchall()
        return [self._row_to_category(r) for r in rows]

    def get(self, category_id: int) -> Optional[Category]:
        with self.db.connect() as conn:
            row = conn.execute("SELECT * FROM categories WHERE id = ?", (category_id,)).fetchone()
        return self._row_to_category(row) if row else None

    def get_by_name(self, name: str, parent_category_id: Optional[int] = None) -> Optional[Category]:
        with self.db.connect() as conn:
            if parent_category_id is None:
                row = conn.execute(
                    "SELECT * FROM categories WHERE name = ? AND parent_category_id IS NULL",
                    (name,),
                ).fetchone()
            else:
                row = conn.execute(
                    "SELECT * FROM categories WHERE name = ? AND parent_category_id = ?",
                    (name, parent_category_id),
                ).fetchone()
        return self._row_to_category(row) if row else None

    def create(
        self,
        *,
        name: str,
        description: str = "",
        keywords: str = "",
        parent_category_id: Optional[int] = None,
    ) -> Category:
        name = name.strip()
        if not name:
            raise ValueError("Category name cannot be empty.")
        created_at = now_iso()
        with self.db.connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO categories (name, description, keywords, parent_category_id, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (name, description.strip(), keywords.strip(), parent_category_id, created_at),
            )
            new_id = int(cur.lastrowid)
        cat = self.get(new_id)
        if cat is None:
            raise RuntimeError("Failed to create category.")
        return cat

    def update(
        self,
        category_id: int,
        *,
        name: str,
        description: str = "",
        keywords: str = "",
    ) -> None:
        name = name.strip()
        if not name:
            raise ValueError("Category name cannot be empty.")
        with self.db.connect() as conn:
            conn.execute(
                "UPDATE categories SET name = ?, description = ?, keywords = ? WHERE id = ?",
                (name, description.strip(), keywords.strip(), category_id),
            )

    def delete(self, category_id: int) -> None:
        with self.db.connect() as conn:
            # Delete children topics first (FK is SET NULL by schema, but we want explicit cleanup).
            conn.execute("DELETE FROM categories WHERE parent_category_id = ?", (category_id,))
            conn.execute("DELETE FROM categories WHERE id = ?", (category_id,))

    def ensure_defaults(self) -> None:
        """Seed default categories/topics if none exist."""
        if self.list_main_categories():
            return
        defaults: list[dict] = [
            {
                "name": "AI_ML",
                "description": "Artificial intelligence and machine learning topics",
                "keywords": "ai, ml, machine learning, deep learning, neural network, model, llm, transformer",
                "topics": [
                    {"name": "Transformers", "description": "Transformer architectures and attention", "keywords": "transformer, attention, self-attention, encoder, decoder, bert, gpt"},
                    {"name": "RAG", "description": "Retrieval-augmented generation", "keywords": "rag, retrieval, augmented generation, vector search, embeddings retrieval"},
                    {"name": "Mechanistic_Interpretability", "description": "Mechanistic interpretability and model internals", "keywords": "mechanistic interpretability, circuits, features, superposition, sae, sparse autoencoder"},
                    {"name": "Other", "description": "Other AI/ML topics", "keywords": ""},
                ],
            },
            {
                "name": "Software_Engineering",
                "description": "Software engineering practices and design",
                "keywords": "software engineering, architecture, design, testing, refactor, system design",
                "topics": [
                    {"name": "Other", "description": "General software engineering notes", "keywords": ""},
                ],
            },
            {
                "name": "Programming",
                "description": "Programming languages, libraries, and coding notes",
                "keywords": "python, javascript, code, programming, function, library, api, script",
                "topics": [
                    {"name": "Other", "description": "General programming notes", "keywords": ""},
                ],
            },
            {
                "name": "Research",
                "description": "Research papers and academic notes",
                "keywords": "paper, research, study, experiment, arxiv, methodology, results",
                "topics": [
                    {"name": "Other", "description": "General research notes", "keywords": ""},
                ],
            },
            {
                "name": "Miscellaneous",
                "description": "Items that do not clearly fit other categories",
                "keywords": "",
                "topics": [
                    {"name": "Other", "description": "Uncategorized or mixed notes", "keywords": ""},
                ],
            },
        ]
        for entry in defaults:
            existing = self.get_by_name(entry["name"], None)
            if existing is None:
                parent = self.create(
                    name=entry["name"],
                    description=entry["description"],
                    keywords=entry["keywords"],
                    parent_category_id=None,
                )
            else:
                parent = existing
            for topic in entry.get("topics", []):
                if self.get_by_name(topic["name"], parent.id) is None:
                    self.create(
                        name=topic["name"],
                        description=topic["description"],
                        keywords=topic["keywords"],
                        parent_category_id=parent.id,
                    )

    @staticmethod
    def _row_to_category(row) -> Category:
        return Category(
            id=int(row["id"]),
            name=row["name"],
            description=row["description"] or "",
            keywords=row["keywords"] or "",
            parent_category_id=row["parent_category_id"],
            created_at=row["created_at"],
            children=[],
        )
