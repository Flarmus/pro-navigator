"""Эмбеддинги текста для семантического поиска и NLP.

Два бэкенда с одинаковым интерфейсом:
- ``fastembed`` — многоязычная модель paraphrase-multilingual-MiniLM-L12-v2 (ONNX, без torch),
  понимает смысл русского текста; скачивается при первом запуске;
- ``hashing`` — детерминированные хешированные n-граммы символов. Не требует сети и моделей,
  используется в тестах/CI и как запасной вариант, если модель недоступна.
"""

import hashlib
import logging
import math
import re
from functools import lru_cache
from typing import Protocol

from app.core.config import get_settings
from app.models.graph import EMBEDDING_DIM

log = logging.getLogger(__name__)

FASTEMBED_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
_WORD = re.compile(r"[a-zа-яё0-9]+", re.IGNORECASE)


class Embedder(Protocol):
    name: str

    def embed(self, texts: list[str]) -> list[list[float]]: ...


def _normalize(v: list[float]) -> list[float]:
    norm = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / norm for x in v]


class HashingEmbedder:
    """Хешированные символьные n-граммы (3–5) слов: устойчиво к словоформам русского языка."""

    name = "hashing"

    def __init__(self, dim: int = EMBEDDING_DIM) -> None:
        self.dim = dim

    def _vector(self, text: str) -> list[float]:
        v = [0.0] * self.dim
        for word in _WORD.findall(text.lower().replace("ё", "е")):
            padded = f"<{word}>"
            for n in (3, 4, 5):
                for i in range(len(padded) - n + 1):
                    h = int.from_bytes(
                        hashlib.blake2b(padded[i : i + n].encode(), digest_size=8).digest()
                    )
                    v[h % self.dim] += 1.0 if (h >> 32) & 1 else -1.0
        return _normalize(v)

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._vector(t) for t in texts]


class FastEmbedder:
    name = "fastembed"

    def __init__(self) -> None:
        from fastembed import TextEmbedding

        self._model = TextEmbedding(FASTEMBED_MODEL)

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [_normalize([float(x) for x in v]) for v in self._model.embed(texts)]


@lru_cache
def get_embedder() -> Embedder:
    backend = get_settings().embeddings_backend
    if backend == "hashing":
        return HashingEmbedder()
    try:
        return FastEmbedder()
    except Exception as exc:  # сеть недоступна, модель не скачалась и т. п.
        if backend == "fastembed":
            raise
        log.warning("Модель эмбеддингов недоступна (%s), используется hashing-бэкенд", exc)
        return HashingEmbedder()


def cosine(a: list[float], b: list[float]) -> float:
    num = sum(x * y for x, y in zip(a, b, strict=True))
    den = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return num / den if den else 0.0
