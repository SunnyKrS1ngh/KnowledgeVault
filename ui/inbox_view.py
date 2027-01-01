"""Inbox view - capture and review incoming items."""
from __future__ import annotations

from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QDragEnterEvent, QDropEvent
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.constants import STATUS_INBOX
from services.logging_service import get_logger
from storage.models import Item
from ui.item_preview import ItemPreview

log = get_logger()


class DropArea(QFrame):
    files_dropped = Signal(list)  # list[str]
    text_dropped = Signal(str)

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setAcceptDrops(True)
        self.setObjectName("DropArea")
        self.setStyleSheet(
            """
            QFrame#DropArea {
                border: 2px dashed #8aa0b6;
                border-radius: 10px;
                background: #f7fafc;
            }
            QFrame#DropArea[dragActive="true"] {
                border-color: #2f80ed;
                background: #eef6ff;
            }
            """
        )
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 18, 16, 18)
        title = QLabel("Drop files here to capture them")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("font-size: 15px; font-weight: 600; color: #2c3e50;")
        subtitle = QLabel("Supported: text, Markdown, PDF, images, and other files (originals preserved)")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        subtitle.setStyleSheet("color: #5f6f7f;")
        subtitle.setWordWrap(True)
        layout.addWidget(title)
        layout.addWidget(subtitle)

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:  # noqa: N802
        if event.mimeData().hasUrls() or event.mimeData().hasText():
            event.acceptProposedAction()
            self.setProperty("dragActive", True)
            self.style().unpolish(self)
            self.style().polish(self)
        else:
            event.ignore()

    def dragLeaveEvent(self, event) -> None:  # noqa: N802
        self.setProperty("dragActive", False)
        self.style().unpolish(self)
        self.style().polish(self)
        super().dragLeaveEvent(event)

    def dropEvent(self, event: QDropEvent) -> None:  # noqa: N802
        self.setProperty("dragActive", False)
        self.style().unpolish(self)
        self.style().polish(self)
        mime = event.mimeData()
        if mime.hasUrls():
            paths: list[str] = []
            for url in mime.urls():
                if url.isLocalFile():
                    paths.append(url.toLocalFile())
            if paths:
                self.files_dropped.emit(paths)
                event.acceptProposedAction()
                return
        if mime.hasText():
            text = mime.text().strip()
            if text:
                self.text_dropped.emit(text)
                event.acceptProposedAction()
                return
        event.ignore()


class TextCaptureDialog(QDialog):
    def __init__(self, parent: Optional[QWidget] = None, initial_text: str = "") -> None:
        super().__init__(parent)
        self.setWindowTitle("Capture Text")
        self.resize(700, 500)
        layout = QVBoxLayout(self)

        layout.addWidget(QLabel("Title (optional):"))
        self.title_edit = QLineEdit()
        self.title_edit.setPlaceholderText("Leave blank to use the first line")
        layout.addWidget(self.title_edit)

        layout.addWidget(QLabel("Content:"))
        self.content_edit = QPlainTextEdit()
        self.content_edit.setPlaceholderText("Paste or type the information you want to capture...")
        self.content_edit.setPlainText(initial_text)
        layout.addWidget(self.content_edit, 1)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _on_accept(self) -> None:
        if not self.content_edit.toPlainText().strip():
            QMessageBox.warning(self, "Empty content", "Please enter some text to capture.")
            return
        self.accept()

    def get_values(self) -> tuple[str, str]:
        return self.title_edit.text().strip(), self.content_edit.toPlainText()


class InboxView(QWidget):
    capture_text_requested = Signal(str, str)  # title, content
    capture_files_requested = Signal(list)      # list[str]
    delete_items_requested = Signal(list)        # list[str]
    save_item_requested = Signal(str, str, str) # item_id, title, content
    organise_requested = Signal(list)            # list[str] item_ids

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._items: list[Item] = []
        self.setAcceptDrops(True)
        self._build_ui()

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:  # noqa: N802
        if event.mimeData().hasUrls() or event.mimeData().hasText():
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event: QDropEvent) -> None:  # noqa: N802
        mime = event.mimeData()
        if mime.hasUrls():
            paths = [u.toLocalFile() for u in mime.urls() if u.isLocalFile()]
            if paths:
                self.capture_files_requested.emit(paths)
                event.acceptProposedAction()
                return
        if mime.hasText():
            text = mime.text().strip()
            if text:
                self._on_text_dropped(text)
                event.acceptProposedAction()
                return
        event.ignore()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

        # Header
        header_row = QHBoxLayout()
        title_col = QVBoxLayout()
        title = QLabel("Inbox")
        title.setStyleSheet("font-size: 22px; font-weight: 700;")
        subtitle = QLabel("Capture information here, review it, then organise it later.")
        subtitle.setStyleSheet("color: #5f6f7f;")
        title_col.addWidget(title)
        title_col.addWidget(subtitle)
        header_row.addLayout(title_col, 1)

        self.count_label = QLabel("0 items")
        self.count_label.setStyleSheet("color: #5f6f7f;")
        header_row.addWidget(self.count_label, 0, Qt.AlignmentFlag.AlignBottom)
        root.addLayout(header_row)

        # Drop area
        self.drop_area = DropArea()
        self.drop_area.files_dropped.connect(self.capture_files_requested.emit)
        self.drop_area.text_dropped.connect(self._on_text_dropped)
        root.addWidget(self.drop_area)

        # Actions
        actions = QHBoxLayout()
        self.add_text_btn = QPushButton("New Text Note")
        self.add_text_btn.clicked.connect(self._open_text_dialog)
        self.paste_btn = QPushButton("Paste from Clipboard")
        self.paste_btn.clicked.connect(self._capture_from_clipboard)
        self.import_btn = QPushButton("Import Files...")
        self.import_btn.clicked.connect(self._open_file_dialog)
        self.delete_btn = QPushButton("Delete Selected")
        self.delete_btn.clicked.connect(self._confirm_delete_selected)
        self.organise_btn = QPushButton("Organise Selected")
        self.organise_btn.clicked.connect(self._request_organise)
        self.organise_btn.setToolTip("Classify selected inbox items and review suggestions before moving them into the knowledge base.")

        actions.addWidget(self.add_text_btn)
        actions.addWidget(self.paste_btn)
        actions.addWidget(self.import_btn)
        actions.addStretch(1)
        actions.addWidget(self.delete_btn)
        actions.addWidget(self.organise_btn)
        root.addLayout(actions)

        # Main splitter: list + preview
        splitter = QSplitter(Qt.Orientation.Horizontal)

        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(6)

        list_label = QLabel("Captured items")
        list_label.setStyleSheet("font-weight: 600;")
        left_layout.addWidget(list_label)

        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["", "Title", "Type", "Captured", "Status"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        self.table.itemSelectionChanged.connect(self._on_selection_changed)
        self.table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._open_context_menu)
        left_layout.addWidget(self.table, 1)

        self.empty_label = QLabel("No captured items yet. Drop files here or paste text to get started.")
        self.empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_label.setStyleSheet("color: #6b7c8d; padding: 12px;")
        left_layout.addWidget(self.empty_label)

        splitter.addWidget(left)

        self.preview = ItemPreview()
        self.preview.save_requested.connect(self.save_item_requested.emit)
        splitter.addWidget(self.preview)
        splitter.setSizes([560, 420])

        root.addWidget(splitter, 1)

    # ---- public API ----
    def set_items(self, items: list[Item], select_id: Optional[str] = None) -> None:
        previous_id = select_id or self.preview.current_item_id()
        self._items = items

        self.table.blockSignals(True)
        self.table.setRowCount(0)
        for item in items:
            row = self.table.rowCount()
            self.table.insertRow(row)

            check = QTableWidgetItem()
            check.setFlags(
                Qt.ItemFlag.ItemIsUserCheckable
                | Qt.ItemFlag.ItemIsEnabled
                | Qt.ItemFlag.ItemIsSelectable
            )
            check.setCheckState(Qt.CheckState.Unchecked)
            check.setData(Qt.ItemDataRole.UserRole, item.id)
            self.table.setItem(row, 0, check)

            title_item = QTableWidgetItem(item.title)
            title_item.setData(Qt.ItemDataRole.UserRole, item.id)
            self.table.setItem(row, 1, title_item)
            self.table.setItem(row, 2, QTableWidgetItem(item.content_type))
            self.table.setItem(row, 3, QTableWidgetItem(self._format_dt(item.created_at)))
            self.table.setItem(row, 4, QTableWidgetItem(item.status))
        self.table.blockSignals(False)

        self.count_label.setText(f"{len(items)} item{'s' if len(items) != 1 else ''}")
        self.empty_label.setVisible(len(items) == 0)
        self.table.setVisible(True)

        # Restore selection if possible.
        target_found = False
        if previous_id:
            target_found = self._select_item_by_id(previous_id)
        if not target_found and items:
            self.table.selectRow(0)
        elif not items:
            self.preview.set_item(None)
        # If selection didn't change but we need to sync preview (e.g. after save/refresh),
        # ensure preview shows current item.
        current = self.current_item()
        if current and self.preview.current_item_id() == current.id and not self.preview.is_dirty():
            # Keep preview in sync with refreshed data.
            self.preview.set_item(current)
        elif current and self.preview.current_item_id() != current.id:
            self.preview.set_item(current)

    def selected_item_ids(self) -> list[str]:
        ids: list[str] = []
        for row in range(self.table.rowCount()):
            check = self.table.item(row, 0)
            if check and check.checkState() == Qt.CheckState.Checked:
                item_id = check.data(Qt.ItemDataRole.UserRole)
                if item_id:
                    ids.append(str(item_id))
        return ids

    def current_item(self) -> Optional[Item]:
        item_id = self._current_row_item_id()
        if not item_id:
            return None
        for item in self._items:
            if item.id == item_id:
                return item
        return None

    def refresh_preview_after_save(self, item: Item) -> None:
        self.preview.mark_saved(item)

    # ---- UI handlers ----
    def _on_text_dropped(self, text: str) -> None:
        # Ask for confirmation/title via dialog, prefilled with dropped text.
        dlg = TextCaptureDialog(self, initial_text=text)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            title, content = dlg.get_values()
            self.capture_text_requested.emit(title, content)

    def _open_text_dialog(self) -> None:
        dlg = TextCaptureDialog(self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            title, content = dlg.get_values()
            self.capture_text_requested.emit(title, content)

    def _capture_from_clipboard(self) -> None:
        text = QApplication.clipboard().text()
        if not text or not text.strip():
            QMessageBox.information(self, "Clipboard empty", "No text found in the clipboard.")
            return
        dlg = TextCaptureDialog(self, initial_text=text)
        dlg.setWindowTitle("Capture from Clipboard")
        if dlg.exec() == QDialog.DialogCode.Accepted:
            title, content = dlg.get_values()
            self.capture_text_requested.emit(title, content)

    def _open_file_dialog(self) -> None:
        paths, _ = QFileDialog.getOpenFileNames(
            self,
            "Select files to capture",
            str(Path.home()),
            "All supported (*.txt *.md *.markdown *.pdf *.png *.jpg *.jpeg *.gif *.bmp *.webp *.tif *.tiff);;All files (*.*)",
        )
        if paths:
            self.capture_files_requested.emit(paths)

    def _on_selection_changed(self) -> None:
        if not self.preview.confirm_discard_if_dirty():
            # Revert selection to current preview item.
            current = self.preview.current_item_id()
            if current:
                self.table.blockSignals(True)
                self._select_item_by_id(current)
                self.table.blockSignals(False)
            return
        item = self.current_item()
        self.preview.set_item(item)

    def _confirm_delete_selected(self) -> None:
        ids = self.selected_item_ids()
        # If none checked, fall back to current row.
        if not ids:
            current = self._current_row_item_id()
            if current:
                ids = [current]
        if not ids:
            QMessageBox.information(self, "No selection", "Select an item to delete.")
            return
        count = len(ids)
        msg = f"Delete {count} selected item{'s' if count != 1 else ''}? This will remove the inbox record and its captured file."
        res = QMessageBox.question(
            self,
            "Confirm delete",
            msg,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if res == QMessageBox.StandardButton.Yes:
            self.delete_items_requested.emit(ids)

    def _request_organise(self) -> None:
        ids = self.selected_item_ids()
        if not ids:
            # Fall back to current row for convenience.
            current = self._current_row_item_id()
            if current:
                ids = [current]
        if not ids:
            QMessageBox.information(self, "No selection", "Select one or more inbox items to organise.")
            return
        self.organise_requested.emit(ids)

    def _open_context_menu(self, pos) -> None:
        row = self.table.rowAt(pos.y())
        if row < 0:
            return
        self.table.selectRow(row)
        menu = QMenu(self)
        delete_action = menu.addAction("Delete")
        chosen = menu.exec(self.table.viewport().mapToGlobal(pos))
        if chosen == delete_action:
            self._confirm_delete_selected()

    def _current_row_item_id(self) -> Optional[str]:
        row = self.table.currentRow()
        if row < 0:
            return None
        item = self.table.item(row, 1)
        if not item:
            return None
        value = item.data(Qt.ItemDataRole.UserRole)
        return str(value) if value else None

    def _select_item_by_id(self, item_id: str) -> bool:
        for row in range(self.table.rowCount()):
            item = self.table.item(row, 1)
            if item and item.data(Qt.ItemDataRole.UserRole) == item_id:
                self.table.selectRow(row)
                return True
        return False

    @staticmethod
    def _format_dt(value: str) -> str:
        # Keep it readable but don't over-parse; ISO strings sort/compare well already.
        # Show "YYYY-MM-DD HH:MM" when possible.
        if "T" in value:
            date_part, time_part = value.split("T", 1)
            time_part = time_part.split("+", 1)[0].split("-", 1)[0]
            return f"{date_part} {time_part[:5]}"
        return value
