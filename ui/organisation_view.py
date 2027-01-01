"""Organisation review dialog (Phase 2)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
    QHeaderView,
    QAbstractItemView,
)

from classification.models import ClassificationSuggestion
from organisation.organiser import ApprovedOrganisation


class OrganisationDialog(QDialog):
    def __init__(self, suggestions: list[ClassificationSuggestion], parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Review Organisation")
        self.resize(1100, 560)
        self._suggestions = suggestions
        self._approved: list[ApprovedOrganisation] = []
        self._build_ui()
        self._load()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)

        title = QLabel("Review and approve organisation")
        title.setStyleSheet("font-size: 18px; font-weight: 700;")
        layout.addWidget(title)

        desc = QLabel(
            "Suggestions are heuristic (keyword + TF-IDF), not semantic understanding. "
            "Review every item, edit as needed, then approve. Nothing is moved until you click Approve."
        )
        desc.setWordWrap(True)
        desc.setStyleSheet("color: #5f6f7f;")
        layout.addWidget(desc)

        self.table = QTableWidget(0, 8)
        self.table.setHorizontalHeaderLabels([
            "Item", "Category", "Topic", "Tags (comma-separated)", "Filename", "Confidence", "Destination", "Reason"
        ])
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(6, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(7, QHeaderView.ResizeMode.Stretch)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().setVisible(False)
        layout.addWidget(self.table, 1)

        hint = QLabel("Tip: double-click Category/Topic/Tags/Filename cells to edit. Low-confidence items are flagged but still require your approval.")
        hint.setWordWrap(True)
        hint.setStyleSheet("color: #7a5b00;")
        layout.addWidget(hint)

        btn_row = QHBoxLayout()
        self.auto_fix_btn = QPushButton("Reset to Suggestions")
        self.auto_fix_btn.clicked.connect(self._load)
        btn_row.addWidget(self.auto_fix_btn)
        btn_row.addStretch(1)

        self.buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Cancel | QDialogButtonBox.StandardButton.Ok
        )
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Approve && Move")
        self.buttons.accepted.connect(self._on_accept)
        self.buttons.rejected.connect(self.reject)
        btn_row.addWidget(self.buttons)
        layout.addLayout(btn_row)

    def _load(self) -> None:
        self.table.setRowCount(0)
        for s in self._suggestions:
            row = self.table.rowCount()
            self.table.insertRow(row)

            item_cell = QTableWidgetItem(s.title)
            item_cell.setFlags(item_cell.flags() & ~Qt.ItemFlag.ItemIsEditable)
            item_cell.setData(Qt.ItemDataRole.UserRole, s.item_id)
            item_cell.setToolTip(f"Item ID: {s.item_id}")
            self.table.setItem(row, 0, item_cell)

            self.table.setItem(row, 1, QTableWidgetItem(s.suggested_category))
            self.table.setItem(row, 2, QTableWidgetItem(s.suggested_topic))
            self.table.setItem(row, 3, QTableWidgetItem(", ".join(s.suggested_tags)))
            self.table.setItem(row, 4, QTableWidgetItem(s.suggested_filename))

            conf_text = f"{s.confidence:.2f} ({s.confidence_label})"
            conf_item = QTableWidgetItem(conf_text)
            conf_item.setFlags(conf_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            if s.confidence_label == "low":
                conf_item.setToolTip("Low confidence - manual review required")
            elif s.confidence_label == "medium":
                conf_item.setToolTip("Medium confidence - please review")
            else:
                conf_item.setToolTip("High confidence (heuristic) - still review before approving")
            self.table.setItem(row, 5, conf_item)

            dest_item = QTableWidgetItem(s.destination_folder)
            dest_item.setFlags(dest_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(row, 6, dest_item)

            reason_text = s.reason
            extras: list[str] = []
            if s.suggested_new_topic:
                extras.append(f"Suggested new topic (optional): {s.suggested_new_topic}")
            if s.related_item_ids:
                extras.append(f"Related notes: {len(s.related_item_ids)}")
            if extras:
                reason_text = reason_text + " | " + " | ".join(extras)
            reason_item = QTableWidgetItem(reason_text)
            reason_item.setFlags(reason_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            reason_item.setToolTip(reason_text)
            self.table.setItem(row, 7, reason_item)

            # Store original suggestion values for history.
            item_cell.setData(Qt.ItemDataRole.UserRole + 1, s.suggested_category)
            item_cell.setData(Qt.ItemDataRole.UserRole + 2, s.suggested_topic)
            item_cell.setData(Qt.ItemDataRole.UserRole + 3, s.confidence)

        self.table.cellChanged.connect(self._on_cell_changed)

    def _on_cell_changed(self, row: int, column: int) -> None:
        # Update destination preview when category/topic changes.
        if column not in (1, 2):
            return
        cat = (self.table.item(row, 1).text() if self.table.item(row, 1) else "").strip()
        topic = (self.table.item(row, 2).text() if self.table.item(row, 2) else "").strip()
        dest = f"Knowledge/{cat or 'Miscellaneous'}/{topic or 'Other'}/"
        dest_item = self.table.item(row, 6)
        if dest_item:
            self.table.blockSignals(True)
            dest_item.setText(dest)
            self.table.blockSignals(False)

    def _on_accept(self) -> None:
        plans: list[ApprovedOrganisation] = []
        for row in range(self.table.rowCount()):
            item_id = self.table.item(row, 0).data(Qt.ItemDataRole.UserRole)
            suggested_category = self.table.item(row, 0).data(Qt.ItemDataRole.UserRole + 1) or ""
            suggested_topic = self.table.item(row, 0).data(Qt.ItemDataRole.UserRole + 2) or ""
            confidence = float(self.table.item(row, 0).data(Qt.ItemDataRole.UserRole + 3) or 0.0)

            category = (self.table.item(row, 1).text() if self.table.item(row, 1) else "").strip()
            topic = (self.table.item(row, 2).text() if self.table.item(row, 2) else "").strip()
            tags_raw = (self.table.item(row, 3).text() if self.table.item(row, 3) else "").strip()
            filename = (self.table.item(row, 4).text() if self.table.item(row, 4) else "").strip()

            if not category or not topic:
                QMessageBox.warning(self, "Missing values", f"Row {row + 1}: category and topic are required.")
                return
            if not filename:
                QMessageBox.warning(self, "Missing values", f"Row {row + 1}: filename is required.")
                return

            tags = [t.strip() for t in tags_raw.split(",") if t.strip()]
            plans.append(
                ApprovedOrganisation(
                    item_id=str(item_id),
                    category=category,
                    topic=topic,
                    tags=tags,
                    filename=filename,
                    confidence=confidence,
                    suggested_category=str(suggested_category),
                    suggested_topic=str(suggested_topic),
                )
            )

        if not plans:
            QMessageBox.information(self, "Nothing to organise", "There are no items to organise.")
            return

        # Explicit confirmation before moving.
        msg = f"Move {len(plans)} item(s) into the knowledge base now?\n\nNo files will be moved until you confirm."
        res = QMessageBox.question(
            self,
            "Confirm organisation",
            msg,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if res != QMessageBox.StandardButton.Yes:
            return

        self._approved = plans
        self.accept()

    def approved_plans(self) -> list[ApprovedOrganisation]:
        return list(self._approved)
