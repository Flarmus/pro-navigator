"""Обратная связь после шага маршрута и пересчёт гипотез.

Отзыв — это свидетельство «за» или «против» гипотезы. Сила свидетельства складывается из
четырёх шкал (интерес, «получалось», обстановка, «вижу себя в профессии») и тональности
комментария. Вес зависит от формата: профпроба говорит о профессии больше, чем лекция.

Уверенность обновляется в логит-пространстве — так она не «залипает» у 0 и 1, а несколько
согласованных отзывов сдвигают её сильнее одного. Отзыв частично влияет и на соседние
гипотезы через общие навыки: если на пробе по электронике не понравилось паять, гипотеза
«мехатроника» тоже немного теряет. Каждое изменение записывается в журнал с причиной.
"""

import math
from dataclasses import asdict, dataclass

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ai.embeddings import Embedder, get_embedder
from app.ai.index import skill_text
from app.ai.nlp import extract_signals, sentiment
from app.diagnostics.hypotheses import _vec
from app.models.graph import Opportunity, OpportunityFormat, Skill, profession_skills
from app.models.journey import (
    EventKind,
    Feedback,
    Hypothesis,
    HypothesisEvent,
    HypothesisStatus,
    RouteStep,
    StepKind,
    StepStatus,
)
from app.models.user import User

SCALE_WEIGHTS = {"interest": 0.35, "future": 0.35, "competence": 0.2, "environment": 0.1}
TEXT_WEIGHT = 0.25
FORMAT_WEIGHT = {
    OpportunityFormat.TRIAL: 1.0,
    OpportunityFormat.INTERNSHIP: 1.0,
    OpportunityFormat.CLUB: 0.8,
    OpportunityFormat.COURSE: 0.8,
    OpportunityFormat.PROJECT: 0.8,
    OpportunityFormat.OLYMPIAD: 0.7,
    OpportunityFormat.TARGET_TRAINING: 0.7,
    OpportunityFormat.EXCURSION: 0.5,
    OpportunityFormat.LECTURE: 0.4,
    OpportunityFormat.OPEN_DAY: 0.4,
}
OTHER_STEP_WEIGHT = 0.6
LEARNING_RATE = 1.4  # шаг в логитах при максимальном свидетельстве и весе 1
SPILLOVER_RATE = 0.35  # доля влияния на соседние гипотезы
CONFIDENCE_BOUNDS = (0.05, 0.95)
SCALE_LABEL = {
    "interest": "интерес",
    "competence": "получалось",
    "environment": "обстановка",
    "future": "вижу себя в профессии",
}


def _quoted(title: str) -> str:
    """Не вкладываем кавычки в кавычки: «Профпроба «…»» читается плохо."""
    return title if "«" in title else f"«{title}»"


@dataclass
class Scales:
    interest: int
    competence: int
    environment: int
    future: int


def scale_evidence(scales: Scales) -> float:
    """Шкалы 1..5 → −1..1 (3 — нейтрально)."""
    return float(sum(w * (int(getattr(scales, k)) - 3) / 2 for k, w in SCALE_WEIGHTS.items()))


def combine_evidence(scales: Scales, text_sentiment: float, has_text: bool) -> float:
    e = scale_evidence(scales)
    if has_text and text_sentiment:
        e = (1 - TEXT_WEIGHT) * e + TEXT_WEIGHT * text_sentiment
    return max(-1.0, min(1.0, e))


def step_weight(step: RouteStep) -> float:
    if step.kind is StepKind.OPPORTUNITY and step.opportunity is not None:
        return FORMAT_WEIGHT[step.opportunity.format]
    return OTHER_STEP_WEIGHT


def update_confidence(confidence: float, delta_logit: float) -> float:
    lo, hi = CONFIDENCE_BOUNDS
    c = min(max(confidence, lo), hi)
    logit = math.log(c / (1 - c)) + delta_logit
    return round(min(max(1 / (1 + math.exp(-logit)), lo), hi), 3)


def status_for(
    confidence: float, direct_feedback: int, last_evidence: float | None
) -> HypothesisStatus:
    """Статус следует из уверенности, но «подтверждается» — только после личного опыта."""
    if confidence >= 0.7 and direct_feedback > 0:
        return HypothesisStatus.CONFIRMED
    if confidence <= 0.2:
        return HypothesisStatus.REJECTED
    # 0.3 — нижняя граница стартовой уверенности: ниже неё гипотеза опустилась из-за отзывов.
    if (last_evidence is not None and last_evidence <= -0.25) or confidence < 0.3:
        return HypothesisStatus.DOUBTFUL
    return HypothesisStatus.TESTING


def _direct_feedback_count(db: Session, hypothesis_id: object) -> int:
    return (
        db.scalar(
            select(func.count(Feedback.id))
            .join(RouteStep, Feedback.step_id == RouteStep.id)
            .where(RouteStep.hypothesis_id == hypothesis_id)
        )
        or 0
    )


def _apply(
    hyp: Hypothesis,
    new_confidence: float,
    new_status: HypothesisStatus,
    kind: EventKind,
    reason: str,
    actor: User | None,
) -> HypothesisEvent | None:
    if abs(new_confidence - hyp.confidence) < 0.005 and new_status is hyp.status:
        return None
    event = HypothesisEvent(
        hypothesis_id=hyp.id,
        kind=kind,
        actor_id=actor.id if actor else None,
        confidence_before=hyp.confidence,
        confidence_after=new_confidence,
        status_before=hyp.status,
        status_after=new_status,
        reason=reason,
    )
    hyp.confidence = new_confidence
    hyp.status = new_status
    hyp.events.append(event)
    return event


def _skill_signals(db: Session, text: str, embedder: Embedder) -> list[dict[str, object]]:
    skills = list(db.scalars(select(Skill)))
    targets = [
        (s.id, s.name, _vec(s.embedding) or embedder.embed([skill_text(s)])[0]) for s in skills
    ]
    threshold = 0.45 if embedder.name == "fastembed" else 0.2
    return [asdict(s) for s in extract_signals(text, targets, embedder, threshold=threshold)]


def submit_feedback(
    db: Session,
    student: User,
    step: RouteStep,
    scales: Scales,
    comment: str | None,
    embedder: Embedder | None = None,
) -> tuple[Feedback, list[HypothesisEvent]]:
    embedder = embedder or get_embedder()
    text = (comment or "").strip()
    tone = sentiment(text) if text else 0.0
    signals = _skill_signals(db, text, embedder) if text else []
    evidence = combine_evidence(scales, tone, bool(text))
    weight = step_weight(step)

    feedback = Feedback(
        step_id=step.id,
        student_id=student.id,
        interest=scales.interest,
        competence=scales.competence,
        environment=scales.environment,
        future=scales.future,
        comment=text or None,
        sentiment=round(tone, 3),
        signals=signals,
        evidence=round(evidence, 3),
    )
    db.add(feedback)
    step.status = StepStatus.DONE
    db.flush()

    events: list[HypothesisEvent] = []
    hyp = step.hypothesis
    scales_text = ", ".join(f"{SCALE_LABEL[k]} {getattr(scales, k)}/5" for k in SCALE_WEIGHTS)
    confidence = update_confidence(hyp.confidence, LEARNING_RATE * weight * evidence)
    status = status_for(confidence, _direct_feedback_count(db, hyp.id), evidence)
    if event := _apply(
        hyp,
        confidence,
        status,
        EventKind.FEEDBACK,
        f"Отзыв после шага {_quoted(step.title)} — {scales_text}",
        student,
    ):
        events.append(event)

    # Соседние гипотезы той же диагностики: влияние через навыки шага и навыки из комментария.
    step_skills: dict[str, float] = {}
    if step.opportunity is not None:
        opp = db.get(Opportunity, step.opportunity.id)
        assert opp is not None
        step_skills = {s.id: evidence for s in opp.skills}
    for sig in signals:
        sid = str(sig["target_id"])
        step_skills[sid] = step_skills.get(sid, 0.0) + float(sig["polarity"])  # type: ignore[arg-type]
    if not step_skills:
        return feedback, events

    siblings = db.scalars(
        select(Hypothesis).where(
            Hypothesis.diagnostic_id == hyp.diagnostic_id, Hypothesis.id != hyp.id
        )
    ).all()
    names = dict(db.execute(select(Skill.id, Skill.name).where(Skill.id.in_(step_skills))).all())
    # Веса навыков всех соседних профессий — одним запросом, а не по запросу на гипотезу.
    weights_by_prof: dict[str, dict[str, float]] = {}
    for pid, sid, w in db.execute(
        select(
            profession_skills.c.profession_id,
            profession_skills.c.skill_id,
            profession_skills.c.weight,
        ).where(profession_skills.c.profession_id.in_({h.profession_id for h in siblings}))
    ):
        weights_by_prof.setdefault(pid, {})[sid] = w
    for other in siblings:
        weights = weights_by_prof.get(other.profession_id, {})
        shared = {sid: v for sid, v in step_skills.items() if sid in weights}
        if not shared:
            continue
        total = sum(weights.values()) or 1.0
        push = sum(max(-1.0, min(1.0, v)) * weights[sid] for sid, v in shared.items()) / total
        delta = SPILLOVER_RATE * LEARNING_RATE * weight * push
        if abs(delta) < 0.02:
            continue
        confidence = update_confidence(other.confidence, delta)
        status = status_for(confidence, _direct_feedback_count(db, other.id), None)
        skills_text = ", ".join(sorted(names.get(s, s).lower() for s in shared))
        reason = f"Общие навыки с шагом {_quoted(step.title)}: {skills_text}"
        if event := _apply(other, confidence, status, EventKind.SPILLOVER, reason, student):
            events.append(event)
    db.flush()
    return feedback, events
