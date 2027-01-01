"""Application bootstrap/wiring."""
from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication

from app.config import AppConfig, ConfigManager
from app.constants import APP_NAME
from app.resources import app_icon
from capture.file_capture import CaptureService
from organisation.organiser import OrganisationService
from services.ai_provider import AiService, OllamaProvider
from services.logging_service import setup_logging, get_logger
from services.startup_service import set_startup_enabled
from storage.category_repository import CategoryRepository
from storage.database import Database
from storage.markdown_storage import MarkdownStorage
from storage.repository import ItemRepository
from ui.first_run_dialog import FirstRunDialog
from ui.main_window import MainWindow

log = get_logger()


def _run_first_run_setup(config_manager: ConfigManager, config: AppConfig) -> AppConfig:
    dialog = FirstRunDialog(config.data_path())
    if dialog.exec() != FirstRunDialog.DialogCode.Accepted:
        return config
    data_dir = dialog.selected_data_dir() or config.data_dir
    config = config_manager.update(
        data_dir=data_dir,
        minimize_to_tray=dialog.tray_cb.isChecked(),
        launch_at_startup=dialog.startup_cb.isChecked(),
    )
    if config.launch_at_startup:
        try:
            set_startup_enabled(True)
        except Exception:
            log.warning("Could not enable Windows startup during first-run setup")
    return config


def create_application(
    argv: list[str] | None = None,
    *,
    config_manager: ConfigManager | None = None,
    show_first_run: bool | None = None,
) -> tuple[QApplication, MainWindow]:
    argv = sys.argv if argv is None else argv
    app = QApplication.instance() or QApplication(argv)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName(APP_NAME)
    app.setWindowIcon(app_icon())

    manager = config_manager or ConfigManager()
    first_run = not manager.config_path.exists()
    config = manager.load()
    if show_first_run is None:
        show_first_run = first_run
    if show_first_run:
        config = _run_first_run_setup(manager, config)

    data_dir = config.data_path()
    # Set up logging early; file logs go under data dir.
    setup_logging(data_dir / "logs")
    log.info("Starting %s", APP_NAME)
    log.info("Data directory: %s", data_dir)

    md_store = MarkdownStorage(data_dir)
    md_store.ensure_layout()

    db = Database(data_dir / "database.sqlite")
    db.initialize()

    repo = ItemRepository(db)
    category_repo = CategoryRepository(db)
    category_repo.ensure_defaults()

    capture_service = CaptureService(db=db, repo=repo, md_store=md_store)
    organisation_service = OrganisationService(
        db=db,
        item_repo=repo,
        category_repo=category_repo,
        md_store=md_store,
    )

    ai_service = AiService()
    if config.ai_enabled:
        ai_service.set_provider(OllamaProvider(config.ollama_url, config.ollama_model))

    window = MainWindow(
        config=config,
        config_manager=manager,
        db=db,
        repo=repo,
        capture_service=capture_service,
        category_repo=category_repo,
        organisation_service=organisation_service,
        ai_service=ai_service,
    )
    return app, window


def run(argv: list[str] | None = None) -> int:
    app, window = create_application(argv)
    if window.config.start_minimized and window.config.minimize_to_tray:
        # Start hidden; tray icon provides access.
        window.hide()
    else:
        window.show()
    return app.exec()
