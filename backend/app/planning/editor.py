"""Правки маршрута профориентологом. Каждая правка пишется в журнал (RouteChange / HypothesisEvent)."""

from sqlalchemy.orm import Session

from app.models.graph import Opportunity, PublicationStatus, Stage
from app.models.journey import (
    Comment,
    EventKind,
    Hypothesis,
    HypothesisEvent,
    HypothesisStatus,
    RouteChange,
    RouteChangeAction,
    RouteStep,
    StepKind,
    StepOrigin,
)
from app.models.user import User
from app.planning.route import STAGE_ORDER

STAGE_NAME = {
    Stage.DISCOVER: "Узнать",
    Stage.TRY: "Попробовать",
    Stage.DEEPEN: "Углубиться",
    Stage.CHOOSE: "Выбрать обучение",
    Stage.EMPLOYER: "Работодатель",
}
STATUS_NAME = {
    HypothesisStatus.TESTING: "проверяем",
    HypothesisStatus.CONFIRMED: "подтверждается",
    HypothesisStatus.DOUBTFUL: "есть сомнения",
    HypothesisStatus.REJECTED: "не подошла",
}


class EditError(ValueError):
    """Правка невозможна (например, удаление шага с отзывом)."""


def _renumber(hyp: Hypothesis) -> None:
    ordered = sorted(hyp.steps, key=lambda s: (STAGE_ORDER.index(s.stage), s.position))
    for i, step in enumerate(ordered):
        step.position = i
    hyp.steps = ordered


def _log(hyp: Hypothesis, actor: User, action: RouteChangeAction, summary: str) -> None:
    hyp.route_changes.append(RouteChange(actor_id=actor.id, action=action, summary=summary))


def add_step(
    db: Session,
    actor: User,
    hyp: Hypothesis,
    stage: Stage,
    title: str | None,
    note: str | None,
    opportunity_id: str | None,
) -> RouteStep:
    if opportunity_id:
        opp = db.get(Opportunity, opportunity_id)
        if opp is None or opp.status is not PublicationStatus.PUBLISHED:
            raise EditError("Возможность не найдена или не опубликована")
        if opp.stage is not stage:
            raise EditError(f"Эта возможность относится к стадии «{STAGE_NAME[opp.stage]}»")
        if any(s.opportunity_id == opp.id for s in hyp.steps):
            raise EditError("Эта возможность уже есть в маршруте")
        step = RouteStep(
            stage=stage,
            kind=StepKind.OPPORTUNITY,
            opportunity_id=opp.id,
            organization_id=opp.organization_id,
            title=opp.title,
            note=note,
        )
    else:
        if not title or not title.strip():
            raise EditError("Нужно название шага или выбранная возможность")
        step = RouteStep(stage=stage, kind=StepKind.CUSTOM, title=title.strip(), note=note)
    step.origin = StepOrigin.COUNSELOR
    # В конец своей стадии
    step.position = max((s.position for s in hyp.steps if s.stage is stage), default=-1) + 1
    hyp.steps.append(step)
    _renumber(hyp)
    _log(hyp, actor, RouteChangeAction.ADD, f"Добавлен шаг «{step.title}» ({STAGE_NAME[stage]})")
    db.flush()
    return step


def edit_step(
    actor: User,
    step: RouteStep,
    title: str | None,
    note: str | None,
    stage: Stage | None,
) -> RouteStep:
    hyp = step.hypothesis
    changes: list[str] = []
    if title is not None and title.strip() and title.strip() != step.title:
        if step.kind is not StepKind.CUSTOM:
            raise EditError("Название шага из графа берётся из данных партнёра")
        changes.append(f"название «{step.title}» → «{title.strip()}»")
        step.title = title.strip()
    if note is not None and note != (step.note or ""):
        step.note = note or None
        changes.append("пояснение")
    if stage is not None and stage is not step.stage:
        if step.kind is not StepKind.CUSTOM:
            raise EditError("Стадию можно менять только у собственных шагов")
        changes.append(f"стадия {STAGE_NAME[step.stage]} → {STAGE_NAME[stage]}")
        step.stage = stage
        step.position = 10_000  # в конец новой стадии
        _renumber(hyp)
    if changes:
        step.origin = StepOrigin.COUNSELOR
        _log(hyp, actor, RouteChangeAction.EDIT, f"Шаг «{step.title}»: " + ", ".join(changes))
    return step


def remove_step(db: Session, actor: User, step: RouteStep) -> None:
    if step.feedback is not None:
        raise EditError("У шага есть отзыв школьника — его нельзя удалить")
    hyp = step.hypothesis
    hyp.steps.remove(step)
    db.delete(step)
    _renumber(hyp)
    _log(hyp, actor, RouteChangeAction.REMOVE, f"Удалён шаг «{step.title}»")


def move_step(actor: User, step: RouteStep, direction: int) -> None:
    hyp = step.hypothesis
    same = sorted((s for s in hyp.steps if s.stage is step.stage), key=lambda s: s.position)
    i = same.index(step)
    j = i + direction
    if not 0 <= j < len(same):
        return
    other = same[j]
    step.position, other.position = other.position, step.position
    _renumber(hyp)
    where = "выше" if direction < 0 else "ниже"
    _log(hyp, actor, RouteChangeAction.MOVE, f"Шаг «{step.title}» перемещён {where}")


def set_status(
    actor: User, hyp: Hypothesis, status: HypothesisStatus, comment: str | None
) -> HypothesisEvent | None:
    if status is hyp.status:
        return None
    reason = f"Профориентолог изменил статус: {STATUS_NAME[hyp.status]} → {STATUS_NAME[status]}"
    if comment and comment.strip():
        reason += f". {comment.strip()}"
    event = HypothesisEvent(
        kind=EventKind.COUNSELOR,
        actor_id=actor.id,
        confidence_before=hyp.confidence,
        confidence_after=hyp.confidence,
        status_before=hyp.status,
        status_after=status,
        reason=reason,
    )
    hyp.status = status
    hyp.events.append(event)
    return event


def add_comment(actor: User, hyp: Hypothesis, text: str, step: RouteStep | None) -> Comment:
    if step is not None and step.hypothesis_id != hyp.id:
        raise EditError("Шаг относится к другой гипотезе")
    comment = Comment(author_id=actor.id, text=text.strip(), step_id=step.id if step else None)
    hyp.comments.append(comment)
    return comment
