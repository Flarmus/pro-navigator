"""Демо-подопечные профориентолога: у каждого своя история, чтобы кабинет не был пустым.

Основной демо-школьник (Артём) остаётся без диагностики — на нём показывается путь с нуля.
"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.diagnostics.service import create_diagnostic, latest_diagnostic
from app.feedback.recalc import Scales, submit_feedback
from app.models.graph import Stage
from app.models.journey import EventKind, StepKind
from app.models.user import Role, User
from app.schemas.diagnostics import DiagnosticIn
from app.seed.users import DEMO_PASSWORD


@dataclass
class DemoStudent:
    email: str
    full_name: str
    grade: int
    municipality: str
    school: str
    diagnostic: DiagnosticIn
    # оценки 1..5 (интерес, получалось, обстановка, вижу себя) и комментарий
    feedback: list[tuple[tuple[int, int, int, int], str]]
    days_ago: int


STUDENTS = [
    DemoStudent(
        email="maria@demo.navigator",
        full_name="Мария Ковалёва",
        grade=10,
        municipality="Нижний Тагил",
        school="Гимназия № 18 (демо)",
        diagnostic=DiagnosticIn(
            riasec=[0.4, 0.8, 0.2, 0.9, 0.3, 0.4],
            klimov=[0.8, 0.1, 1.0, 0.3, 0.2],
            strong_subjects=["biology", "chemistry"],
            interests_text="хочу помогать людям, интересуюсь медициной, волонтёрю в больнице",
        ),
        feedback=[((5, 4, 5, 5), "очень понравилось, хочу дальше в медицину")],
        days_ago=3,
    ),
    DemoStudent(
        email="daniil@demo.navigator",
        full_name="Даниил Сафин",
        grade=8,
        municipality="Каменск-Уральский",
        school="СОШ № 3 (демо)",
        diagnostic=DiagnosticIn(
            riasec=[0.6, 0.7, 0.3, 0.2, 0.3, 0.7],
            klimov=[0.1, 0.6, 0.1, 1.0, 0.1],
            strong_subjects=["math", "informatics"],
            interests_text="играю в игры и немного программирую на питоне",
        ),
        feedback=[],
        days_ago=21,
    ),
    DemoStudent(
        email="sofia@demo.navigator",
        full_name="София Лебедева",
        grade=11,
        municipality="Екатеринбург",
        school="Лицей № 110 (демо)",
        diagnostic=DiagnosticIn(
            riasec=[0.3, 0.4, 0.9, 0.5, 0.6, 0.2],
            klimov=[0.2, 0.3, 0.6, 0.3, 1.0],
            strong_subjects=["literature", "art"],
            interests_text="рисую скетчи, веду блог, люблю придумывать дизайн",
        ),
        feedback=[((2, 3, 3, 1), "скучно, не моё — слишком много рутины")],
        days_ago=6,
    ),
]


def seed_demo_students(db: Session, counselor: User) -> int:
    """Создаёт подопечных с диагностикой, маршрутами и отзывами. Идемпотентно."""
    created = 0
    for spec in STUDENTS:
        student = db.scalar(select(User).where(User.email == spec.email))
        if student is None:
            student = User(email=spec.email, password_hash=hash_password(DEMO_PASSWORD))
            db.add(student)
        elif latest_diagnostic(db, student.id) is not None:
            continue  # история уже есть (граф не перезагружался)
        student.role = Role.STUDENT
        student.full_name = spec.full_name
        student.grade = spec.grade
        student.municipality = spec.municipality
        student.school = spec.school
        student.counselor_id = counselor.id
        db.flush()
        diag = create_diagnostic(db, student, spec.diagnostic)
        first = diag.hypotheses[0]
        trials = [s for s in first.steps if s.stage is Stage.TRY and s.kind is StepKind.OPPORTUNITY]
        for (scales, comment), step in zip(spec.feedback, trials, strict=False):
            submit_feedback(db, student, step, Scales(*scales), comment)
        # Сдвигаем историю в прошлое, чтобы в кабинете были видны давность и неактивность
        moment = datetime.now(UTC) - timedelta(days=spec.days_ago)
        diag.created_at = moment
        for h in diag.hypotheses:
            for e in h.events:
                # отзыв — через пару часов после диагностики, чтобы журнал читался по порядку
                e.created_at = (
                    moment if e.kind is EventKind.CREATED else moment + timedelta(hours=2)
                )
            for s in h.steps:
                s.updated_at = moment
                if s.feedback is not None:
                    s.feedback.created_at = moment + timedelta(hours=2)
        created += 1
    db.flush()
    return created
