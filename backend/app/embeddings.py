"""Deterministic, offline-safe embeddings built from hashed n-gram features.

The default embedder needs no model download: it hashes word unigrams/bigrams and
character 3-5 grams into a fixed 384-dimensional vector with sublinear term
frequency weighting and L2 normalization. Identical inputs always produce
identical vectors, and lexically similar inputs yield high cosine similarity.

If ``USE_SENTENCE_TRANSFORMERS=true`` and the optional dependency is installed,
sentence-transformers is used instead (with automatic fallback if unavailable).
"""

from __future__ import annotations

import hashlib
import math
import re
from collections import Counter
from functools import lru_cache

import numpy as np

from app.config import settings

DIMENSION = 384
_WORD_RE = re.compile(r"[a-z0-9][a-z0-9+#./-]*")
_WORD_WEIGHTS = {1: 3.0, 2: 2.2}
_CHAR_NGRAMS = (3, 4, 5)
_CHAR_WEIGHT = 0.75

_st_model = None
_st_failed = False


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").lower()).strip()


def _tokens(text: str) -> list[str]:
    return _WORD_RE.findall(_normalize(text))


def _hash_feature(feature: str) -> tuple[int, float]:
    digest = hashlib.blake2b(feature.encode("utf-8"), digest_size=8).digest()
    index = int.from_bytes(digest[:4], "big") % DIMENSION
    sign = 1.0 if digest[4] & 1 else -1.0
    return index, sign


def _hashed_vector(features: Counter[str]) -> list[float]:
    vec = np.zeros(DIMENSION, dtype=np.float64)
    for feature, count in features.items():
        if count <= 0:
            continue
        index, sign = _hash_feature(feature)
        weight = 1.0 + math.log(count)
        vec[index] += sign * weight * _feature_weight(feature)
    norm = float(np.linalg.norm(vec))
    if norm > 0:
        vec /= norm
    return [round(float(value), 8) for value in vec]


def _feature_weight(feature: str) -> float:
    if feature.startswith("w1:"):
        return _WORD_WEIGHTS[1]
    if feature.startswith("w2:"):
        return _WORD_WEIGHTS[2]
    return _CHAR_WEIGHT


def _deterministic_embed(text: str) -> list[float]:
    words = _tokens(text)
    if not words:
        return [0.0] * DIMENSION

    features: Counter[str] = Counter()
    for word in words:
        features[f"w1:{word}"] += 1
    for left, right in zip(words, words[1:]):
        features[f"w2:{left} {right}"] += 1

    normalized = " ".join(words)
    padded = f" {normalized} "
    for n in _CHAR_NGRAMS:
        for i in range(max(0, len(padded) - n + 1)):
            gram = padded[i : i + n]
            if gram.strip():
                features[f"c{n}:{gram}"] += 1

    return _hashed_vector(features)


def _get_st_model():
    global _st_model, _st_failed
    if _st_model is not None:
        return _st_model
    if _st_failed:
        return None
    try:
        from sentence_transformers import SentenceTransformer  # type: ignore

        _st_model = SentenceTransformer("all-MiniLM-L6-v2")
        return _st_model
    except Exception:
        _st_failed = True
        return None


def embedding_provider() -> str:
    """Return the active embedding backend name (useful for diagnostics/tests)."""
    if settings.use_sentence_transformers and _get_st_model() is not None:
        return "sentence-transformers"
    return "hashed-ngram"


def embed(text: str) -> list[float]:
    """Return a deterministic, L2-normalized embedding for ``text``."""
    if settings.use_sentence_transformers:
        model = _get_st_model()
        if model is not None:
            vector = model.encode(text or "", normalize_embeddings=True)
            return [round(float(v), 8) for v in vector]
    return _deterministic_embed(text)


def embed_many(texts: list[str]) -> list[list[float]]:
    """Embed a sequence of strings, preserving order."""
    if settings.use_sentence_transformers:
        model = _get_st_model()
        if model is not None and texts:
            vectors = model.encode(texts, normalize_embeddings=True)
            return [[round(float(v), 8) for v in vec] for vec in vectors]
    return [_deterministic_embed(text) for text in texts]


def cosine_similarity(a: list[float], b: list[float]) -> float:
    """Cosine similarity between two equal-length vectors, clamped to [-1, 1]."""
    if not a or not b or len(a) != len(b):
        return 0.0
    va = np.asarray(a, dtype=np.float64)
    vb = np.asarray(b, dtype=np.float64)
    denom = float(np.linalg.norm(va) * np.linalg.norm(vb))
    if denom == 0.0:
        return 0.0
    return float(np.clip(np.dot(va, vb) / denom, -1.0, 1.0))


@lru_cache(maxsize=4096)
def embed_cached(text: str) -> tuple[float, ...]:
    """Cached variant used by retrieval to avoid repeated hashing."""
    return tuple(embed(text))
