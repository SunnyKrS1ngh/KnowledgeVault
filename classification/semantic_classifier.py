"""Optional embedding-based semantic matching (Phase 4).

Uses a local embedding provider when available. Falls back gracefully.
"""
from __future__ import annotations

import math
from typing import Optional

from classification.classifier import TopicProfile, _normalize_keywords
from services.ai_provider import EmbeddingProvider
from services.logging_service import get_logger
from storage.models import Category

log = get_logger()


def cosine(a: list[float], b: list[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0.0 or nb == 0.0:
        return 0.0
    return dot / (na * nb)


class EmbeddingSemanticMatcher:
    def __init__(self, provider: EmbeddingProvider) -> None:
        self.provider = provider

    def rank_profiles(self, item_text: str, profiles: list[TopicProfile]) -> list[tuple[TopicProfile, float]]:
        texts = [item_text] + [p.profile_text() for p in profiles]
        vectors = self.provider.embed(texts)
        if len(vectors) != len(texts):
            raise RuntimeError("Embedding provider returned unexpected vector count.")
        item_vec = vectors[0]
        scored: list[tuple[TopicProfile, float]] = []
        for profile, vec in zip(profiles, vectors[1:]):
            scored.append((profile, cosine(item_vec, vec)))
        scored.sort(key=lambda x: x[1], reverse=True)
        return scored
