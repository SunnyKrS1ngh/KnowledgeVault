"""Optional local AI providers (Phase 4).

No cloud APIs required. Providers are best-effort and must fail gracefully.
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Optional, Protocol

from services.logging_service import get_logger

log = get_logger()


class TextGenerationProvider(Protocol):
    def is_available(self) -> bool: ...
    def generate(self, prompt: str, *, system: str = "", timeout: int = 30) -> str: ...


class EmbeddingProvider(Protocol):
    def is_available(self) -> bool: ...
    def embed(self, texts: list[str], *, timeout: int = 30) -> list[list[float]]: ...


@dataclass
class AiResult:
    ok: bool
    value: str = ""
    error: str = ""


class NullTextProvider:
    def is_available(self) -> bool:
        return False

    def generate(self, prompt: str, *, system: str = "", timeout: int = 30) -> str:
        raise RuntimeError("AI provider is not configured.")


class NullEmbeddingProvider:
    def is_available(self) -> bool:
        return False

    def embed(self, texts: list[str], *, timeout: int = 30) -> list[list[float]]:
        raise RuntimeError("Embedding provider is not configured.")


class OllamaProvider:
    """Local Ollama provider (http://localhost:11434 by default)."""

    def __init__(self, base_url: str, model: str) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model.strip()

    def is_available(self) -> bool:
        # Best-effort quick check: do not hard-fail app startup.
        try:
            req = urllib.request.Request(self.base_url + "/api/tags", method="GET")
            with urllib.request.urlopen(req, timeout=2) as resp:
                return 200 <= resp.status < 300
        except Exception:
            return False

    def generate(self, prompt: str, *, system: str = "", timeout: int = 60) -> str:
        payload: dict[str, Any] = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
        }
        if system:
            payload["system"] = system
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            self.base_url + "/api/generate",
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
        except urllib.error.URLError as e:
            raise RuntimeError(f"Could not reach local Ollama at {self.base_url}: {e}") from e
        try:
            obj = json.loads(raw)
        except Exception as e:
            raise RuntimeError("Invalid response from Ollama.") from e
        return str(obj.get("response", "")).strip()

    def embed(self, texts: list[str], *, timeout: int = 60) -> list[list[float]]:
        # Uses Ollama embeddings API (one input at a time for compatibility).
        vectors: list[list[float]] = []
        for text in texts:
            payload = {"model": self.model, "prompt": text}
            data = json.dumps(payload).encode("utf-8")
            req = urllib.request.Request(
                self.base_url + "/api/embeddings",
                data=data,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=timeout) as resp:
                    raw = resp.read().decode("utf-8", errors="replace")
            except urllib.error.URLError as e:
                raise RuntimeError(f"Could not reach local Ollama at {self.base_url}: {e}") from e
            obj = json.loads(raw)
            emb = obj.get("embedding")
            if not isinstance(emb, list):
                raise RuntimeError("Ollama embeddings response missing 'embedding'.")
            vectors.append([float(x) for x in emb])
        return vectors


class AiService:
    """Facade used by the app. All methods are safe/no-throw for UI callers."""

    def __init__(self, provider: Optional[TextGenerationProvider] = None) -> None:
        self.provider: TextGenerationProvider = provider or NullTextProvider()

    def set_provider(self, provider: TextGenerationProvider) -> None:
        self.provider = provider

    def available(self) -> bool:
        try:
            return self.provider.is_available()
        except Exception:
            return False

    def summarize(self, title: str, content: str) -> AiResult:
        if not self.available():
            return AiResult(ok=False, error="AI provider is not available. Configure local Ollama in Settings.")
        prompt = (
            "Summarize the following note for a personal knowledge base. "
            "Be concise (3-6 bullet points or a short paragraph). Preserve key facts.\n\n"
            f"Title: {title}\n\nContent:\n{content[:6000]}"
        )
        try:
            text = self.provider.generate(prompt, system="You are a helpful local knowledge assistant.")
            return AiResult(ok=True, value=text.strip())
        except Exception as e:
            log.warning("AI summary failed: %s", e)
            return AiResult(ok=False, error=str(e))

    def suggest_tags(self, title: str, content: str) -> AiResult:
        if not self.available():
            return AiResult(ok=False, error="AI provider is not available.")
        prompt = (
            "Suggest 3 to 7 short tags for this note. Return ONLY a comma-separated list of tags.\n\n"
            f"Title: {title}\n\nContent:\n{content[:4000]}"
        )
        try:
            text = self.provider.generate(prompt, system="Return only comma-separated tags.")
            return AiResult(ok=True, value=text.strip())
        except Exception as e:
            log.warning("AI tag suggestion failed: %s", e)
            return AiResult(ok=False, error=str(e))
