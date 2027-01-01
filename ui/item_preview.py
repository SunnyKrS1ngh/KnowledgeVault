"""Item preview/edit panel."""
from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from storage.models import Item


class ItemPreview(QWidget):
    save_requested = Signal(str, str, str)  # item_id, title, content
    summary_requested = Signal(str)  # item_id
    tags_requested = Signal(str)     # item_id

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._current_item: Optional[Item] = None
        self._dirty = False
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        header = QLabel("Preview")
        header.setStyleSheet("font-size: 16px; font-weight: 600;")
        layout.addWidget(header)

        self.meta_group = QGroupBox("Details")
        form = QFormLayout(self.meta_group)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)

        self.title_edit = QLineEdit()
        self.title_edit.setPlaceholderText("Item title")
        self.title_edit.textChanged.connect(self._mark_dirty)

        self.type_label = QLabel("-")
        self.captured_label = QLabel("-")
        self.status_label = QLabel("-")
        self.source_label = QLabel("-")
        self.source_label.setWordWrap(True)

        form.addRow("Title:", self.title_edit)
        form.addRow("Type:", self.type_label)
        form.addRow("Captured:", self.captured_label)
        form.addRow("Status:", self.status_label)
        form.addRow("Source:", self.source_label)
        layout.addWidget(self.meta_group)

        content_label = QLabel("Original Content")
        content_label.setStyleSheet("font-weight: 600;")
        layout.addWidget(content_label)

        self.content_edit = QPlainTextEdit()
        self.content_edit.setPlaceholderText("Select an item to preview its content.")
        self.content_edit.textChanged.connect(self._mark_dirty)
        self.content_edit.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        layout.addWidget(self.content_edit, 1)

        btn_row = QHBoxLayout()
        self.summary_btn = QPushButton("Generate Summary (AI)")
        self.summary_btn.setToolTip("Generate an AI summary using the configured local AI provider (Phase 4). Original content is preserved.")
        self.summary_btn.clicked.connect(self._on_summary)
        self.tags_btn = QPushButton("Suggest Tags (AI)")
        self.tags_btn.setToolTip("Suggest tags using the configured local AI provider (Phase 4).")
        self.tags_btn.clicked.connect(self._on_tags)
        btn_row.addWidget(self.summary_btn)
        btn_row.addWidget(self.tags_btn)
        btn_row.addStretch(1)
        self.save_btn = QPushButton("Save Changes")
        self.save_btn.clicked.connect(self._on_save)
        self.save_btn.setEnabled(False)
        btn_row.addWidget(self.save_btn)
        layout.addLayout(btn_row)

        self.set_item(None)

    def _mark_dirty(self) -> None:
        if self._current_item is None:
            self._dirty = False
            self.save_btn.setEnabled(False)
            return
        self._dirty = True
        self.save_btn.setEnabled(True)

    def current_item_id(self) -> Optional[str]:
        return self._current_item.id if self._current_item else None

    def is_dirty(self) -> bool:
        return self._dirty

    def set_item(self, item: Optional[Item]) -> None:
        self._current_item = item
        # Block signals while populating fields to avoid false dirty state.
        self.title_edit.blockSignals(True)
        self.content_edit.blockSignals(True)
        if item is None:
            self.title_edit.clear()
            self.title_edit.setEnabled(False)
            self.content_edit.clear()
            self.content_edit.setEnabled(False)
            self.type_label.setText("-")
            self.captured_label.setText("-")
            self.status_label.setText("-")
            self.source_label.setText("-")
            self.save_btn.setEnabled(False)
            self.summary_btn.setEnabled(False)
            self.tags_btn.setEnabled(False)
            self._dirty = False
        else:
            self.title_edit.setEnabled(True)
            self.content_edit.setEnabled(True)
            self.title_edit.setText(item.title)
            self.content_edit.setPlainText(item.original_content)
            self.type_label.setText(item.content_type)
            self.captured_label.setText(item.created_at)
            self.status_label.setText(item.status)
            self.source_label.setText(item.source_filename or "(captured text)")
            self._dirty = False
            self.save_btn.setEnabled(False)
            self.summary_btn.setEnabled(True)
            self.tags_btn.setEnabled(True)
        self.title_edit.blockSignals(False)
        self.content_edit.blockSignals(False)

    def confirm_discard_if_dirty(self) -> bool:
        """Return True if it's safe to proceed (not dirty, or user chose to discard)."""
        if not self._dirty or self._current_item is None:
            return True
        res = QMessageBox.question(
            self,
            "Unsaved changes",
            "You have unsaved changes to this item. Discard them?",
            QMessageBox.StandardButton.Discard | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel,
        )
        return res == QMessageBox.StandardButton.Discard

    def _on_save(self) -> None:
        if self._current_item is None:
            return
        title = self.title_edit.text().strip()
        if not title:
            QMessageBox.warning(self, "Missing title", "Title cannot be empty.")
            return
        content = self.content_edit.toPlainText()
        self.save_requested.emit(self._current_item.id, title, content)

    def _on_summary(self) -> None:
        if self._current_item is not None:
            self.summary_requested.emit(self._current_item.id)

    def _on_tags(self) -> None:
        if self._current_item is not None:
            self.tags_requested.emit(self._current_item.id)

    def mark_saved(self, item: Item) -> None:
        # Refresh with the saved item.
        self.set_item(item)
