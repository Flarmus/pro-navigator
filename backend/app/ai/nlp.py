"""Разбор свободного текста школьника: что нравится и что не нравится.

Текст делится на фразы, у каждой определяется полярность (есть ли отрицание вроде «не люблю»,
«терпеть не могу»), затем фраза сопоставляется с навыками графа через эмбеддинги.
Результат — список сигналов «+ робототехника», «− медицина», который объясним человеку.
"""

import re
from dataclasses import dataclass

from app.ai.embeddings import Embedder, cosine

_SPLIT = re.compile(r"[.!?;,\n]+|\s+(?:но|однако|зато|а)\s+", re.IGNORECASE)
_NEGATIVE = re.compile(
    r"\b(не\s+(?:люблю|нравит\w*|понравил\w*|хочу|интерес\w*|выношу|переношу|могу|умею|понимаю"
    r"|получил\w*|получа\w*|зашло|для\s+меня)"
    r"|терпеть\s+не\s+могу|ненавижу|скучн\w*|боюсь|страшн\w*|противн\w*|раздража\w*|не\s+моё|не\s+мое"
    r"|устал\w*|утомительн\w*|тяжел\w*|разочаров\w*)\b",
    re.IGNORECASE,
)
_POSITIVE = re.compile(
    r"\b(люблю|нравит\w*|понравил\w*|интерес\w*|увлека\w*|хочу|мечтаю|обожаю|занимаюсь|получа\w*"
    r"|получил\w*|умею|круто|здорово|классн\w*|захватыва\w*|вдохнов\w*)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Phrase:
    text: str
    polarity: int  # +1 нравится, -1 не нравится, 0 нейтрально


@dataclass(frozen=True)
class Signal:
    phrase: str
    polarity: int
    target_id: str
    target_name: str
    similarity: float


def split_phrases(text: str) -> list[Phrase]:
    phrases = []
    for chunk in _SPLIT.split(text):
        chunk = chunk.strip(" ,-–—")
        if len(chunk) < 3:
            continue
        if _NEGATIVE.search(chunk):
            polarity = -1
        elif _POSITIVE.search(chunk):
            polarity = 1
        else:
            polarity = 0
        phrases.append(Phrase(chunk, polarity))
    return phrases


def sentiment(text: str) -> float:
    """Тональность отзыва от −1 до 1: баланс фраз «понравилось» и «не понравилось»."""
    phrases = [p for p in split_phrases(text) if p.polarity]
    if not phrases:
        return 0.0
    return sum(p.polarity for p in phrases) / len(phrases)


def extract_signals(
    text: str,
    targets: list[tuple[str, str, list[float]]],
    embedder: Embedder,
    threshold: float = 0.3,
    per_phrase: int = 2,
) -> list[Signal]:
    """Сопоставляет фразы с целями (id, название, эмбеддинг) и возвращает значимые сигналы."""
    phrases = split_phrases(text)
    if not phrases or not targets:
        return []
    vectors = embedder.embed([p.text for p in phrases])
    signals: list[Signal] = []
    for phrase, vec in zip(phrases, vectors, strict=True):
        scored = sorted(
            ((cosine(vec, emb), tid, name) for tid, name, emb in targets), reverse=True
        )[:per_phrase]
        polarity = phrase.polarity or 1  # нейтральное упоминание считаем интересом
        signals += [
            Signal(phrase.text, polarity, tid, name, round(sim, 3))
            for sim, tid, name in scored
            if sim >= threshold
        ]
    return signals
