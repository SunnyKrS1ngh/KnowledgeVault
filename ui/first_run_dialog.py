"""First-launch setup dialog for packaged and fresh installations."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

STYLE = """
QWidget { background: #f5f8fb; color: #1f2d3a; font-size: 13px; }
QFrame { background: #ffffff; border: 1px solid #d9e2ec; border-radius: 8px; }
QLabel { color: #1f2d3a; }
QCheckBox { color: #1f2d3a; spacing: 8px; padding: 2px 0; }
QLineEdit {
    color: #1f2d3a; background: #ffffff;
    border: 1px solid #cbd6e2; border-radius: 5px; padding: 6px 8px;
}
QPushButton {
    color: #1f2d3a; background: #ffffff;
    border: 1px solid #cbd6e2; border-radius: 5px; padding: 7px 14px;
}
QPushButton:hover { background: #eef3f8; }
"""


class FirstRunDialog(QDialog):
    """Shown once when no config file exists yet."""

    def __init__(self, default_data_dir: Path, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Welcome to KnowledgeDrop")
        self.setMinimumWidth(520)
        self.setStyleSheet(STYLE)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)

        title = QLabel("Welcome to KnowledgeDrop")
        title.setStyleSheet("font-size: 20px; font-weight: 700; color: #1f2d3a;")
        layout.addWidget(title)

        intro = QLabel(
            "KnowledgeDrop is a local-first desktop app for capturing and organising notes and files. "
            "No account, internet connection, or Python installation is required."
        )
        intro.setWordWrap(True)
        intro.setStyleSheet("color: #5f6f7f;")
        layout.addWidget(intro)

        card = QFrame()
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(16, 16, 16, 16)
        card_layout.setSpacing(10)

        sec = QLabel("Where should your knowledge be stored?")
        sec.setStyleSheet("font-size: 15px; font-weight: 600; color: #1f2d3a;")
        card_layout.addWidget(sec)

        row = QHBoxLayout()
        self.data_dir_edit = QLineEdit(str(default_data_dir))
        row.addWidget(self.data_dir_edit, 1)
        browse = QPushButton("Browse...")
        browse.clicked.connect(self._browse)
        row.addWidget(browse)
        card_layout.addLayout(row)

        hint = QLabel(
            "Your original notes, attachments and SQLite index stay in this folder. "
            "You can change it later in Settings."
        )
        hint.setWordWrap(True)
        hint.setStyleSheet("color: #5f6f7f;")
        card_layout.addWidget(hint)
        layout.addWidget(card)

        opts = QFrame()
        opts_layout = QVBoxLayout(opts)
        opts_layout.setContentsMargins(16, 16, 16, 16)
        opts_layout.setSpacing(10)
        opts_title = QLabel("Desktop options")
        opts_title.setStyleSheet("font-size: 15px; font-weight: 600; color: #1f2d3a;")
        opts_layout.addWidget(opts_title)

        self.tray_cb = QCheckBox("Minimize to system tray when the window is closed")
        self.tray_cb.setChecked(True)
        opts_layout.addWidget(self.tray_cb)

        self.startup_cb = QCheckBox("Launch KnowledgeDrop at Windows sign-in (current user)")
        self.startup_cb.setChecked(False)
        opts_layout.addWidget(self.startup_cb)
        layout.addWidget(opts)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Start KnowledgeDrop")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons, 0, Qt.AlignmentFlag.AlignRight)

    def _browse(self) -> None:
        current = self.data_dir_edit.text().strip() or str(Path.home())
        chosen = QFileDialog.getExistingDirectory(self, "Choose data directory", current)
        if chosen:
            self.data_dir_edit.setText(chosen)

    def selected_data_dir(self) -> str:
        return self.data_dir_edit.text().strip()
