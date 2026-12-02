from dataclasses import asdict
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.diagnostics.explain import explain
from app.diagnostics.hypotheses import StudentProfile, build_hypotheses
from app.diagnostics.questionnaire import score_answers
from app.models.graph import Municipality, Skill
from app.models.journey import (
    Diagnostic,
    DiagnosticSource,
    EventKind,
    Hypothesis,
    HypothesisEvent,
    HypothesisStatus,
)
from app.models.user import User
from app.planning.route import StudentContext, build_route
from app.schemas.diagnostics import DiagnosticIn


def municipality_id(db: Session, name: str | None) -> str | None:
    if not name:
        return None
    return db.scalar(select(Municipality.id).where(Municipality.name == name))


def student_context(db: Session, student: User) -> StudentContext:
    mid = municipality_id(db, student.municipality)
    home = db.get(Municipality, mid) if mid else None
    return StudentContext(grade=student.grade, home=home, today=date.today())


def create_diagnostic(db: Session, student: User, body: DiagnosticIn) -> Diagnostic:
    riasec, klimov, source = body.riasec, body.klimov, body.source
    if body.answers:
        riasec, klimov = score_answers(body.answers)
        source = DiagnosticSource.QUESTIONNAIRE
    known_subjects = set(db.scalars(select(Skill.id).where(Skill.id.in_(body.strong_subjects))))
    unknown = set(body.strong_subjects) - known_subjects
    if unknown:
        raise ValueError(f"Неизвестные предметы: {', '.join(sorted(unknown))}")

    profile = StudentProfile(
        riasec=riasec,
        klimov=klimov,
        strong_subjects=body.strong_subjects,
        interests_text=body.interests_text,
        municipality=municipality_id(db, student.municipality),
        grade=student.grade,
    )
    drafts = build_hypotheses(db, profile)
    explanations = explain(db, profile, drafts)

    # Один и тот же сигнал может относиться к нескольким гипотезам — храним его один раз.
    signals: dict[tuple[str, str], dict[str, object]] = {}
    for d in drafts:
        for sig in d.signals:
            signals.setdefault((sig.phrase, sig.target_id), asdict(sig))

    diag = Diagnostic(
        student_id=student.id,
        source=source,
        riasec=riasec,
        klimov=klimov,
        strong_subjects=body.strong_subjects,
        interests_text=body.interests_text,
        signals=list(signals.values()),
        raw=body.model_dump(mode="json"),
    )
    db.add(diag)
    db.flush()
    ctx = student_context(db, student)
    for d, (text, src) in zip(drafts, explanations, strict=True):
        hyp = Hypothesis(
            diagnostic_id=diag.id,
            student_id=student.id,
            profession_id=d.profession.id,
            rank=d.rank,
            score=d.score,
            components=d.components,
            confidence=d.confidence,
            explanation=text,
            explanation_source=src,
        )
        hyp.events.append(
            HypothesisEvent(
                kind=EventKind.CREATED,
                confidence_before=d.confidence,
                confidence_after=d.confidence,
                status_before=HypothesisStatus.TESTING,
                status_after=HypothesisStatus.TESTING,
                reason=f"Гипотеза сформирована по диагностике, место в списке: {d.rank}",
            )
        )
        db.add(hyp)
        db.flush()
        build_route(db, hyp, ctx)
    db.refresh(diag)
    return diag


def latest_diagnostic(db: Session, student_id: object) -> Diagnostic | None:
    return db.scalar(
        select(Diagnostic)
        .where(Diagnostic.student_id == student_id)
        .order_by(Diagnostic.created_at.desc())
        .limit(1)
        .options(selectinload(Diagnostic.hypotheses).selectinload(Hypothesis.profession))
    )
