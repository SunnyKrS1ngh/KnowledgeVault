"""Application constants."""
from __future__ import annotations

APP_NAME = "KnowledgeDrop"
APP_VERSION = "0.1.0"

# Content types
CONTENT_TEXT = "text"
CONTENT_MARKDOWN = "markdown"
CONTENT_PDF = "pdf"
CONTENT_IMAGE = "image"
CONTENT_OTHER = "other"

SUPPORTED_TEXT_EXTENSIONS = {".txt"}
SUPPORTED_MARKDOWN_EXTENSIONS = {".md", ".markdown"}
SUPPORTED_PDF_EXTENSIONS = {".pdf"}
SUPPORTED_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".tif", ".tiff"}

# Item statuses
STATUS_INBOX = "inbox"
STATUS_ORGANISED = "organised"

# File size guard (50 MB) - avoids accidental huge loads into memory/editor
MAX_TEXT_LOAD_BYTES = 50 * 1024 * 1024
