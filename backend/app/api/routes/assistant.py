"""Ассистент «Спроси про профессию»."""

from fastapi import APIRouter

from app.api.deps import CurrentUser, DbSession
from app.assistant.rag import answer_question
from app.diagnostics.service import municipality_id
from app.schemas.assistant import AnswerOut, QuestionIn, SourceOut

router = APIRouter(tags=["assistant"])


@router.post(
    "/assistant/ask", response_model=AnswerOut, summary="Вопрос о профессии (RAG по графу)"
)
def ask(body: QuestionIn, db: DbSession, user: CurrentUser) -> AnswerOut:
    result = answer_question(
        db,
        body.question.strip(),
        municipality_id=municipality_id(db, user.municipality),
        profession_id=body.profession_id,
    )
    db.commit()  # кэш ответа LLM
    return AnswerOut(
        answer=result.answer,
        origin=result.origin,
        sources=[
            SourceOut(
                n=i,
                kind=s.kind,
                id=s.id,
                title=s.title,
                subtitle=s.subtitle,
                cited=i in result.cited,
            )
            for i, s in enumerate(result.sources, 1)
        ],
    )
