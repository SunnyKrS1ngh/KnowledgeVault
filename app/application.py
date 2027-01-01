"""Application bootstrap/wiring."""
from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication

from app.config import ConfigManager
from app.constants import APP_NAME
from capture.file_capture import CaptureService
from organisation.organiser import OrganisationService
from services.ai_provider import AiService, OllamaProvider
from services.logging_service import setup_logging, get_logger
from storage.category_repository import CategoryRepository
from storage.database import Database
from storage.markdown_storage import MarkdownStorage
from storage.repository import ItemRepository
from ui.main_window import MainWindow


def create_application(argv: list[str] | None = None) -> tuple[QApplication, MainWindow]:
    argv = sys.argv if argv is None else argv
    app = QApplication(argv)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName(APP_NAME)

    config_manager = ConfigManager()
    config = config_manager.load()

    data_dir = config.data_path()
    # Set up logging early; file logs go under data dir.
    setup_logging(data_dir / "logs")
    log = get_logger()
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
        config_manager=config_manager,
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
