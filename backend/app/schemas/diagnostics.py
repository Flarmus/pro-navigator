import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.journey import DiagnosticSource, HypothesisStatus
from app.schemas.graph import ProfessionBrief

Score = Annotated[float, Field(ge=0, le=1)]


class QuestionOut(BaseModel):
    id: str
    text: str


class SubjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str


class DiagnosticIn(BaseModel):
    """Результаты диагностики. Подходит для ручного ввода и импорта внешней методики.

    riasec — [R, I, A, S, E, C], klimov — [природа, техника, человек, знак, худ. образ], всё 0..1.
    Вместо профилей можно передать answers — ответы на встроенный тест.
    """

    source: DiagnosticSource = DiagnosticSource.MANUAL
    riasec: list[Score] | None = Field(default=None, min_length=6, max_length=6)
    klimov: list[Score] | None = Field(default=None, min_length=5, max_length=5)
    answers: dict[str, int] | None = None
    strong_subjects: list[str] = Field(default_factory=list, max_length=8)
    interests_text: str | None = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def _not_empty(self) -> "DiagnosticIn":
        if not (
            self.riasec
            or self.klimov
            or self.answers
            or self.strong_subjects
            or self.interests_text
        ):
            raise ValueError(
                "Нужны результаты диагностики: профили интересов, ответы теста, предметы или текст"
            )
        return self


class Explanation(BaseModel):
    why: str
    risks: str
    how_to_check: list[str]


class HypothesisOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    rank: int
    score: float
    confidence: float
    status: HypothesisStatus
    components: dict[str, float]
    explanation: Explanation
    explanation_source: str
    profession: ProfessionBrief
    updated_at: datetime


class SignalOut(BaseModel):
    phrase: str
    polarity: int
    target_id: str
    target_name: str
    similarity: float


class DiagnosticOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    source: DiagnosticSource
    riasec: list[float] | None
    klimov: list[float] | None
    strong_subjects: list[str]
    interests_text: str | None
    signals: list[SignalOut]
    created_at: datetime
    hypotheses: list[HypothesisOut]
