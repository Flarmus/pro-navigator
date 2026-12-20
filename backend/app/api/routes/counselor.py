"""Кабинет профориентолога: ученики, их гипотезы и маршруты, правки и комментарии."""

import uuid
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import DbSession, can_view, require_roles
from app.api.routes.admin import unique_class_code
from app.api.routes.routes import accessible_hypothesis, as_route, route_options
from app.core import audit
from app.diagnostics.service import latest_diagnostic
from app.models.journey import (
    Comment,
    Diagnostic,
    Hypothesis,
    HypothesisStatus,
    RouteChange,
    RouteStep,
    StepStatus,
)
from app.models.user import Role, User
from app.planning import editor
from app.schemas.auth import ClassCodeOut
from app.schemas.counselor import (
    CommentIn,
    HypothesisSummary,
    JournalEntry,
    MoveIn,
    StatusIn,
    StepCreateIn,
    StepEditIn,
    StudentDetail,
    StudentProfileOut,
    StudentSummary,
)
from app.schemas.diagnostics import DiagnosticOut
from app.schemas.routes import CommentOut, EventOut, RouteOut, RouteStepOut

router = APIRouter(prefix="/counselor", tags=["counselor"])
Staff = Depends(require_roles(Role.COUNSELOR, Role.ADMIN))

INACTIVE_AFTER = timedelta(days=14)


def _students(db: Session, user: User) -> list[User]:
    q = select(User).where(User.role == Role.STUDENT).order_by(User.full_name)
    if user.role is Role.COUNSELOR:
        q = q.where(User.counselor_id == user.id)
    return list(db.scalars(q))


def _student(db: Session, user: User, student_id: uuid.UUID) -> User:
    student = db.get(User, student_id)
    if student is None or student.role is not Role.STUDENT or not can_view(db, user, student.id):
        raise HTTPException(404, "Ученик не найден")
    return student


def _hypotheses(db: Session, diag: Diagnostic | None) -> list[Hypothesis]:
    if diag is None:
        return []
    return list(
        db.scalars(
            select(Hypothesis)
            .where(Hypothesis.diagnostic_id == diag.id)
            .order_by(Hypothesis.rank)
            .options(*route_options())
        )
    )


def _flags(
    diag: Diagnostic | None, hyps: list[Hypothesis], last: datetime | None, now: datetime
) -> list[str]:
    if diag is None:
        return ["Нет диагностики"]
    flags: list[str] = []
    if last is not None and now - last > INACTIVE_AFTER:
        flags.append(f"Нет активности {(now - last).days} дн.")
    if hyps and all(
        h.status in (HypothesisStatus.REJECTED, HypothesisStatus.DOUBTFUL) for h in hyps
    ):
        flags.append("Все гипотезы под сомнением")
    elif any(h.status is HypothesisStatus.REJECTED for h in hyps):
        flags.append("Есть отклонённая гипотеза")
    feedbacks = [s.feedback for h in hyps for s in h.steps if s.feedback is not None]
    if any(f.evidence <= -0.25 for f in feedbacks):
        flags.append("Негативный отзыв после пробы")
    if not feedbacks:
        flags.append("Ещё не было проб")
    return flags


@router.get("/class-code", response_model=ClassCodeOut)
def class_code(db: DbSession, user: User = Depends(require_roles(Role.COUNSELOR))) -> ClassCodeOut:
    """Код, по которому школьники при регистрации попадают в список этого профориентолога."""
    if user.class_code is None:
        user.class_code = unique_class_code(db)
        db.commit()
    return ClassCodeOut(code=user.class_code)


@router.get("/students", response_model=list[StudentSummary])
def students(db: DbSession, user: User = Staff) -> list[StudentSummary]:
    audit.record("student.list", user)
    now = datetime.now(UTC)
    result = []
    for st in _students(db, user):
        diag = latest_diagnostic(db, st.id)
        hyps = _hypotheses(db, diag)
        steps = [s for h in hyps for s in h.steps]
        feedbacks = [s.feedback for s in steps if s.feedback is not None]
        moments = [diag.created_at] if diag else []
        moments += [f.created_at for f in feedbacks] + [s.updated_at for s in steps]
        last = max(moments, default=None)
        result.append(
            StudentSummary(
                id=st.id,
                full_name=st.full_name,
                grade=st.grade,
                school=st.school,
                municipality=st.municipality,
                diagnostic_at=diag.created_at if diag else None,
                last_activity=last,
                hypotheses=[
                    HypothesisSummary(
                        id=h.id,
                        rank=h.rank,
                        profession=h.profession.name,
                        confidence=h.confidence,
                        status=h.status,
                    )
                    for h in hyps
                ],
                steps_done=sum(s.status is StepStatus.DONE for s in steps),
                steps_total=sum(s.status is not StepStatus.SKIPPED for s in steps),
                feedback_count=len(feedbacks),
                flags=_flags(diag, hyps, last, now),
            )
        )
    # Сначала те, кому нужно внимание
    return sorted(result, key=lambda s: (-len(s.flags), s.full_name))


def _journal(db: Session, hyps: list[Hypothesis]) -> list[JournalEntry]:
    names = {h.id: h.profession.name for h in hyps}
    ids = list(names)
    if not ids:
        return []
    actors = {u.id: u.full_name for u in db.scalars(select(User))}
    entries: list[JournalEntry] = []
    for h in hyps:
        for e in h.events:
            entries.append(
                JournalEntry(
                    at=e.created_at,
                    hypothesis_id=h.id,
                    profession=names[h.id],
                    kind="event",
                    text=e.reason,
                    actor=actors.get(e.actor_id) if e.actor_id else None,
                    event=EventOut.model_validate(e),
                )
            )
    for c in db.scalars(select(RouteChange).where(RouteChange.hypothesis_id.in_(ids))):
        entries.append(
            JournalEntry(
                at=c.created_at,
                hypothesis_id=c.hypothesis_id,
                profession=names[c.hypothesis_id],
                kind="route",
                text=c.summary,
                actor=actors.get(c.actor_id) if c.actor_id else None,
            )
        )
    for m in db.scalars(select(Comment).where(Comment.hypothesis_id.in_(ids))):
        entries.append(
            JournalEntry(
                at=m.created_at,
                hypothesis_id=m.hypothesis_id,
                profession=names[m.hypothesis_id],
                kind="comment",
                text=m.text,
                actor=actors.get(m.author_id) if m.author_id else None,
            )
        )
    return sorted(entries, key=lambda e: e.at, reverse=True)


@router.get("/students/{student_id}", response_model=StudentDetail)
def student_detail(student_id: uuid.UUID, db: DbSession, user: User = Staff) -> StudentDetail:
    student = _student(db, user, student_id)
    diag = latest_diagnostic(db, student.id)
    hyps = _hypotheses(db, diag)
    for h in hyps:
        db.refresh(h, ["events"])
    return StudentDetail(
        student=StudentProfileOut.model_validate(student),
        diagnostic=DiagnosticOut.model_validate(diag) if diag else None,
        routes=[as_route(h) for h in hyps],
        journal=_journal(db, hyps),
    )


def _staff_hypothesis(db: Session, user: User, hypothesis_id: uuid.UUID) -> Hypothesis:
    return accessible_hypothesis(db, user, hypothesis_id)


def _staff_step(db: Session, user: User, step_id: uuid.UUID) -> RouteStep:
    step = db.scalar(
        select(RouteStep)
        .where(RouteStep.id == step_id)
        .options(selectinload(RouteStep.feedback), selectinload(RouteStep.hypothesis))
    )
    if step is None or not can_view(db, user, step.hypothesis.student_id):
        raise HTTPException(404, "Шаг не найден")
    return step


def _route(db: Session, user: User, hypothesis_id: uuid.UUID) -> RouteOut:
    db.expire_all()
    return as_route(accessible_hypothesis(db, user, hypothesis_id))


@router.post("/hypotheses/{hypothesis_id}/steps", response_model=RouteOut, status_code=201)
def add_step(
    hypothesis_id: uuid.UUID, body: StepCreateIn, db: DbSession, user: User = Staff
) -> RouteOut:
    hyp = _staff_hypothesis(db, user, hypothesis_id)
    try:
        editor.add_step(db, user, hyp, body.stage, body.title, body.note, body.opportunity_id)
    except editor.EditError as exc:
        raise HTTPException(422, str(exc)) from exc
    db.commit()
    return _route(db, user, hypothesis_id)


@router.patch("/steps/{step_id}", response_model=RouteStepOut)
def edit_step(step_id: uuid.UUID, body: StepEditIn, db: DbSession, user: User = Staff) -> RouteStep:
    step = _staff_step(db, user, step_id)
    try:
        editor.edit_step(user, step, body.title, body.note, body.stage)
    except editor.EditError as exc:
        raise HTTPException(422, str(exc)) from exc
    db.commit()
    db.refresh(step)
    return step


@router.delete("/steps/{step_id}", status_code=204)
def remove_step(step_id: uuid.UUID, db: DbSession, user: User = Staff) -> Response:
    step = _staff_step(db, user, step_id)
    try:
        editor.remove_step(db, user, step)
    except editor.EditError as exc:
        raise HTTPException(409, str(exc)) from exc
    db.commit()
    return Response(status_code=204)


@router.post("/steps/{step_id}/move", response_model=RouteOut)
def move_step(step_id: uuid.UUID, body: MoveIn, db: DbSession, user: User = Staff) -> RouteOut:
    step = _staff_step(db, user, step_id)
    editor.move_step(user, step, -1 if body.direction == "up" else 1)
    db.commit()
    return _route(db, user, step.hypothesis_id)


@router.patch("/hypotheses/{hypothesis_id}/status", response_model=EventOut | None)
def set_status(
    hypothesis_id: uuid.UUID, body: StatusIn, db: DbSession, user: User = Staff
) -> EventOut | None:
    hyp = _staff_hypothesis(db, user, hypothesis_id)
    event = editor.set_status(user, hyp, body.status, body.comment)
    db.commit()
    return EventOut.model_validate(event) if event else None


@router.post("/hypotheses/{hypothesis_id}/comments", response_model=CommentOut, status_code=201)
def comment(
    hypothesis_id: uuid.UUID, body: CommentIn, db: DbSession, user: User = Staff
) -> CommentOut:
    hyp = _staff_hypothesis(db, user, hypothesis_id)
    step = _staff_step(db, user, body.step_id) if body.step_id else None
    try:
        c = editor.add_comment(user, hyp, body.text, step)
    except editor.EditError as exc:
        raise HTTPException(422, str(exc)) from exc
    db.commit()
    return CommentOut(
        id=c.id, step_id=c.step_id, author=user.full_name, text=c.text, created_at=c.created_at
    )
