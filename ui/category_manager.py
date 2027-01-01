"""Simple category/topic management dialog (Phase 2)."""
from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QPlainTextEdit,
    QVBoxLayout,
    QWidget,
)

from services.logging_service import get_logger
from storage.category_repository import CategoryRepository
from storage.models import Category

log = get_logger()


class CategoryManagerDialog(QDialog):
    def __init__(self, category_repo: CategoryRepository, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.repo = category_repo
        self.setWindowTitle("Manage Categories and Topics")
        self.resize(900, 520)
        self._categories: list[Category] = []
        self._topics: list[Category] = []
        self._build_ui()
        self._reload_categories()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.addWidget(QLabel("Manage main categories and topics. Keywords/descriptions are used by the heuristic classifier."))

        body = QHBoxLayout()
        root.addLayout(body, 1)

        # Categories column
        left = QVBoxLayout()
        left.addWidget(QLabel("Main categories"))
        self.cat_list = QListWidget()
        self.cat_list.currentItemChanged.connect(self._on_category_selected)
        left.addWidget(self.cat_list, 1)
        cat_btns = QHBoxLayout()
        add_cat = QPushButton("Add")
        add_cat.clicked.connect(self._add_category)
        del_cat = QPushButton("Delete")
        del_cat.clicked.connect(self._delete_category)
        cat_btns.addWidget(add_cat)
        cat_btns.addWidget(del_cat)
        left.addLayout(cat_btns)
        body.addLayout(left, 1)

        # Topics column
        mid = QVBoxLayout()
        mid.addWidget(QLabel("Topics (subcategories)"))
        self.topic_list = QListWidget()
        self.topic_list.currentItemChanged.connect(self._on_topic_selected)
        mid.addWidget(self.topic_list, 1)
        topic_btns = QHBoxLayout()
        add_topic = QPushButton("Add")
        add_topic.clicked.connect(self._add_topic)
        del_topic = QPushButton("Delete")
        del_topic.clicked.connect(self._delete_topic)
        topic_btns.addWidget(add_topic)
        topic_btns.addWidget(del_topic)
        mid.addLayout(topic_btns)
        body.addLayout(mid, 1)

        # Editor column
        right = QVBoxLayout()
        right.addWidget(QLabel("Selected item details"))
        right.addWidget(QLabel("Name"))
        self.name_edit = QLineEdit()
        right.addWidget(self.name_edit)
        right.addWidget(QLabel("Description"))
        self.desc_edit = QPlainTextEdit()
        self.desc_edit.setMaximumHeight(120)
        right.addWidget(self.desc_edit)
        right.addWidget(QLabel("Keywords (comma or newline separated)"))
        self.keywords_edit = QPlainTextEdit()
        self.keywords_edit.setMaximumHeight(120)
        right.addWidget(self.keywords_edit)
        save_btn = QPushButton("Save Changes")
        save_btn.clicked.connect(self._save_current)
        right.addWidget(save_btn)
        right.addStretch(1)
        body.addLayout(right, 2)

        close_row = QHBoxLayout()
        close_row.addStretch(1)
        close = QPushButton("Close")
        close.clicked.connect(self.accept)
        close_row.addWidget(close)
        root.addLayout(close_row)

        self._current_kind: Optional[str] = None  # 'category' or 'topic'
        self._current_id: Optional[int] = None

    def _reload_categories(self, select_id: Optional[int] = None) -> None:
        self._categories = self.repo.list_main_categories()
        self.cat_list.clear()
        for cat in self._categories:
            item = QListWidgetItem(cat.name)
            item.setData(Qt.ItemDataRole.UserRole, cat.id)
            self.cat_list.addItem(item)
        if select_id is not None:
            self._select_in_list(self.cat_list, select_id)
        elif self.cat_list.count() > 0:
            self.cat_list.setCurrentRow(0)
        else:
            self._load_topics(None)

    def _load_topics(self, parent_id: Optional[int], select_id: Optional[int] = None) -> None:
        self.topic_list.clear()
        self._topics = self.repo.list_topics(parent_id) if parent_id is not None else []
        for t in self._topics:
            item = QListWidgetItem(t.name)
            item.setData(Qt.ItemDataRole.UserRole, t.id)
            self.topic_list.addItem(item)
        if select_id is not None:
            self._select_in_list(self.topic_list, select_id)

    def _select_in_list(self, widget: QListWidget, item_id: int) -> None:
        for i in range(widget.count()):
            it = widget.item(i)
            if it and it.data(Qt.ItemDataRole.UserRole) == item_id:
                widget.setCurrentRow(i)
                return

    def _current_category(self) -> Optional[Category]:
        row = self.cat_list.currentRow()
        if row < 0 or row >= len(self._categories):
            return None
        # reload-safe: look up by id
        item = self.cat_list.currentItem()
        if not item:
            return None
        cat_id = item.data(Qt.ItemDataRole.UserRole)
        return self.repo.get(int(cat_id)) if cat_id is not None else None

    def _current_topic(self) -> Optional[Category]:
        item = self.topic_list.currentItem()
        if not item:
            return None
        topic_id = item.data(Qt.ItemDataRole.UserRole)
        return self.repo.get(int(topic_id)) if topic_id is not None else None

    def _on_category_selected(self, current, _previous) -> None:
        cat = self._current_category()
        if cat is None:
            self._current_kind = None
            self._current_id = None
            self.name_edit.clear(); self.desc_edit.clear(); self.keywords_edit.clear()
            self._load_topics(None)
            return
        self._current_kind = "category"
        self._current_id = cat.id
        self.name_edit.setText(cat.name)
        self.desc_edit.setPlainText(cat.description)
        self.keywords_edit.setPlainText(cat.keywords)
        self._load_topics(cat.id)

    def _on_topic_selected(self, current, _previous) -> None:
        topic = self._current_topic()
        if topic is None:
            # fall back to selected category
            cat = self._current_category()
            if cat:
                self._on_category_selected(self.cat_list.currentItem(), None)
            return
        self._current_kind = "topic"
        self._current_id = topic.id
        self.name_edit.setText(topic.name)
        self.desc_edit.setPlainText(topic.description)
        self.keywords_edit.setPlainText(topic.keywords)

    def _add_category(self) -> None:
        try:
            cat = self.repo.create(name="New_Category", description="", keywords="")
            self._reload_categories(select_id=cat.id)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Could not create category:\n{e}")

    def _add_topic(self) -> None:
        cat = self._current_category()
        if cat is None:
            QMessageBox.information(self, "No category", "Select a main category first.")
            return
        try:
            topic = self.repo.create(name="New_Topic", description="", keywords="", parent_category_id=cat.id)
            self._load_topics(cat.id, select_id=topic.id)
            self._select_in_list(self.topic_list, topic.id)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Could not create topic:\n{e}")

    def _delete_category(self) -> None:
        cat = self._current_category()
        if cat is None:
            return
        res = QMessageBox.question(self, "Delete category", f"Delete category '{cat.name}' and its topics?")
        if res != QMessageBox.StandardButton.Yes:
            return
        try:
            self.repo.delete(cat.id)
            self._reload_categories()
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Could not delete category:\n{e}")

    def _delete_topic(self) -> None:
        topic = self._current_topic()
        if topic is None:
            return
        res = QMessageBox.question(self, "Delete topic", f"Delete topic '{topic.name}'?")
        if res != QMessageBox.StandardButton.Yes:
            return
        parent_id = topic.parent_category_id
        try:
            self.repo.delete(topic.id)
            self._load_topics(parent_id)
            # Refresh category editor state
            cat = self._current_category()
            if cat:
                self._on_category_selected(self.cat_list.currentItem(), None)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Could not delete topic:\n{e}")

    def _save_current(self) -> None:
        if self._current_kind is None or self._current_id is None:
            return
        name = self.name_edit.text().strip()
        desc = self.desc_edit.toPlainText().strip()
        keywords = self.keywords_edit.toPlainText().strip()
        if not name:
            QMessageBox.warning(self, "Missing name", "Name cannot be empty.")
            return
        try:
            self.repo.update(self._current_id, name=name, description=desc, keywords=keywords)
            if self._current_kind == "category":
                self._reload_categories(select_id=self._current_id)
            else:
                topic = self.repo.get(self._current_id)
                parent_id = topic.parent_category_id if topic else None
                self._load_topics(parent_id, select_id=self._current_id)
                if parent_id is not None:
                    self._select_in_list(self.cat_list, parent_id)
            QMessageBox.information(self, "Saved", "Changes saved.")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Could not save changes:\n{e}")
