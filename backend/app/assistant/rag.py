"""Ассистент «Спроси про профессию»: RAG поверх графа возможностей.

1. Retrieval: вопрос переводится в эмбеддинг, pgvector находит ближайшие профессии
   и возможности; к профессиям добавляются программы обучения из графа.
   Возможности рядом с учеником (или онлайн) поднимаются выше.
2. Generation: LLM отвечает только по найденному контексту и ссылается на источники [n].
   Ссылки проверяются: несуществующие номера удаляются, ответ без опоры на контекст
   отклоняется. Без LLM ответ собирается шаблоном из тех же источников.
"""

import re
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from sqlalchemy import ColumnElement, func, literal_column, select
from sqlalchemy.orm import Session, selectinload
from sqlalchemy.sql import ColumnExpressionArgument

from app.ai.embeddings import Embedder, get_embedder
from app.ai.llm import complete_json
from app.models.graph import (
    EducationProgram,
    Opportunity,
    Profession,
    PublicationStatus,
    opportunity_professions,
    program_professions,
)
from app.planning.route import FORMAT_LABEL, human_date

SYSTEM_PROMPT = """Ты — помощник по профориентации для школьников Свердловской области.
Отвечай по-русски, на «ты», коротко (3–6 предложений), дружелюбно и конкретно.
Используй ТОЛЬКО факты из пронумерованного контекста. Не придумывай организации, даты, зарплаты.
После каждого факта ставь ссылку на источник в квадратных скобках, например [2].
Если в контексте нет ответа, честно скажи об этом и предложи спросить профориентолога.
Верни строго JSON: {"answer": str}"""

PROFESSIONS_K = 3
OPPORTUNITIES_K = 4
PROGRAMS_PER_PROFESSION = 2
_REF = re.compile(r"\[(\d+)\]")
_WORD = re.compile(r"[а-яёa-z]{3,}")
RRF_K = 60  # константа Reciprocal Rank Fusion
POOL = 20  # сколько кандидатов берём из каждого поиска
NEAR_BONUS = 1 / (RRF_K + 3)  # событие рядом с домом поднимается примерно на 2–3 позиции


RELATIVE_CUT = 0.7
# Слова-намерения («где учиться», «сколько платят») не несут темы и в лексический поиск не идут.
INTENT_WORDS = frozenset(
    [
        "где",
        "как",
        "что",
        "кто",
        "сколько",
        "какие",
        "какой",
        "какая",
        "каким",
        "зачем",
        "можно",
        "нужно",
        "надо",
        "хочу",
        "хотел",
        "хотела",
        "стать",
        "работать",
        "работа",
        "учиться",
        "поступить",
        "поступать",
        "попробовать",
        "узнать",
        "найти",
        "себя",
        "мне",
        "меня",
        "зарабатывает",
        "зарабатывают",
        "зарплата",
        "платят",
        "профессия",
        "профессии",
        "профессию",
        "такое",
        "такой",
        "есть",
        "рядом",
        "городе",
        "области",
        "свердловской",
        "екатеринбурге",
        "екатеринбург",
        "после",
        "класс",
        "класса",
        "классе",
        "классов",
        "школы",
        "школе",
    ]
)


def ts_query(question: str) -> str | None:
    """Полнотекстовый запрос «слово1 | слово2 | …» (стемминг и стоп-слова — на стороне Postgres)."""
    words = [w for w in _WORD.findall(question.lower().replace("ё", "е")) if w not in INTENT_WORDS]
    return " | ".join(dict.fromkeys(words)) or None


def _doc(
    title: ColumnExpressionArgument[str], body: ColumnExpressionArgument[str]
) -> ColumnElement[Any]:
    """Документ для полнотекстового поиска: заголовок весит больше описания."""
    return func.setweight(func.to_tsvector("russian", title), literal_column("'A'")).op("||")(
        func.setweight(func.to_tsvector("russian", body), literal_column("'B'"))
    )


def hybrid_rank(
    db: Session,
    model: type[Profession] | type[Opportunity],
    doc: ColumnElement[Any],
    vec: list[float],
    query: str | None,
    where: list[ColumnElement[bool]],
    min_similarity: float,
) -> dict[str, float]:
    """Гибридный поиск: векторный (pgvector) + полнотекстовый (Postgres FTS), слияние через RRF.

    Векторный поиск ловит смысл и перефразирования, полнотекстовый — точные термины
    («медсестра», «ЧПУ»). Reciprocal Rank Fusion не требует калибровки оценок двух поисков.
    """
    dist = model.embedding.cosine_distance(vec)
    vector_hits = [
        (item, 1 - float(d))
        for item, d in db.execute(select(model.id, dist).where(*where).order_by(dist).limit(POOL))
    ]
    # Векторный кандидат без лексического совпадения должен быть достаточно близок к вопросу:
    # иначе на вопрос «не про граф» ассистент вернёт случайные профессии.
    top = vector_hits[0][1] if vector_hits else 0.0
    rankings = [
        [item for item, sim in vector_hits if sim >= max(min_similarity, RELATIVE_CUT * top)]
    ]
    if query:
        tsq = func.to_tsquery("russian", query)
        rankings.append(
            list(
                db.scalars(
                    select(model.id)
                    .where(*where, doc.op("@@")(tsq))
                    .order_by(func.ts_rank(doc, tsq).desc())
                    .limit(POOL)
                )
            )
        )
    scores: dict[str, float] = {}
    for ranking in rankings:
        for rank, item in enumerate(ranking, 1):
            scores[item] = scores.get(item, 0.0) + 1 / (RRF_K + rank)
    return scores


@dataclass
class Source:
    kind: str  # profession | opportunity | program
    id: str
    title: str
    subtitle: str
    context: str  # текст, который видит LLM


@dataclass
class Answer:
    answer: str
    sources: list[Source]
    origin: str  # имя модели или "template"
    cited: list[int] = field(default_factory=list)


def _salary(p: Profession) -> str:
    if p.salary_from and p.salary_to:
        return f"зарплата в регионе от {p.salary_from:,} до {p.salary_to:,} ₽".replace(",", " ")
    return ""


def retrieve(
    db: Session,
    question: str,
    embedder: Embedder | None = None,
    municipality_id: str | None = None,
    profession_id: str | None = None,
    today: date | None = None,
) -> list[Source]:
    embedder = embedder or get_embedder()
    today = today or date.today()
    vec = embedder.embed([question])[0]
    query = ts_query(question)
    # Порог зависит от модели: у хеширующего эмбеддера косинусы в целом ниже.
    min_sim = 0.4 if embedder.name == "fastembed" else 0.2

    prof_scores = hybrid_rank(
        db,
        Profession,
        _doc(Profession.name, Profession.sector + " " + Profession.description),
        vec,
        query,
        [Profession.embedding.is_not(None)],
        min_sim,
    )
    prof_ids = sorted(prof_scores, key=lambda i: -prof_scores[i])
    if profession_id and db.get(Profession, profession_id) is not None:
        prof_ids = [profession_id, *[p for p in prof_ids if p != profession_id]]
    prof_ids = prof_ids[:PROFESSIONS_K]
    by_id = {p.id: p for p in db.scalars(select(Profession).where(Profession.id.in_(prof_ids)))}
    professions = [by_id[i] for i in prof_ids]

    live = [
        Opportunity.status == PublicationStatus.PUBLISHED,
        Opportunity.valid_until >= today,
    ]
    opp_scores = hybrid_rank(
        db,
        Opportunity,
        _doc(Opportunity.title, Opportunity.description),
        vec,
        query,
        [Opportunity.embedding.is_not(None), *live],
        min_sim + 0.1,  # у событий описания короче — требуем более уверенного совпадения
    )
    # Расширение по рёбрам графа: события найденных профессий получают бонус по рангу профессии.
    for rank, pid in enumerate(prof_ids, 1):
        linked = db.scalars(
            select(Opportunity.id)
            .join(opportunity_professions)
            .where(opportunity_professions.c.profession_id == pid, *live)
        )
        for oid in linked:
            opp_scores[oid] = opp_scores.get(oid, 0.0) + 1 / (RRF_K + rank)
    opps = {
        o.id: o
        for o in db.scalars(
            select(Opportunity)
            .where(Opportunity.id.in_(opp_scores))
            .options(selectinload(Opportunity.organization), selectinload(Opportunity.municipality))
        )
    }

    def boosted(oid: str) -> float:
        opp = opps[oid]
        near = opp.online or municipality_id in (None, opp.municipality_id)
        return opp_scores[oid] + (NEAR_BONUS if near else 0.0)

    opportunities = [opps[i] for i in sorted(opps, key=boosted, reverse=True)[:OPPORTUNITIES_K]]

    sources: list[Source] = []
    for p in professions:
        sources.append(
            Source(
                "profession",
                p.id,
                p.name,
                p.sector,
                f"Профессия «{p.name}» ({p.sector}). {p.description} "
                f"Востребованность в регионе: {round(p.demand * 100)} из 100. {_salary(p)}",
            )
        )
    for p in professions[:2]:
        programs = db.scalars(
            select(EducationProgram)
            .join(program_professions)
            .where(program_professions.c.profession_id == p.id)
            .options(selectinload(EducationProgram.organization))
            .limit(PROGRAMS_PER_PROFESSION)
        )
        for prog in programs:
            after = "после 9 класса" if prog.after_grade == 9 else "после 11 класса"
            sources.append(
                Source(
                    "program",
                    prog.id,
                    f"{prog.code} {prog.name}",
                    prog.organization.short_name,
                    f"Обучение на «{p.name}»: программа {prog.code} «{prog.name}» "
                    f"в {prog.organization.name}, поступление {after}.",
                )
            )
    for o in opportunities:
        where = "онлайн" if o.online else o.municipality.name
        when = f", {human_date(o.starts_on)}" if o.starts_on else ""
        sources.append(
            Source(
                "opportunity",
                o.id,
                o.title,
                f"{FORMAT_LABEL[o.format]} · {o.organization.short_name} · {where}{when}",
                f"{FORMAT_LABEL[o.format]} «{o.title}»: {o.description} "
                f"Организатор: {o.organization.name}, {where}{when}, {o.grade_min}–{o.grade_max} класс.",
            )
        )
    return sources


def _context(sources: list[Source]) -> str:
    return "\n".join(f"[{i}] {s.context}" for i, s in enumerate(sources, 1))


def validate_answer(text: object, n_sources: int) -> tuple[str, list[int]] | None:
    """Ответ модели принимается, только если он опирается хотя бы на один реальный источник."""
    if not isinstance(text, str) or len(text.strip()) < 20:
        return None
    cited = sorted({int(m) for m in _REF.findall(text) if 1 <= int(m) <= n_sources})
    if not cited:
        return None
    clean = _REF.sub(lambda m: m.group(0) if 1 <= int(m.group(1)) <= n_sources else "", text)
    return clean.strip(), cited


def template_answer(sources: list[Source]) -> tuple[str, list[int]]:
    profs = [(i, s) for i, s in enumerate(sources, 1) if s.kind == "profession"]
    opps = [(i, s) for i, s in enumerate(sources, 1) if s.kind == "opportunity"]
    progs = [(i, s) for i, s in enumerate(sources, 1) if s.kind == "program"]
    parts: list[str] = []
    cited: list[int] = []
    if profs:
        i, top = profs[0]
        parts.append(f"Ближе всего к вопросу профессия «{top.title}» [{i}].")
        cited.append(i)
        if len(profs) > 1:
            others = ", ".join(f"«{s.title}» [{j}]" for j, s in profs[1:])
            parts.append(f"Посмотри также: {others}.")
            cited.extend(j for j, _ in profs[1:])
    if progs:
        i, prog = progs[0]
        parts.append(f"Где учиться: {prog.title}, {prog.subtitle} [{i}].")
        cited.append(i)
    if opps:
        listed = "; ".join(f"{s.title} ({s.subtitle}) [{j}]" for j, s in opps[:3])
        parts.append(f"Что можно попробовать: {listed}.")
        cited.extend(j for j, _ in opps[:3])
    if not parts:
        return (
            "В графе возможностей не нашлось ничего по этому вопросу. Спроси профориентолога.",
            [],
        )
    return " ".join(parts), sorted(cited)


def answer_question(
    db: Session,
    question: str,
    municipality_id: str | None = None,
    profession_id: str | None = None,
    embedder: Embedder | None = None,
) -> Answer:
    sources = retrieve(db, question, embedder, municipality_id, profession_id)
    result = complete_json(
        db, SYSTEM_PROMPT, f"Контекст:\n{_context(sources)}\n\nВопрос школьника: {question}"
    )
    if result is not None and (valid := validate_answer(result.data.get("answer"), len(sources))):
        text, cited = valid
        return Answer(text, sources, result.model, cited)
    text, cited = template_answer(sources)
    return Answer(text, sources, "template", cited)
