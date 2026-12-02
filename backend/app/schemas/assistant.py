from pydantic import BaseModel, Field


class QuestionIn(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    profession_id: str | None = None


class SourceOut(BaseModel):
    n: int
    kind: str
    id: str
    title: str
    subtitle: str
    cited: bool


class AnswerOut(BaseModel):
    answer: str
    origin: str
    sources: list[SourceOut]
