"""Персональные маршруты по гипотезам."""

import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload
from sqlalchemy.orm.interfaces import LoaderOption

from app.api.deps import CurrentUser, DbSession, can_view, require_roles
from app.diagnostics.service import latest_diagnostic, student_context
from app.feedback.recalc import Scales, submit_feedback
from app.models.graph import EducationProgram, Opportunity, Organization
from app.models.journey import (
    Comment,
    Diagnostic,
    Hypothesis,
    HypothesisEvent,
    RouteChange,
    RouteChangeAction,
    RouteStep,
)
from app.models.user import Role, User
from app.planning.route import build_route
from app.schemas.routes import (
    ChangeOut,
    CommentOut,
    EventOut,
    FeedbackIn,
    FeedbackOut,
    FeedbackResult,
    RouteOut,
    RouteStepOut,
    StepStatusIn,
)

router = APIRouter(tags=["routes"])
student_only = Depends(require_roles(Role.STUDENT))


def route_options() -> list[LoaderOption]:
    steps = selectinload(Hypothesis.steps)
    return [
        selectinload(Hypothesis.profession),
        steps.selectinload(RouteStep.opportunity).selectinload(Opportunity.municipality),
        steps.selectinload(RouteStep.program).selectinload(EducationProgram.organization),
        steps.selectinload(RouteStep.organization).selectinload(Organization.municipality),
        steps.selectinload(RouteStep.feedback),
        selectinload(Hypothesis.comments).selectinload(Comment.author),
    ]


def as_route(hyp: Hypothesis) -> RouteOut:
    comments = [
        CommentOut(
            id=c.id,
            step_id=c.step_id,
            author=c.author.full_name if c.author else None,
            text=c.text,
            created_at=c.created_at,
        )
        for c in hyp.comments
    ]
    return RouteOut.model_validate({"hypothesis": hyp, "steps": hyp.steps, "comments": comments})


def accessible_hypothesis(db: Session, user: User, hypothesis_id: uuid.UUID) -> Hypothesis:
    hyp = db.scalar(
        select(Hypothesis).where(Hypothesis.id == hypothesis_id).options(*route_options())
    )
    if hyp is None:
        raise HTTPException(404, "Гипотеза не найдена")
    if not can_view(db, user, hyp.student_id):
        raise HTTPException(403, "Нет доступа к этой гипотезе")
    return hyp


@router.get("/routes/me", response_model=list[RouteOut], summary="Маршруты по всем гипотезам")
def my_routes(db: DbSession, user: User = student_only) -> list[RouteOut]:
    diag = latest_diagnostic(db, user.id)
    if diag is None:
        return []
    hyps = db.scalars(
        select(Hypothesis)
        .join(Diagnostic)
        .where(Diagnostic.id == diag.id)
        .order_by(Hypothesis.rank)
        .options(*route_options())
    )
    return [as_route(h) for h in hyps]


@router.get("/hypotheses/{hypothesis_id}/route", response_model=RouteOut)
def hypothesis_route(hypothesis_id: uuid.UUID, db: DbSession, user: CurrentUser) -> RouteOut:
    return as_route(accessible_hypothesis(db, user, hypothesis_id))


@router.post(
    "/hypotheses/{hypothesis_id}/route/rebuild",
    response_model=RouteOut,
    summary="Пересобрать маршрут по актуальным данным графа",
)
def rebuild_route(hypothesis_id: uuid.UUID, db: DbSession, user: CurrentUser) -> RouteOut:
    hyp = accessible_hypothesis(db, user, hypothesis_id)
    student = db.get(User, hyp.student_id)
    assert student is not None
    build_route(db, hyp, student_context(db, student))
    hyp.route_changes.append(
        RouteChange(
            actor_id=user.id,
            action=RouteChangeAction.REBUILD,
            summary="Маршрут пересобран по актуальным данным графа",
        )
    )
    db.commit()
    return as_route(accessible_hypothesis(db, user, hypothesis_id))


@router.patch("/route-steps/{step_id}", response_model=RouteStepOut)
def update_step_status(
    step_id: uuid.UUID, body: StepStatusIn, db: DbSession, user: User = student_only
) -> RouteStep:
    step = db.get(RouteStep, step_id)
    if step is None or step.hypothesis.student_id != user.id:
        raise HTTPException(404, "Шаг не найден")
    step.status = body.status
    db.commit()
    db.refresh(step)
    return step


@router.post(
    "/route-steps/{step_id}/feedback",
    response_model=FeedbackResult,
    status_code=201,
    summary="Отзыв после шага маршрута и пересчёт гипотез",
)
def leave_feedback(
    step_id: uuid.UUID, body: FeedbackIn, db: DbSession, user: User = student_only
) -> FeedbackResult:
    step = db.scalar(
        select(RouteStep)
        .where(RouteStep.id == step_id)
        .options(selectinload(RouteStep.opportunity), selectinload(RouteStep.feedback))
    )
    if step is None or step.hypothesis.student_id != user.id:
        raise HTTPException(404, "Шаг не найден")
    if step.feedback is not None:
        raise HTTPException(409, "Отзыв на этот шаг уже оставлен")
    scales = Scales(body.interest, body.competence, body.environment, body.future)
    feedback, events = submit_feedback(db, user, step, scales, body.comment)
    db.commit()
    names = {
        h.id: h.profession.name
        for h in db.scalars(
            select(Hypothesis)
            .where(Hypothesis.id.in_([e.hypothesis_id for e in events]))
            .options(selectinload(Hypothesis.profession))
        )
    }
    return FeedbackResult(
        feedback=FeedbackOut.model_validate(feedback),
        changes=[
            ChangeOut(**EventOut.model_validate(e).model_dump(), profession=names[e.hypothesis_id])
            for e in events
        ],
    )


@router.get("/hypotheses/{hypothesis_id}/events", response_model=list[EventOut])
def hypothesis_events(
    hypothesis_id: uuid.UUID, db: DbSession, user: CurrentUser
) -> list[HypothesisEvent]:
    return accessible_hypothesis(db, user, hypothesis_id).events
