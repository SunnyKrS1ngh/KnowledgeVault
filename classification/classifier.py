"""Hybrid classification engine (Phase 2).

Uses configurable topic descriptions/keywords from categories plus lightweight
keyword and TF-IDF scoring. This is heuristic, not semantic understanding.
"""
from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass
from typing import Iterable, Optional

from classification.models import ClassificationSuggestion
from storage.markdown_storage import slugify_filename
from storage.models import Category, Item

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "but", "by", "for", "from", "has", "have",
    "in", "into", "is", "it", "its", "of", "on", "or", "that", "the", "their", "this", "to",
    "was", "were", "will", "with", "you", "your", "about", "can", "could", "should", "would",
    "we", "our", "they", "them", "he", "she", "i", "me", "my", "mine", "us", "not", "than",
    "then", "so", "if", "when", "what", "which", "who", "how", "why", "also", "just", "more",
    "most", "other", "some", "such", "no", "nor", "too", "very", "up", "down", "out", "over",
}

WORD_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_\-+/]{1,}")


@dataclass
class TopicProfile:
    category_id: int
    category_name: str
    topic_id: Optional[int]
    topic_name: str
    description: str
    keywords: list[str]

    @property
    def label(self) -> str:
        return f"{self.category_name}/{self.topic_name}"

    def profile_text(self) -> str:
        return " ".join([
            self.category_name.replace("_", " "),
            self.topic_name.replace("_", " "),
            self.description,
            " ".join(self.keywords),
        ])


def tokenize(text: str) -> list[str]:
    tokens = [t.lower() for t in WORD_RE.findall(text or "")]
    out: list[str] = []
    for t in tokens:
        t = t.strip("_-+/")
        if len(t) < 2:
            continue
        if t in STOPWORDS:
            continue
        out.append(t)
    return out


def _normalize_keywords(raw: str) -> list[str]:
    if not raw:
        return []
    parts = re.split(r"[\n,;]+", raw)
    keywords: list[str] = []
    for p in parts:
        k = p.strip().lower()
        if k:
            keywords.append(k)
    return keywords


class HybridClassifier:
    """Simple hybrid keyword + TF-IDF classifier."""

    def __init__(self) -> None:
        pass

    def build_topic_profiles(self, categories: list[Category]) -> list[TopicProfile]:
        mains = [c for c in categories if c.parent_category_id is None]
        topics = [c for c in categories if c.parent_category_id is not None]
        topics_by_parent: dict[int, list[Category]] = {}
        for t in topics:
            topics_by_parent.setdefault(int(t.parent_category_id), []).append(t)

        profiles: list[TopicProfile] = []
        for main in mains:
            children = topics_by_parent.get(main.id, [])
            if not children:
                # Treat main category as its own target topic.
                profiles.append(
                    TopicProfile(
                        category_id=main.id,
                        category_name=main.name,
                        topic_id=None,
                        topic_name="Other",
                        description=main.description,
                        keywords=_normalize_keywords(main.keywords),
                    )
                )
                continue
            for child in children:
                # Merge main keywords with topic keywords so main-level hints help.
                merged_keywords = _normalize_keywords(main.keywords) + _normalize_keywords(child.keywords)
                desc = " ".join([main.description or "", child.description or ""]).strip()
                profiles.append(
                    TopicProfile(
                        category_id=main.id,
                        category_name=main.name,
                        topic_id=child.id,
                        topic_name=child.name,
                        description=desc,
                        keywords=merged_keywords,
                    )
                )
        return profiles

    def classify_item(self, item: Item, categories: list[Category]) -> ClassificationSuggestion:
        profiles = self.build_topic_profiles(categories)
        if not profiles:
            return self._fallback(item, "No categories configured")

        text = f"{item.title}\n\n{item.original_content}".strip()
        text_lower = text.lower()
        doc_tokens = tokenize(text)
        if not doc_tokens and not text_lower.strip():
            return self._fallback(item, "Empty content")

        # TF-IDF corpus over profiles.
        profile_tokens = [tokenize(p.profile_text()) for p in profiles]
        idf = self._compute_idf(profile_tokens)
        doc_vec = self._tfidf_vector(doc_tokens, idf)

        scored: list[tuple[TopicProfile, float, float, float, list[str]]] = []
        for profile, p_tokens in zip(profiles, profile_tokens):
            kw_score, matched = self._keyword_score(text_lower, doc_tokens, profile.keywords)
            prof_vec = self._tfidf_vector(p_tokens, idf)
            sim_score = self._cosine(doc_vec, prof_vec)
            # Weighted hybrid. Keyword matches are strong signal; TF-IDF adds softer similarity.
            combined = (0.65 * kw_score) + (0.35 * sim_score)
            scored.append((profile, combined, kw_score, sim_score, matched))

        scored.sort(key=lambda x: x[1], reverse=True)
        best, combined, kw_score, sim_score, matched = scored[0]
        second_score = scored[1][1] if len(scored) > 1 else 0.0
        margin = combined - second_score

        # Confidence heuristic (transparent, not semantic).
        if combined >= 0.55 and margin >= 0.08:
            label = "high"
        elif combined >= 0.28:
            label = "medium"
        else:
            label = "low"

        is_fallback = label == "low" or combined < 0.20
        if is_fallback:
            fallback = self._pick_misc_profile(profiles) or best
            reason = self._reason_text(combined, kw_score, sim_score, matched, fallback=True, margin=margin)
            return self._suggestion_for_profile(
                item,
                fallback,
                confidence=max(0.05, min(combined, 0.29)),
                label="low",
                reason=reason,
                is_fallback=True,
            )

        reason = self._reason_text(combined, kw_score, sim_score, matched, fallback=False, margin=margin)
        return self._suggestion_for_profile(
            item,
            best,
            confidence=max(0.0, min(combined, 0.99)),
            label=label,
            reason=reason,
            is_fallback=False,
        )

    def _suggestion_for_profile(
        self,
        item: Item,
        profile: TopicProfile,
        *,
        confidence: float,
        label: str,
        reason: str,
        is_fallback: bool,
    ) -> ClassificationSuggestion:
        tags = self._suggest_tags(item, profile)
        filename = slugify_filename(item.title) + ".md"
        destination = f"Knowledge/{profile.category_name}/{profile.topic_name}/"
        return ClassificationSuggestion(
            item_id=item.id,
            title=item.title,
            suggested_category=profile.category_name,
            suggested_topic=profile.topic_name,
            suggested_tags=tags,
            suggested_filename=filename,
            summary="",
            confidence=round(confidence, 3),
            confidence_label=label,
            destination_folder=destination,
            reason=reason,
            is_fallback=is_fallback,
            needs_review=True,  # always require review in Phase 2
            category_id=profile.category_id,
            topic_id=profile.topic_id,
        )

    def _fallback(self, item: Item, reason: str) -> ClassificationSuggestion:
        filename = slugify_filename(item.title) + ".md"
        return ClassificationSuggestion(
            item_id=item.id,
            title=item.title,
            suggested_category="Miscellaneous",
            suggested_topic="Other",
            suggested_tags=[],
            suggested_filename=filename,
            summary="",
            confidence=0.0,
            confidence_label="low",
            destination_folder="Knowledge/Miscellaneous/Other/",
            reason=f"Fallback: {reason}. Manual review required.",
            is_fallback=True,
            needs_review=True,
        )

    def _pick_misc_profile(self, profiles: list[TopicProfile]) -> Optional[TopicProfile]:
        for p in profiles:
            if p.category_name.lower() == "miscellaneous":
                # Prefer explicit Other topic.
                if p.topic_name.lower() == "other":
                    return p
        for p in profiles:
            if p.category_name.lower() == "miscellaneous":
                return p
        return None

    def _keyword_score(self, text_lower: str, doc_tokens: list[str], keywords: list[str]) -> tuple[float, list[str]]:
        if not keywords:
            return 0.0, []
        doc_token_set = set(doc_tokens)
        matched: list[str] = []
        score = 0.0
        for kw in keywords:
            kw_norm = kw.lower().strip()
            if not kw_norm:
                continue
            if " " in kw_norm or "-" in kw_norm or "_" in kw_norm:
                # Phrase match in raw text.
                if kw_norm in text_lower:
                    matched.append(kw_norm)
                    score += 1.5
            else:
                if kw_norm in doc_token_set:
                    matched.append(kw_norm)
                    score += 1.0
        if not matched:
            return 0.0, []
        # Normalize by keyword count but keep a floor so one strong match matters.
        norm = score / max(3.0, (len(keywords) * 0.6))
        return min(1.0, norm), matched[:8]

    def _compute_idf(self, docs: list[list[str]]) -> dict[str, float]:
        n = len(docs)
        df: Counter[str] = Counter()
        for doc in docs:
            for term in set(doc):
                df[term] += 1
        idf: dict[str, float] = {}
        for term, freq in df.items():
            idf[term] = math.log((1 + n) / (1 + freq)) + 1.0
        return idf

    def _tfidf_vector(self, tokens: list[str], idf: dict[str, float]) -> dict[str, float]:
        if not tokens:
            return {}
        tf = Counter(tokens)
        total = float(sum(tf.values()))
        vec: dict[str, float] = {}
        for term, count in tf.items():
            vec[term] = (count / total) * idf.get(term, 0.0)
        return vec

    def _cosine(self, a: dict[str, float], b: dict[str, float]) -> float:
        if not a or not b:
            return 0.0
        # Iterate over smaller dict.
        if len(a) > len(b):
            a, b = b, a
        dot = sum(val * b.get(key, 0.0) for key, val in a.items())
        norm_a = math.sqrt(sum(v * v for v in a.values()))
        norm_b = math.sqrt(sum(v * v for v in b.values()))
        if norm_a == 0.0 or norm_b == 0.0:
            return 0.0
        return dot / (norm_a * norm_b)

    def _suggest_tags(self, item: Item, profile: TopicProfile) -> list[str]:
        # Simple heuristic tags: top keywords present + a few frequent tokens.
        text = f"{item.title}\n{item.original_content}".lower()
        tags: list[str] = []
        for kw in profile.keywords:
            k = kw.lower().strip()
            if not k or " " in k:
                continue
            if k in text and k not in tags:
                tags.append(k)
            if len(tags) >= 5:
                break
        if len(tags) < 3:
            counts = Counter(tokenize(text))
            for token, _ in counts.most_common(10):
                if token in tags:
                    continue
                if len(token) < 3:
                    continue
                tags.append(token)
                if len(tags) >= 5:
                    break
        return tags[:5]

    def _reason_text(
        self,
        combined: float,
        kw_score: float,
        sim_score: float,
        matched: list[str],
        *,
        fallback: bool,
        margin: float,
    ) -> str:
        base = (
            f"Hybrid heuristic (keyword+TF-IDF), not semantic understanding. "
            f"score={combined:.2f} (kw={kw_score:.2f}, tfidf={sim_score:.2f}, margin={margin:.2f})"
        )
        if matched:
            base += f"; matched: {', '.join(matched[:5])}"
        if fallback:
            base += ". Low confidence — flagged for manual review."
        return base

    def suggest_new_topic_name(self, item: Item) -> str:
        """Heuristic new-topic suggestion (suggestion only, never auto-created)."""
        tokens = tokenize(f"{item.title}\n{item.original_content}")
        if not tokens:
            return ""
        counts = Counter(tokens)
        top = [t for t, _ in counts.most_common(3) if len(t) > 2]
        if not top:
            return ""
        name = "_".join(word.capitalize() for word in top[:2])
        return name[:40]

    def find_related_items(self, item: Item, candidates: list[Item], *, limit: int = 3) -> list[str]:
        """Offline related-note suggestion using TF-IDF cosine similarity."""
        if not candidates:
            return []
        docs = [tokenize(f"{c.title}\n{c.original_content}") for c in candidates]
        query = tokenize(f"{item.title}\n{item.original_content}")
        if not query:
            return []
        idf = self._compute_idf(docs + [query])
        qv = self._tfidf_vector(query, idf)
        scored: list[tuple[float, str]] = []
        for cand, doc in zip(candidates, docs):
            if cand.id == item.id:
                continue
            sv = self._cosine(qv, self._tfidf_vector(doc, idf))
            if sv > 0.05:
                scored.append((sv, cand.id))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [item_id for _, item_id in scored[:limit]]
