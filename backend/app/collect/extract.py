"""Извлечение события со страницы: правила + LLM, каждое поле подтверждается цитатой.

LLM (бесплатные модели OpenRouter) лучше понимает свободный текст анонса, но может
ошибиться или «додумать». Поэтому её ответ принимается, только если:
* цитаты для даты, места и классов дословно есть в тексте страницы;
* дата, которую назвала модель, совпадает с датой, которую наш парсер нашёл в её же цитате.
Если LLM недоступна или ответ не прошёл проверку, работает разбор по правилам.
"""

import re
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from sqlalchemy.orm import Session

from app.ai.llm import complete_json
from app.collect.dates import Found, find_dates
from app.collect.html import Document
from app.models.graph import OpportunityFormat

FORMAT_WORDS: list[tuple[OpportunityFormat, str]] = [
    (OpportunityFormat.OPEN_DAY, r"дн(?:я|и|ей|ь) открытых дверей|день открытых дверей"),
    (OpportunityFormat.TRIAL, r"профпроб|профессиональн\w* проб|мастер-класс"),
    (OpportunityFormat.EXCURSION, r"экскурси"),
    (OpportunityFormat.PROJECT, r"хакатон|проектн\w* (?:смен|интенсив)|интенсив"),
    (OpportunityFormat.OLYMPIAD, r"олимпиад|чемпионат|соревновани|конкурс"),
    (OpportunityFormat.LECTURE, r"лекци|встреч\w* с|профориентационн\w* урок|семинар"),
    (OpportunityFormat.COURSE, r"\bкурс|школ\w* юн"),
    (OpportunityFormat.CLUB, r"набор в|кружок|объединени|квантум"),
    (OpportunityFormat.INTERNSHIP, r"стажировк|практик"),
]
_GRADES = re.compile(r"(\d{1,2})\s*[-–—]\s*(\d{1,2})(?:-?х)?\s+класс", re.IGNORECASE)
_AGES = re.compile(r"(\d{1,2})\s*[-–—]\s*(\d{1,2})\s+лет", re.IGNORECASE)
_AGE_FROM = re.compile(r"(?:от|с)\s+(\d{1,2})\s+лет", re.IGNORECASE)
_DEADLINE = re.compile(r"(?:\bдо|заяв\w*|регистрац\w*|при[её]м\w*)[^.\n]{0,25}$", re.IGNORECASE)
_ONLINE = re.compile(r"\bонлайн\b|дистанционн|в формате видеоконференц", re.IGNORECASE)


@dataclass
class Extracted:
    title: str
    description: str
    format: OpportunityFormat
    starts_on: date
    ends_on: date | None
    grade_min: int
    grade_max: int
    online: bool
    municipality_id: str | None
    evidence: dict[str, str] = field(default_factory=dict)
    method: str = "rules"


_BOUNDARY = re.compile(
    r"(?<!\bул)(?<!\bг)(?<!\bд)(?<!\bпр)(?<!\bим)(?<!\bстр)(?<!\bкорп)[.!?](?=\s+[А-ЯЁA-Z«\"])|\n"
)


def sentence_with(text: str, quote: str) -> str:
    """Предложение, в котором стоит цитата (сокращения вроде «ул.» и «г.» его не обрывают)."""
    i = text.find(quote)
    if i < 0:
        return quote
    start = 0
    for b in _BOUNDARY.finditer(text, 0, i):
        start = b.end()
    after = _BOUNDARY.search(text, i + len(quote))
    end = after.end() if after else len(text)
    return text[start:end].strip()


def _event_dates(text: str, ref: date) -> list[Found]:
    """Даты, которые похожи на дату события, а не на срок подачи заявок."""
    out = []
    for f in find_dates(text, ref):
        before = text[max(0, text.find(f.quote) - 40) : text.find(f.quote)]
        if not _DEADLINE.search(before):
            out.append(f)
    return out


def _grades(text: str) -> tuple[int, int, str] | None:
    if m := _GRADES.search(text):
        lo, hi = sorted((int(m.group(1)), int(m.group(2))))
        if 1 <= lo <= hi <= 11:
            return lo, hi, m.group(0)
    if m := _AGES.search(text):
        lo, hi = sorted((int(m.group(1)), int(m.group(2))))
        return max(1, min(11, lo - 6)), max(1, min(11, hi - 6)), m.group(0)
    if m := _AGE_FROM.search(text):
        return max(1, min(11, int(m.group(1)) - 6)), 11, m.group(0)
    return None


def _format(text: str) -> tuple[OpportunityFormat, str] | None:
    for fmt, pattern in FORMAT_WORDS:
        if m := re.search(pattern, text, re.IGNORECASE):
            return fmt, m.group(0)
    return None


def find_municipality(text: str, names: dict[str, str]) -> tuple[str, str] | None:
    """Город по основе названия: «Екатеринбург», «в Екатеринбурге», «Нижнем Тагиле»."""
    for mid, name in names.items():
        words = [w[:-1] if len(w) > 5 else w for w in name.split()]
        pattern = r"\b" + r"\w*\s+".join(map(re.escape, words)) + r"\w*"
        if m := re.search(pattern, text, re.IGNORECASE):
            return mid, m.group(0)
    return None


def excerpt(text: str, title: str = "", limit: int = 600) -> str:
    """Описание — дословный начальный фрагмент страницы, а не пересказ."""
    parts: list[str] = []
    size = 0
    for line in text.split("\n"):
        if not parts and (len(line) < 25 or line.strip() == title.strip()):
            continue  # пропускаем заголовок, хлебные крошки и даты в шапке
        parts.append(line)
        size += len(line)
        if size >= limit:
            break
    out = " ".join(parts)
    return out if len(out) <= limit else out[: out.rfind(" ", 0, limit)] + "…"


def by_rules(doc: Document, ref: date, today: date, munis: dict[str, str]) -> Extracted | None:
    text = f"{doc.title}\n{doc.text}"
    fmt = _format(text)
    dates = [d for d in _event_dates(text, ref) if (d.end or d.start) >= today]
    if fmt is None or not dates:
        return None
    when = dates[0]
    grades = _grades(text)
    place = find_municipality(text, munis)
    evidence = {"format": fmt[1], "date": sentence_with(text, when.quote)}
    if grades:
        evidence["grades"] = sentence_with(text, grades[2])
    if place:
        evidence["place"] = sentence_with(text, place[1])
    return Extracted(
        title=doc.title,
        description=excerpt(doc.text, doc.title),
        format=fmt[0],
        starts_on=when.start,
        ends_on=when.end,
        grade_min=grades[0] if grades else 1,
        grade_max=grades[1] if grades else 11,
        online=bool(_ONLINE.search(text)),
        municipality_id=place[0] if place else None,
        evidence=evidence,
    )


SYSTEM = (
    "Ты извлекаешь из страницы сайта анонс мероприятия для школьников. Отвечай только JSON. "
    "Ничего не придумывай: каждое значение должно следовать из текста, а в evidence — "
    "дословные цитаты из текста (копируй символы точно). Если это не анонс будущего "
    "мероприятия (новость о прошедшем, отчёт, приказ), верни is_event=false."
)
SCHEMA = (
    '{"is_event": true, "title": "краткое название", '
    '"format": "excursion|lecture|trial|club|project|olympiad|open_day|course|internship", '
    '"starts_on": "YYYY-MM-DD", "ends_on": "YYYY-MM-DD или null", '
    '"grade_min": 1-11 или null, "grade_max": 1-11 или null, "online": false, '
    '"evidence": {"date": "цитата с датой", "grades": "цитата с классами или возрастом или null", '
    '"place": "цитата с местом или null"}}'
)


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip().lower()


def _quote_ok(quote: Any, text: str) -> bool:
    return isinstance(quote, str) and len(quote) >= 4 and _norm(quote) in _norm(text)


def by_llm(
    db: Session | None, doc: Document, ref: date, today: date, munis: dict[str, str]
) -> Extracted | None:
    text = f"{doc.title}\n{doc.text}"[:6000]
    prompt = (
        f"Дата публикации страницы: {ref.isoformat()}. Сегодня {today.isoformat()}.\n"
        f"Формат ответа: {SCHEMA}\n\nТекст страницы:\n{text}"
    )
    result = complete_json(db, SYSTEM, prompt, max_tokens=500)
    if result is None or not result.data.get("is_event"):
        return None
    data = result.data
    ev = data.get("evidence") or {}
    if not _quote_ok(ev.get("date"), text):
        return None
    # дата из ответа должна совпасть с датой, которую наш парсер видит в цитате
    parsed = find_dates(ev["date"], ref)
    try:
        start = date.fromisoformat(str(data.get("starts_on")))
    except ValueError:
        return None
    if not any(f.start == start for f in parsed) or (parsed[0].end or start) < today:
        return None
    end = next((f.end for f in parsed if f.start == start), None)
    try:
        fmt = OpportunityFormat(str(data.get("format")))
    except ValueError:
        return None
    evidence = {"date": ev["date"]}
    grade_min, grade_max = 1, 11
    if _quote_ok(ev.get("grades"), text) and (g := _grades(ev["grades"])):
        grade_min, grade_max = g[0], g[1]
        evidence["grades"] = ev["grades"]
    place = None
    if _quote_ok(ev.get("place"), text):
        place = find_municipality(ev["place"], munis)
        evidence["place"] = ev["place"]
    title = str(data.get("title") or doc.title).strip()
    return Extracted(
        title=title if _norm(title) in _norm(text) else doc.title,
        description=excerpt(doc.text, doc.title),
        format=fmt,
        starts_on=start,
        ends_on=end,
        grade_min=grade_min,
        grade_max=grade_max,
        online=bool(data.get("online")) and bool(_ONLINE.search(text)),
        municipality_id=place[0] if place else None,
        evidence=evidence,
        method=f"llm:{result.model}",
    )


def extract(
    db: Session | None, doc: Document, ref: date, today: date, munis: dict[str, str]
) -> Extracted | None:
    return by_llm(db, doc, ref, today, munis) or by_rules(doc, ref, today, munis)
