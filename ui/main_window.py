"""Main application window."""
from __future__ import annotations

from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QStatusBar,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
    QHeaderView,
    QAbstractItemView,
)

from app.config import AppConfig, ConfigManager
from app.constants import APP_NAME, APP_VERSION, STATUS_INBOX, STATUS_ORGANISED
from capture.file_capture import CaptureService
from organisation.organiser import OrganisationService
from services.logging_service import get_logger
from storage.category_repository import CategoryRepository
from storage.database import Database
from storage.models import Item
from storage.repository import ItemRepository
from ui.category_manager import CategoryManagerDialog
from ui.inbox_view import InboxView
from ui.organisation_view import OrganisationDialog

log = get_logger()


class PlaceholderListView(QWidget):
    """Simple read-only list view used for Knowledge Base / Recently Organised."""

    def __init__(self, title: str, description: str, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        t = QLabel(title)
        t.setStyleSheet("font-size: 22px; font-weight: 700;")
        d = QLabel(description)
        d.setStyleSheet("color: #5f6f7f;")
        d.setWordWrap(True)
        layout.addWidget(t)
        layout.addWidget(d)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Title", "Type", "Status", "Location"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.verticalHeader().setVisible(False)
        self.table.setAlternatingRowColors(True)
        layout.addWidget(self.table, 1)

        self.empty_label = QLabel("No items yet.")
        self.empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_label.setStyleSheet("color: #6b7c8d; padding: 12px;")
        layout.addWidget(self.empty_label)

    def set_items(self, items: list[Item]) -> None:
        self.table.setRowCount(0)
        for item in items:
            row = self.table.rowCount()
            self.table.insertRow(row)
            self.table.setItem(row, 0, QTableWidgetItem(item.title))
            self.table.setItem(row, 1, QTableWidgetItem(item.content_type))
            self.table.setItem(row, 2, QTableWidgetItem(item.status))
            location = item.knowledge_path or item.inbox_path or ""
            self.table.setItem(row, 3, QTableWidgetItem(location))
        self.empty_label.setVisible(len(items) == 0)


class SettingsView(QWidget):
    data_dir_changed = Signal(str)
    manage_categories_requested = Signal()

    def __init__(self, config: AppConfig, config_path: Path, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._config = config
        self._config_path = config_path
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(10)

        title = QLabel("Settings")
        title.setStyleSheet("font-size: 22px; font-weight: 700;")
        layout.addWidget(title)

        desc = QLabel(
            "Configure where KnowledgeDrop stores your inbox, knowledge base, attachments, and database. "
            "Changes apply after restart (Phase 1 keeps this simple and safe)."
        )
        desc.setWordWrap(True)
        desc.setStyleSheet("color: #5f6f7f;")
        layout.addWidget(desc)

        box = QFrame()
        box.setFrameShape(QFrame.Shape.StyledPanel)
        form = QVBoxLayout(box)
        form.setSpacing(8)

        form.addWidget(QLabel("Data directory:"))
        row = QHBoxLayout()
        self.data_dir_edit = QLineEdit(self._config.data_dir)
        row.addWidget(self.data_dir_edit, 1)
        browse = QPushButton("Browse...")
        browse.clicked.connect(self._browse)
        row.addWidget(browse)
        form.addLayout(row)

        self.config_path_label = QLabel(f"Config file: {self._config_path}")
        self.config_path_label.setStyleSheet("color: #5f6f7f;")
        self.config_path_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        form.addWidget(self.config_path_label)

        btn_row = QHBoxLayout()
        btn_row.addStretch(1)
        save = QPushButton("Save Settings")
        save.clicked.connect(self._save)
        btn_row.addWidget(save)
        form.addLayout(btn_row)

        layout.addWidget(box)

        cat_box = QFrame()
        cat_box.setFrameShape(QFrame.Shape.StyledPanel)
        cat_layout = QHBoxLayout(cat_box)
        cat_layout.addWidget(QLabel("Categories and topics are used for Phase 2 organisation suggestions."))
        cat_layout.addStretch(1)
        manage_btn = QPushButton("Manage Categories...")
        manage_btn.clicked.connect(self.manage_categories_requested.emit)
        cat_layout.addWidget(manage_btn)
        layout.addWidget(cat_box)

        note = QLabel(
            "Notes:\n"
            "• The global capture shortcut, tray behavior, and AI features are planned for later phases.\n"
            "• Your original captured content is preserved in Markdown files inside the data directory."
        )
        note.setWordWrap(True)
        note.setStyleSheet("color: #5f6f7f; padding-top: 8px;")
        layout.addWidget(note)
        layout.addStretch(1)

    def _browse(self) -> None:
        current = self.data_dir_edit.text().strip() or str(Path.home())
        chosen = QFileDialog.getExistingDirectory(self, "Choose data directory", current)
        if chosen:
            self.data_dir_edit.setText(chosen)

    def _save(self) -> None:
        new_dir = self.data_dir_edit.text().strip()
        if not new_dir:
            QMessageBox.warning(self, "Invalid path", "Data directory cannot be empty.")
            return
        self.data_dir_changed.emit(new_dir)


class MainWindow(QMainWindow):
    def __init__(
        self,
        *,
        config: AppConfig,
        config_manager: ConfigManager,
        db: Database,
        repo: ItemRepository,
        capture_service: CaptureService,
        category_repo: CategoryRepository,
        organisation_service: OrganisationService,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.config = config
        self.config_manager = config_manager
        self.db = db
        self.repo = repo
        self.capture_service = capture_service
        self.category_repo = category_repo
        self.organisation_service = organisation_service

        self.setWindowTitle(f"{APP_NAME}")
        self.resize(1280, 800)
        self._build_ui()
        self._wire_signals()
        self.refresh_all()

    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Sidebar
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setStyleSheet(
            """
            QFrame#Sidebar { background: #1f2d3a; }
            QLabel#AppTitle { color: white; font-size: 20px; font-weight: 700; }
            QLabel#AppSubtitle { color: #c8d6e5; font-size: 12px; }
            QListWidget { background: transparent; color: #e6eef6; border: none; font-size: 14px; }
            QListWidget::item { padding: 10px 12px; border-radius: 6px; margin: 2px 6px; }
            QListWidget::item:selected { background: #344a5f; color: white; }
            QListWidget::item:hover { background: #2b3f52; }
            """
        )
        side_layout = QVBoxLayout(sidebar)
        side_layout.setContentsMargins(10, 16, 10, 12)
        side_layout.setSpacing(8)

        app_title = QLabel(APP_NAME)
        app_title.setObjectName("AppTitle")
        app_sub = QLabel("Local-first knowledge capture")
        app_sub.setObjectName("AppSubtitle")
        side_layout.addWidget(app_title)
        side_layout.addWidget(app_sub)
        side_layout.addSpacing(10)

        self.nav = QListWidget()
        for name in ["Inbox", "Knowledge Base", "Recently Organised", "Settings"]:
            QListWidgetItem(name, self.nav)
        self.nav.setCurrentRow(0)
        self.nav.setMaximumWidth(240)
        side_layout.addWidget(self.nav, 1)

        version_label = QLabel(f"v{APP_VERSION}")
        version_label.setStyleSheet("color: #9fb3c8; padding: 6px;")
        side_layout.addWidget(version_label)

        sidebar.setFixedWidth(240)
        root.addWidget(sidebar)

        # Pages
        self.stack = QStackedWidget()
        self.inbox_view = InboxView()
        self.knowledge_view = PlaceholderListView(
            "Knowledge Base",
            "Organised items will appear here in Phase 2. This view confirms your data is stored locally and remains accessible.",
        )
        self.recent_view = PlaceholderListView(
            "Recently Organised",
            "Items moved by the organisation workflow will appear here in a future phase.",
        )
        self.settings_view = SettingsView(self.config, self.config_manager.config_path)

        self.stack.addWidget(self.inbox_view)
        self.stack.addWidget(self.knowledge_view)
        self.stack.addWidget(self.recent_view)
        self.stack.addWidget(self.settings_view)
        root.addWidget(self.stack, 1)

        # Status bar
        status = QStatusBar()
        self.setStatusBar(status)
        status.showMessage("Ready")

        # Menu (minimal)
        file_menu = self.menuBar().addMenu("&File")
        import_action = QAction("Import Files...", self)
        import_action.triggered.connect(self.inbox_view._open_file_dialog)  # intentional simple wiring
        file_menu.addAction(import_action)
        exit_action = QAction("Exit", self)
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)

    def _wire_signals(self) -> None:
        self.nav.currentRowChanged.connect(self._on_nav_changed)

        self.inbox_view.capture_text_requested.connect(self._handle_capture_text)
        self.inbox_view.capture_files_requested.connect(self._handle_capture_files)
        self.inbox_view.delete_items_requested.connect(self._handle_delete_items)
        self.inbox_view.save_item_requested.connect(self._handle_save_item)
        self.inbox_view.organise_requested.connect(self._handle_organise)

        self.settings_view.data_dir_changed.connect(self._handle_data_dir_change)
        self.settings_view.manage_categories_requested.connect(self._open_category_manager)

    def _on_nav_changed(self, index: int) -> None:
        self.stack.setCurrentIndex(index)
        if index == 0:
            self.refresh_inbox()
        elif index == 1:
            self.refresh_knowledge()
        elif index == 2:
            self.refresh_recent()

    # ---- refresh ----
    def refresh_all(self) -> None:
        self.refresh_inbox()
        self.refresh_knowledge()
        self.refresh_recent()

    def refresh_inbox(self, select_id: Optional[str] = None) -> None:
        try:
            items = self.repo.list_by_status(STATUS_INBOX)
            self.inbox_view.set_items(items, select_id=select_id)
            self.statusBar().showMessage(f"Inbox: {len(items)} item(s)")
        except Exception as e:
            log.exception("Failed to refresh inbox")
            QMessageBox.critical(self, "Error", f"Failed to load inbox items:\n{e}")

    def refresh_knowledge(self) -> None:
        try:
            items = self.repo.list_by_status(STATUS_ORGANISED)
            self.knowledge_view.set_items(items)
        except Exception as e:
            log.exception("Failed to refresh knowledge view")
            self.statusBar().showMessage(f"Failed to load knowledge items: {e}")

    def refresh_recent(self) -> None:
        # Phase 2 will populate organised items; for now show organised items as "recent".
        try:
            items = self.repo.list_by_status(STATUS_ORGANISED)
            self.recent_view.set_items(items[:50])
        except Exception as e:
            log.exception("Failed to refresh recent view")
            self.statusBar().showMessage(f"Failed to load recent items: {e}")

    # ---- handlers ----
    def _handle_capture_text(self, title: str, content: str) -> None:
        try:
            result = self.capture_service.capture_text(content, title=title or None)
            self.refresh_inbox(select_id=result.item.id)
            self.statusBar().showMessage(f"Captured text note: {result.item.title}", 5000)
        except Exception as e:
            log.exception("Text capture failed")
            QMessageBox.critical(self, "Capture failed", f"Could not capture text:\n{e}")

    def _handle_capture_files(self, paths: list) -> None:
        captured = 0
        errors: list[str] = []
        last_id: Optional[str] = None
        for raw in paths:
            try:
                path = Path(str(raw))
                if path.is_dir():
                    # Capture supported files inside a dropped folder (shallow) for convenience.
                    for child in sorted(path.iterdir()):
                        if child.is_file():
                            try:
                                res = self.capture_service.capture_file(child)
                                captured += 1
                                last_id = res.item.id
                            except Exception as e:
                                errors.append(f"{child.name}: {e}")
                    continue
                res = self.capture_service.capture_file(path)
                captured += 1
                last_id = res.item.id
            except Exception as e:
                errors.append(f"{raw}: {e}")
                log.exception("Failed to capture file: %s", raw)

        self.refresh_inbox(select_id=last_id)
        if captured:
            self.statusBar().showMessage(f"Captured {captured} file(s)", 5000)
        if errors:
            QMessageBox.warning(
                self,
                "Some files were not captured",
                "The following items could not be captured:\n\n" + "\n".join(errors[:15]),
            )

    def _handle_delete_items(self, item_ids: list) -> None:
        errors: list[str] = []
        deleted = 0
        for item_id in item_ids:
            try:
                self.capture_service.delete_item(str(item_id))
                deleted += 1
            except Exception as e:
                errors.append(f"{item_id}: {e}")
                log.exception("Failed to delete item %s", item_id)
        self.refresh_inbox()
        if deleted:
            self.statusBar().showMessage(f"Deleted {deleted} item(s)", 5000)
        if errors:
            QMessageBox.warning(self, "Delete failed", "Some items could not be deleted:\n\n" + "\n".join(errors))

    def _handle_save_item(self, item_id: str, title: str, content: str) -> None:
        try:
            updated = self.capture_service.update_item_content(item_id, title=title, original_content=content)
            self.refresh_inbox(select_id=updated.id)
            # Refresh preview with saved version.
            self.inbox_view.refresh_preview_after_save(updated)
            self.statusBar().showMessage("Item saved", 3000)
        except Exception as e:
            log.exception("Failed to save item %s", item_id)
            QMessageBox.critical(self, "Save failed", f"Could not save changes:\n{e}")

    def _handle_data_dir_change(self, new_dir: str) -> None:
        try:
            path = Path(new_dir).expanduser()
            # Basic validation: avoid obviously unsafe empty root-like paths? keep simple.
            self.config_manager.update_data_dir(str(path))
            QMessageBox.information(
                self,
                "Settings saved",
                "Data directory updated. Please restart KnowledgeDrop to use the new location.",
            )
            self.statusBar().showMessage("Settings saved. Restart required to apply data directory change.", 8000)
        except Exception as e:
            log.exception("Failed to save settings")
            QMessageBox.critical(self, "Save failed", f"Could not save settings:\n{e}")

    def _open_category_manager(self) -> None:
        try:
            dlg = CategoryManagerDialog(self.category_repo, self)
            dlg.exec()
        except Exception as e:
            log.exception("Failed to open category manager")
            QMessageBox.critical(self, "Error", f"Could not open category manager:\n{e}")

    def _handle_organise(self, item_ids: list) -> None:
        # Gather selected inbox items.
        items: list[Item] = []
        for raw_id in item_ids:
            item = self.repo.get(str(raw_id))
            if item is None:
                continue
            if item.status != STATUS_INBOX:
                continue
            items.append(item)

        if not items:
            QMessageBox.information(self, "Nothing to organise", "The selected items are no longer in the inbox.")
            self.refresh_inbox()
            return

        try:
            suggestions = self.organisation_service.suggest_for_items(items)
        except Exception as e:
            log.exception("Failed to generate suggestions")
            QMessageBox.critical(self, "Classification failed", f"Could not generate suggestions:\n{e}")
            return

        dialog = OrganisationDialog(suggestions, self)
        if dialog.exec() != dialog.DialogCode.Accepted:
            self.statusBar().showMessage("Organisation cancelled. No items were moved.", 5000)
            return

        plans = dialog.approved_plans()
        if not plans:
            return

        results = self.organisation_service.apply_approved(plans)
        succeeded = [r for r in results if r.success]
        failed = [r for r in results if not r.success]

        self.refresh_all()
        if succeeded:
            self.statusBar().showMessage(f"Organised {len(succeeded)} item(s).", 7000)
        if failed:
            details = "\n".join(f"{r.item_id}: {r.message}" for r in failed[:10])
            QMessageBox.warning(self, "Some items could not be organised", details)
        elif succeeded:
            QMessageBox.information(
                self,
                "Organisation complete",
                f"Moved {len(succeeded)} item(s) into the knowledge base.\n\nYou can review them in Knowledge Base.",
            )
