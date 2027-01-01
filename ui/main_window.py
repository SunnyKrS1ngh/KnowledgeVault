"""Main application window."""
from __future__ import annotations

from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QStatusBar,
    QStyle,
    QSystemTrayIcon,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.config import AppConfig, ConfigManager
from app.constants import APP_NAME, APP_VERSION, STATUS_INBOX, STATUS_ORGANISED
from capture.file_capture import CaptureService
from organisation.organiser import OrganisationService
from services.ai_provider import AiService, OllamaProvider
from services.hotkey_service import GlobalHotkeyManager
from services.logging_service import get_logger
from services.startup_service import is_startup_enabled, set_startup_enabled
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
    app_settings_changed = Signal(dict)  # {minimize_to_tray,start_minimized,launch_at_startup,global_hotkey_enabled,global_hotkey}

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
            "Configure storage and desktop behavior. Most settings apply immediately; data directory changes require restart."
        )
        desc.setWordWrap(True)
        desc.setStyleSheet("color: #5f6f7f;")
        layout.addWidget(desc)

        # Data dir box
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
        save = QPushButton("Save Data Directory")
        save.clicked.connect(self._save_data_dir)
        btn_row.addWidget(save)
        form.addLayout(btn_row)
        layout.addWidget(box)

        # Desktop behavior box
        behavior = QFrame()
        behavior.setFrameShape(QFrame.Shape.StyledPanel)
        b = QVBoxLayout(behavior)
        b.setSpacing(8)
        b.addWidget(QLabel("Desktop behavior:"))

        self.minimize_to_tray_cb = QCheckBox("Minimize to system tray when window is closed")
        self.minimize_to_tray_cb.setChecked(self._config.minimize_to_tray)
        b.addWidget(self.minimize_to_tray_cb)

        self.start_minimized_cb = QCheckBox("Start minimized to tray")
        self.start_minimized_cb.setChecked(self._config.start_minimized)
        b.addWidget(self.start_minimized_cb)

        self.launch_startup_cb = QCheckBox("Launch KnowledgeDrop at Windows sign-in (current user)")
        self.launch_startup_cb.setChecked(self._config.launch_at_startup)
        b.addWidget(self.launch_startup_cb)

        layout.addWidget(behavior)

        # Hotkey box
        hotkey_box = QFrame()
        hotkey_box.setFrameShape(QFrame.Shape.StyledPanel)
        h = QVBoxLayout(hotkey_box)
        h.setSpacing(8)
        h.addWidget(QLabel("Global clipboard capture shortcut (Windows):"))

        self.hotkey_enabled_cb = QCheckBox("Enable global hotkey")
        self.hotkey_enabled_cb.setChecked(self._config.global_hotkey_enabled)
        h.addWidget(self.hotkey_enabled_cb)

        hotkey_row = QHBoxLayout()
        hotkey_row.addWidget(QLabel("Hotkey:"))
        self.hotkey_edit = QLineEdit(self._config.global_hotkey)
        self.hotkey_edit.setPlaceholderText("Example: Ctrl+Shift+K")
        hotkey_row.addWidget(self.hotkey_edit, 1)
        h.addLayout(hotkey_row)

        h.addWidget(QLabel("When pressed, KnowledgeDrop captures current clipboard text into the Inbox and shows a notification."))

        apply_row = QHBoxLayout()
        apply_row.addStretch(1)
        apply_btn = QPushButton("Apply Desktop Settings")
        apply_btn.clicked.connect(self._apply_app_settings)
        apply_row.addWidget(apply_btn)
        h.addLayout(apply_row)

        layout.addWidget(hotkey_box)

        # AI box (Phase 4)
        ai_box = QFrame()
        ai_box.setFrameShape(QFrame.Shape.StyledPanel)
        ai = QVBoxLayout(ai_box)
        ai.setSpacing(8)
        ai.addWidget(QLabel("Local AI (optional, Phase 4):"))
        self.ai_enabled_cb = QCheckBox("Enable local AI features (Ollama)")
        self.ai_enabled_cb.setChecked(self._config.ai_enabled)
        ai.addWidget(self.ai_enabled_cb)
        ai.addWidget(QLabel("Ollama URL:"))
        self.ollama_url_edit = QLineEdit(self._config.ollama_url)
        ai.addWidget(self.ollama_url_edit)
        ai.addWidget(QLabel("Ollama model (generation):"))
        self.ollama_model_edit = QLineEdit(self._config.ollama_model)
        ai.addWidget(self.ollama_model_edit)
        ai.addWidget(QLabel("No cloud API required. If Ollama is not running, AI actions will show a friendly error."))
        layout.addWidget(ai_box)

        # Categories box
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
            "• The global hotkey is optional and can be disabled if it conflicts with another app.\n"
            "• Original captured content is preserved in Markdown files inside the data directory."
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

    def _save_data_dir(self) -> None:
        new_dir = self.data_dir_edit.text().strip()
        if not new_dir:
            QMessageBox.warning(self, "Invalid path", "Data directory cannot be empty.")
            return
        self.data_dir_changed.emit(new_dir)

    def _apply_app_settings(self) -> None:
        hotkey = self.hotkey_edit.text().strip() or "Ctrl+Shift+K"
        payload = {
            "minimize_to_tray": self.minimize_to_tray_cb.isChecked(),
            "start_minimized": self.start_minimized_cb.isChecked(),
            "launch_at_startup": self.launch_startup_cb.isChecked(),
            "global_hotkey_enabled": self.hotkey_enabled_cb.isChecked(),
            "global_hotkey": hotkey,
            "ai_enabled": self.ai_enabled_cb.isChecked(),
            "ollama_url": self.ollama_url_edit.text().strip() or "http://localhost:11434",
            "ollama_model": self.ollama_model_edit.text().strip() or "llama3.2:3b",
        }
        self.app_settings_changed.emit(payload)

    def sync_from_config(self, config: AppConfig) -> None:
        self._config = config
        self.data_dir_edit.setText(config.data_dir)
        self.minimize_to_tray_cb.setChecked(config.minimize_to_tray)
        self.start_minimized_cb.setChecked(config.start_minimized)
        self.launch_startup_cb.setChecked(config.launch_at_startup)
        self.hotkey_enabled_cb.setChecked(config.global_hotkey_enabled)
        self.hotkey_edit.setText(config.global_hotkey)
        self.ai_enabled_cb.setChecked(config.ai_enabled)
        self.ollama_url_edit.setText(config.ollama_url)
        self.ollama_model_edit.setText(config.ollama_model)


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
        ai_service: AiService | None = None,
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
        self.ai_service = ai_service or AiService()
        self._quitting = False
        self.hotkey_manager = GlobalHotkeyManager(self.capture_clipboard_from_background)

        self.setWindowTitle(f"{APP_NAME}")
        self.resize(1280, 800)
        self._build_ui()
        self._wire_signals()
        self._setup_tray()
        self._apply_runtime_settings(startup=False)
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
        self.inbox_view.preview.summary_requested.connect(self._handle_summary_requested)
        self.inbox_view.preview.tags_requested.connect(self._handle_tags_requested)

        self.settings_view.data_dir_changed.connect(self._handle_data_dir_change)
        self.settings_view.manage_categories_requested.connect(self._open_category_manager)
        self.settings_view.app_settings_changed.connect(self._handle_app_settings_changed)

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

    # ---- tray / hotkey / runtime behavior ----
    def _setup_tray(self) -> None:
        self.tray_icon = QSystemTrayIcon(self)
        icon = self.style().standardIcon(QStyle.StandardPixmap.SP_FileDialogInfoView)
        self.tray_icon.setIcon(icon)
        self.setWindowIcon(icon)
        self.tray_icon.setToolTip(APP_NAME)

        menu = QMenu(self)
        self.show_hide_action = menu.addAction("Show/Hide")
        self.show_hide_action.triggered.connect(self.toggle_window_visibility)
        capture_action = menu.addAction("Capture Clipboard Now")
        capture_action.triggered.connect(self.capture_clipboard_from_background)
        menu.addSeparator()
        quit_action = menu.addAction("Quit")
        quit_action.triggered.connect(self.quit_app)
        self.tray_icon.setContextMenu(menu)
        self.tray_icon.activated.connect(self._on_tray_activated)

        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray_icon.show()
        else:
            log.warning("System tray is not available; tray icon not shown.")

    def _on_tray_activated(self, reason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.toggle_window_visibility()

    def toggle_window_visibility(self) -> None:
        if self.isVisible() and not self.isMinimized():
            self.hide()
        else:
            self.show()
            self.setWindowState(self.windowState() & ~Qt.WindowState.WindowMinimized | Qt.WindowState.WindowActive)
            self.raise_()
            self.activateWindow()

    def quit_app(self) -> None:
        self._quitting = True
        try:
            self.hotkey_manager.unregister()
        except Exception:
            pass
        app = QApplication.instance()
        if app is not None:
            app.quit()
        else:
            self.close()

    def closeEvent(self, event) -> None:  # noqa: N802
        tray_available = hasattr(self, "tray_icon") and self.tray_icon is not None and QSystemTrayIcon.isSystemTrayAvailable()
        if self._quitting or not self.config.minimize_to_tray or not tray_available:
            try:
                self.hotkey_manager.unregister()
            except Exception:
                pass
            super().closeEvent(event)
            return
        event.ignore()
        self.hide()
        self._notify("KnowledgeDrop is still running", "The app was minimized to the tray. Use the tray icon to restore or quit.")

    def _notify(self, title: str, message: str, error: bool = False) -> None:
        if hasattr(self, "tray_icon") and self.tray_icon is not None and self.tray_icon.isVisible():
            icon = QSystemTrayIcon.MessageIcon.Critical if error else QSystemTrayIcon.MessageIcon.Information
            self.tray_icon.showMessage(title, message, icon, 4000)
        self.statusBar().showMessage(message, 5000)

    def _apply_runtime_settings(self, startup: bool) -> None:
        # Global hotkey
        if self.config.global_hotkey_enabled:
            ok, msg = self.hotkey_manager.register(self.config.global_hotkey)
            if ok:
                self.statusBar().showMessage(f"Global hotkey active: {self.config.global_hotkey}", 4000)
            else:
                self._notify("Global hotkey not active", msg, error=True)
        else:
            self.hotkey_manager.unregister()

        # Startup (only apply when user changes settings / explicit startup pass)
        if startup:
            try:
                set_startup_enabled(self.config.launch_at_startup)
            except Exception as e:
                log.exception("Failed to apply startup setting")
                self._notify("Startup setting failed", str(e), error=True)

    def capture_clipboard_from_background(self) -> None:
        """Capture clipboard text (used by tray action and global hotkey)."""
        try:
            clipboard = QApplication.clipboard()
            text = clipboard.text() if clipboard is not None else ""
            if not text or not text.strip():
                self._notify("Nothing to capture", "Clipboard does not contain text.", error=True)
                return
            result = self.capture_service.capture_text(text)
            self.refresh_inbox(select_id=result.item.id)
            self._notify("Captured to Inbox", f"Saved: {result.item.title}")
        except Exception as e:
            log.exception("Clipboard capture failed")
            self._notify("Capture failed", str(e), error=True)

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

    def _handle_app_settings_changed(self, payload: dict) -> None:
        try:
            self.config = self.config_manager.update(**payload)
            # Apply startup setting explicitly when user saves settings.
            try:
                set_startup_enabled(self.config.launch_at_startup)
            except Exception as e:
                log.exception("Failed to update startup setting")
                QMessageBox.warning(self, "Startup setting", f"Could not update Windows startup setting:\n{e}")

            # Reconfigure AI provider
            from services.ai_provider import NullTextProvider
            if self.config.ai_enabled:
                self.ai_service.set_provider(OllamaProvider(self.config.ollama_url, self.config.ollama_model))
            else:
                self.ai_service.set_provider(NullTextProvider())

            self._apply_runtime_settings(startup=False)
            self.settings_view.sync_from_config(self.config)
            self._notify("Settings applied", "Desktop settings were saved.")
        except Exception as e:
            log.exception("Failed to apply settings")
            QMessageBox.critical(self, "Settings error", f"Could not save settings:\n{e}")

    def _handle_summary_requested(self, item_id: str) -> None:
        item = self.repo.get(item_id)
        if item is None:
            return
        if not self.config.ai_enabled:
            QMessageBox.information(self, "AI disabled", "Enable local AI in Settings (Phase 4) to generate summaries.")
            return
        self.statusBar().showMessage("Generating summary with local AI...")
        QApplication.processEvents()
        result = self.ai_service.summarize(item.title, item.original_content)
        if not result.ok:
            QMessageBox.warning(self, "Summary failed", result.error)
            return
        path_str = item.knowledge_path or item.inbox_path
        if not path_str:
            QMessageBox.warning(self, "Summary failed", "Item has no note file.")
            return
        try:
            from storage.markdown_storage import now_iso
            self.capture_service.md_store.upsert_ai_summary(Path(path_str), result.value, updated_at=now_iso())
            self._notify("Summary saved", "AI summary was added to the note. Original content preserved.")
        except Exception as e:
            log.exception("Failed to save summary")
            QMessageBox.critical(self, "Summary failed", f"Could not save summary:\n{e}")

    def _handle_tags_requested(self, item_id: str) -> None:
        item = self.repo.get(item_id)
        if item is None:
            return
        if not self.config.ai_enabled:
            QMessageBox.information(self, "AI disabled", "Enable local AI in Settings (Phase 4) to suggest tags.")
            return
        self.statusBar().showMessage("Suggesting tags with local AI...")
        QApplication.processEvents()
        result = self.ai_service.suggest_tags(item.title, item.original_content)
        if not result.ok:
            QMessageBox.warning(self, "Tag suggestion failed", result.error)
            return
        QMessageBox.information(self, "Suggested tags", f"Suggested tags:\n\n{result.value}\n\n(You can apply these manually during organisation.)")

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
