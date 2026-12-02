import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.api.deps import CurrentUser, DbSession, require_roles
from app.diagnostics.questionnaire import QUESTIONS
from app.diagnostics.service import create_diagnostic, latest_diagnostic
from app.models.graph import Skill
from app.models.journey import Diagnostic, Hypothesis
from app.models.user import Role, User
from app.schemas.diagnostics import (
    DiagnosticIn,
    DiagnosticOut,
    HypothesisOut,
    QuestionOut,
    SubjectOut,
)

router = APIRouter(tags=["diagnostics"])
student_only = Depends(require_roles(Role.STUDENT))


@router.get("/diagnostics/questionnaire", response_model=list[QuestionOut])
def questionnaire() -> list[QuestionOut]:
    return [QuestionOut(id=q.id, text=q.text) for q in QUESTIONS]


@router.get("/diagnostics/subjects", response_model=list[SubjectOut])
def subjects(db: DbSession) -> list[Skill]:
    """Школьные предметы, которые можно отметить как сильные."""
    return list(db.scalars(select(Skill).where(Skill.category == "subject").order_by(Skill.name)))


@router.post(
    "/diagnostics",
    response_model=DiagnosticOut,
    status_code=status.HTTP_201_CREATED,
    summary="Принять результаты диагностики и сформировать 3–5 гипотез",
)
def submit_diagnostic(body: DiagnosticIn, db: DbSession, user: User = student_only) -> Diagnostic:
    try:
        diag = create_diagnostic(db, user, body)
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    db.commit()
    result = latest_diagnostic(db, user.id)
    assert result is not None and result.id == diag.id
    return result


@router.get("/diagnostics/me", response_model=DiagnosticOut | None)
def my_diagnostic(db: DbSession, user: User = student_only) -> Diagnostic | None:
    return latest_diagnostic(db, user.id)


@router.get("/hypotheses/{hypothesis_id}", response_model=HypothesisOut)
def hypothesis(hypothesis_id: uuid.UUID, db: DbSession, user: CurrentUser) -> Hypothesis:
    hyp = db.scalar(
        select(Hypothesis)
        .where(Hypothesis.id == hypothesis_id)
        .options(selectinload(Hypothesis.profession))
    )
    if hyp is None:
        raise HTTPException(404, "Гипотеза не найдена")
    owner = db.get(User, hyp.student_id)
    allowed = user.id == hyp.student_id or (
        user.role is Role.COUNSELOR and owner is not None and owner.counselor_id == user.id
    )
    if not allowed and user.role is not Role.ADMIN:
        raise HTTPException(403, "Нет доступа к этой гипотезе")
    return hyp
