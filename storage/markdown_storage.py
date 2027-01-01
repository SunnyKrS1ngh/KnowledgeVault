"""Markdown/file storage for KnowledgeDrop.

Handles the on-disk layout:
  <data_dir>/
    Inbox/
    Knowledge/
    Attachments/PDFs|Images|Other/
    database.sqlite

Text captures are stored as Markdown files with YAML-style frontmatter.
Binary captures keep the original file in Attachments and get a Markdown
reference note in Inbox.
"""
from __future__ import annotations

import os
import re
import shutil
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from app.constants import (
    CONTENT_IMAGE,
    CONTENT_MARKDOWN,
    CONTENT_OTHER,
    CONTENT_PDF,
    CONTENT_TEXT,
    STATUS_INBOX,
    SUPPORTED_IMAGE_EXTENSIONS,
    SUPPORTED_MARKDOWN_EXTENSIONS,
    SUPPORTED_PDF_EXTENSIONS,
    SUPPORTED_TEXT_EXTENSIONS,
)
from services.logging_service import get_logger

log = get_logger()

FRONTMATTER_DELIM = "---"


def now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def generate_item_id() -> str:
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    return f"item_{ts}_{uuid.uuid4().hex[:6]}"


def slugify_filename(name: str, max_len: int = 80) -> str:
    # Keep it readable and Windows-safe.
    name = name.strip()
    name = re.sub(r"[<>:\"/\\|?*\x00-\x1f]", "_", name)
    name = re.sub(r"\s+", "_", name)
    name = re.sub(r"_+", "_", name)
    name = name.strip("._ ")
    if not name:
        name = "untitled"
    return name[:max_len]


def detect_content_type(path: Path) -> str:
    ext = path.suffix.lower()
    if ext in SUPPORTED_MARKDOWN_EXTENSIONS:
        return CONTENT_MARKDOWN
    if ext in SUPPORTED_TEXT_EXTENSIONS:
        return CONTENT_TEXT
    if ext in SUPPORTED_PDF_EXTENSIONS:
        return CONTENT_PDF
    if ext in SUPPORTED_IMAGE_EXTENSIONS:
        return CONTENT_IMAGE
    return CONTENT_OTHER


class MarkdownStorage:
    def __init__(self, data_dir: Path) -> None:
        self.data_dir = data_dir

    # ---- directory layout ----
    @property
    def inbox_dir(self) -> Path:
        return self.data_dir / "Inbox"

    @property
    def knowledge_dir(self) -> Path:
        return self.data_dir / "Knowledge"

    @property
    def attachments_dir(self) -> Path:
        return self.data_dir / "Attachments"

    def ensure_layout(self) -> None:
        for p in [
            self.inbox_dir,
            self.knowledge_dir,
            self.attachments_dir / "PDFs",
            self.attachments_dir / "Images",
            self.attachments_dir / "Other",
        ]:
            p.mkdir(parents=True, exist_ok=True)

    def attachment_target_dir(self, content_type: str) -> Path:
        if content_type == CONTENT_PDF:
            return self.attachments_dir / "PDFs"
        if content_type == CONTENT_IMAGE:
            return self.attachments_dir / "Images"
        return self.attachments_dir / "Other"

    # ---- path helpers ----
    def unique_path(self, directory: Path, filename: str) -> Path:
        candidate = directory / filename
        if not candidate.exists():
            return candidate
        stem = candidate.stem
        suffix = candidate.suffix
        for i in range(1, 10000):
            candidate = directory / f"{stem}_{i}{suffix}"
            if not candidate.exists():
                return candidate
        # Extremely unlikely fallback.
        return directory / f"{stem}_{uuid.uuid4().hex[:6]}{suffix}"

    def make_inbox_note_path(self, item_id: str, title: str) -> Path:
        name = slugify_filename(title) or item_id
        return self.unique_path(self.inbox_dir, f"{name}.md")

    # ---- markdown read/write ----
    def write_inbox_note(
        self,
        *,
        item_id: str,
        title: str,
        content_type: str,
        captured_at: str,
        original_content: str,
        source_filename: Optional[str] = None,
        attachment_path: Optional[str] = None,
        status: str = STATUS_INBOX,
        extra_meta: Optional[dict[str, Any]] = None,
    ) -> Path:
        """Create a new inbox markdown note. Returns the path written."""
        self.ensure_layout()
        path = self.make_inbox_note_path(item_id, title)
        meta: dict[str, Any] = {
            "id": item_id,
            "title": title,
            "content_type": content_type,
            "status": status,
            "captured_at": captured_at,
            "updated_at": captured_at,
        }
        if source_filename:
            meta["source_filename"] = source_filename
        if attachment_path:
            meta["attachment_path"] = attachment_path
        if extra_meta:
            meta.update(extra_meta)
        body = self._render_note(meta, original_content)
        self._atomic_write_text(path, body)
        return path

    def read_note(self, path: Path) -> tuple[dict[str, Any], str]:
        """Return (frontmatter_dict, original_content)."""
        text = path.read_text(encoding="utf-8")
        return self.parse_note(text)

    def parse_note(self, text: str) -> tuple[dict[str, Any], str]:
        meta, rest = self._split_frontmatter(text)
        original = self._extract_original_content(rest)
        return meta, original

    def update_note(
        self,
        path: Path,
        *,
        title: str,
        original_content: str,
        updated_at: str,
        status: Optional[str] = None,
    ) -> None:
        """Update metadata/title/content while preserving the note structure."""
        meta: dict[str, Any] = {}
        existing_body = ""
        if path.exists():
            raw = path.read_text(encoding="utf-8")
            meta, existing_body = self._split_frontmatter(raw)
        meta["title"] = title
        meta["updated_at"] = updated_at
        if status:
            meta["status"] = status
        # Preserve any unknown sections (like AI Summary) after original content.
        tail = self._extract_tail_after_original(existing_body)
        body = self._render_note(meta, original_content, tail=tail)
        self._atomic_write_text(path, body)

    def delete_file(self, path: Path) -> None:
        if path.exists():
            path.unlink()

    # ---- attachment handling ----
    def copy_attachment(self, source: Path, content_type: str) -> Path:
        self.ensure_layout()
        target_dir = self.attachment_target_dir(content_type)
        safe_name = slugify_filename(source.stem) + source.suffix.lower()
        target = self.unique_path(target_dir, safe_name)
        shutil.copy2(source, target)
        return target

    # ---- rendering/parsing helpers ----
    def _render_note(self, meta: dict[str, Any], original_content: str, tail: str = "") -> str:
        fm = self._format_frontmatter(meta)
        content = original_content.rstrip("\n")
        parts = [fm, "", "# Original Content", "", content, ""]
        if tail.strip():
            # tail is expected to start with '---' or a heading; normalize spacing.
            parts.append(tail.strip("\n"))
            parts.append("")
        return "\n".join(parts)

    def _format_frontmatter(self, meta: dict[str, Any]) -> str:
        lines = [FRONTMATTER_DELIM]
        # Stable key order for common fields.
        preferred = [
            "id", "title", "content_type", "status", "captured_at", "updated_at",
            "source_filename", "attachment_path", "category", "topic",
        ]
        seen: set[str] = set()
        for key in preferred:
            if key in meta:
                lines.extend(self._format_meta_entry(key, meta[key]))
                seen.add(key)
        for key, value in meta.items():
            if key in seen:
                continue
            lines.extend(self._format_meta_entry(key, value))
        lines.append(FRONTMATTER_DELIM)
        return "\n".join(lines)

    def _format_meta_entry(self, key: str, value: Any) -> list[str]:
        if isinstance(value, list):
            if not value:
                return [f"{key}: []"]
            out = [f"{key}:"]
            for item in value:
                out.append(f"  - {self._yaml_scalar(item)}")
            return out
        return [f"{key}: {self._yaml_scalar(value)}"]

    def _yaml_scalar(self, value: Any) -> str:
        if value is None:
            return "null"
        if isinstance(value, bool):
            return "true" if value else "false"
        if isinstance(value, (int, float)):
            return str(value)
        s = str(value)
        # Quote if it contains characters that would confuse simple YAML parsing.
        if s == "" or any(c in s for c in [":", "#", "\n", "\r", '"', "'"]) or s.strip() != s:
            escaped = s.replace("\\", "\\\\").replace('"', '\\"')
            return f'"{escaped}"'
        return s

    def _split_frontmatter(self, text: str) -> tuple[dict[str, Any], str]:
        lines = text.splitlines()
        if not lines or lines[0].strip() != FRONTMATTER_DELIM:
            return {}, text
        end = None
        for i in range(1, len(lines)):
            if lines[i].strip() == FRONTMATTER_DELIM:
                end = i
                break
        if end is None:
            return {}, text
        fm_lines = lines[1:end]
        rest = "\n".join(lines[end + 1 :])
        return self._parse_frontmatter_lines(fm_lines), rest

    def _parse_frontmatter_lines(self, lines: list[str]) -> dict[str, Any]:
        meta: dict[str, Any] = {}
        i = 0
        while i < len(lines):
            line = lines[i]
            m = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", line)
            if not m:
                i += 1
                continue
            key = m.group(1)
            raw_val = m.group(2)
            if raw_val == "":
                # Could be a list.
                items: list[str] = []
                j = i + 1
                while j < len(lines):
                    lm = re.match(r"^\s+-\s+(.*)$", lines[j])
                    if not lm:
                        break
                    items.append(self._parse_scalar(lm.group(1)))
                    j += 1
                if items:
                    meta[key] = items
                    i = j
                    continue
                meta[key] = ""
                i += 1
                continue
            meta[key] = self._parse_scalar(raw_val)
            i += 1
        return meta

    def _parse_scalar(self, value: str) -> Any:
        v = value.strip()
        if v == "null":
            return None
        if v == "true":
            return True
        if v == "false":
            return False
        if len(v) >= 2 and v[0] == '"' and v[-1] == '"':
            inner = v[1:-1]
            return inner.replace('\\"', '"').replace("\\\\", "\\")
        if len(v) >= 2 and v[0] == "'" and v[-1] == "'":
            return v[1:-1]
        # ints/floats are rare here; keep as string unless obvious int.
        if re.fullmatch(r"-?\d+", v):
            try:
                return int(v)
            except Exception:
                return v
        return v

    def _extract_original_content(self, body: str) -> str:
        # Look for "# Original Content" heading.
        marker = re.search(r"^#\s+Original Content\s*$", body, flags=re.MULTILINE)
        if not marker:
            # No structured body; treat whole body as original content.
            return body.strip("\n")
        start = marker.end()
        rest = body[start:]
        # Stop at the next top-level separator+heading that indicates another section
        # (e.g. AI Summary). This is the only safe delimiter; original content may
        # itself contain Markdown headings.
        tail_match = re.search(r"^\s*---\s*\n(?=#\s+)", rest, flags=re.MULTILINE)
        content = rest[: tail_match.start()] if tail_match else rest
        # Strip a single leading newline added by our renderer.
        if content.startswith("\n"):
            content = content[1:]
        return content.rstrip("\n")

    def _extract_tail_after_original(self, body: str) -> str:
        # Preserve anything from the first `---` separator that precedes another
        # top-level heading (e.g. AI Summary) onward.
        m = re.search(r"^\s*---\s*\n(?=#\s+)", body, flags=re.MULTILINE)
        if not m:
            return ""
        return body[m.start() :].strip("\n")

    def upsert_ai_summary(self, path: Path, summary: str, *, updated_at: str) -> None:
        """Add/replace the AI Summary section without touching original content."""
        raw = path.read_text(encoding="utf-8")
        meta, body = self._split_frontmatter(raw)
        original = self._extract_original_content(body)
        meta["updated_at"] = updated_at
        summary_clean = summary.strip()
        tail = f"---\n\n# AI Summary\n\n{summary_clean}" if summary_clean else ""
        rendered = self._render_note(meta, original, tail=tail)
        self._atomic_write_text(path, rendered)

    def _atomic_write_text(self, path: Path, text: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(text, encoding="utf-8")
        tmp.replace(path)

    def read_text_file(self, path: Path, max_bytes: int | None = None) -> str:
        data = path.read_bytes()
        if max_bytes is not None and len(data) > max_bytes:
            raise ValueError(f"File is too large to load ({len(data)} bytes).")
        # Try utf-8 first, then fallback.
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            text = data.decode("utf-8", errors="replace")
        # Normalize line endings for consistent storage/rendering in Markdown notes.
        return text.replace("\r\n", "\n").replace("\r", "\n")
