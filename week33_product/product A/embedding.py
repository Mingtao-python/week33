"""Small local hashed-text embedding for repeatable retrieval experiments."""

from __future__ import annotations

import hashlib
import math
import re


DIMENSIONS = 128


def embed_text(text: str, dimensions: int = DIMENSIONS) -> list[float]:
    """Map words and adjacent word pairs into a normalized signed vector.

    This is a lightweight feature-hashing baseline, not a trained language model.
    It is content-dependent and works with the cosine retrieval carried forward
    from Week 32, so search results are calculated rather than canned.
    """
    terms = re.findall(r"[a-z0-9]+", text.lower())
    if not terms:
        raise ValueError("text must contain searchable words")
    features = terms + [f"{left}_{right}" for left, right in zip(terms, terms[1:])]
    vector = [0.0] * dimensions
    for feature in features:
        digest = hashlib.blake2b(feature.encode("utf-8"), digest_size=8).digest()
        value = int.from_bytes(digest, "big")
        index = value % dimensions
        sign = 1.0 if (value >> 8) & 1 else -1.0
        vector[index] += sign
    norm = math.sqrt(sum(component * component for component in vector))
    return [component / norm for component in vector] if norm else vector
