"""Даты в русском тексте: «26 декабря», «с 8 по 13 июня», «8–13 июня 2027», «26.12.2026».

Год в анонсах часто не пишут — берём ближайший подходящий относительно даты публикации.
"""

import re
from dataclasses import dataclass
from datetime import date

MONTHS = {
    "январ": 1,
    "феврал": 2,
    "март": 3,
    "апрел": 4,
    "ма": 5,
    "июн": 6,
    "июл": 7,
    "август": 8,
    "сентябр": 9,
    "октябр": 10,
    "ноябр": 11,
    "декабр": 12,
}
_MONTH = r"(январ[яь]|феврал[яь]|марта?|апрел[яь]|ма[яй]|июн[яь]|июл[яь]|августа?|сентябр[яь]|октябр[яь]|ноябр[яь]|декабр[яь])"
_RANGE = re.compile(
    rf"(?:с\s+)?(\d{{1,2}})(?:\s+{_MONTH})?\s*(?:[-–—]|по)\s*(\d{{1,2}})\s+{_MONTH}(?:\s+(\d{{4}}))?",
    re.IGNORECASE,
)
_SINGLE = re.compile(rf"\b(\d{{1,2}})\s+{_MONTH}(?:\s+(\d{{4}}))?", re.IGNORECASE)
_NUMERIC = re.compile(r"\b(\d{1,2})\.(\d{1,2})\.(\d{4})\b")


@dataclass(frozen=True)
class Found:
    start: date
    end: date | None
    quote: str  # точный фрагмент текста


def _month(word: str) -> int:
    word = word.lower()
    for stem, num in MONTHS.items():
        if word.startswith(stem):
            return num
    raise ValueError(word)


def _make(day: int, month: int, year: int | None, ref: date) -> date | None:
    years = [year] if year else [ref.year, ref.year + 1]
    for y in years:
        try:
            d = date(y, month, day)
        except ValueError:
            return None
        # без года: дата не может быть больше чем на ~2 месяца раньше даты публикации
        if year or (d - ref).days >= -60:
            return d
    return None


def find_dates(text: str, ref: date) -> list[Found]:
    found: list[Found] = []
    taken: list[tuple[int, int]] = []

    def free(a: int, b: int) -> bool:
        return all(b <= x or a >= y for x, y in taken)

    for m in _RANGE.finditer(text):
        d1, m1, d2, m2, y = m.groups()
        month2 = _month(m2)
        month1 = _month(m1) if m1 else month2
        year = int(y) if y else None
        end = _make(int(d2), month2, year, ref)
        start = _make(int(d1), month1, year or (end.year if end else None), ref)
        if start and end and start > end:
            start = _make(int(d1), month1, end.year - 1, ref)
        if start and end:
            found.append(Found(start, end, m.group(0)))
            taken.append(m.span())
    for m in _SINGLE.finditer(text):
        if not free(*m.span()):
            continue
        d, mon, y = m.groups()
        if (when := _make(int(d), _month(mon), int(y) if y else None, ref)) is not None:
            found.append(Found(when, None, m.group(0)))
            taken.append(m.span())
    for m in _NUMERIC.finditer(text):
        try:
            when = date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
        except ValueError:
            continue
        found.append(Found(when, None, m.group(0)))
    return found
