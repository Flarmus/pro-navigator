"""Регрессионный порог качества ИИ: метрики из `make eval` не должны проседать."""

from sqlalchemy.orm import Session

from app.eval.metrics import run

# Пороги чуть ниже текущих значений на хеширующем эмбеддере (см. docs/eval.md).
THRESHOLDS = {
    "hypotheses.hit@1": 0.85,
    "hypotheses.precision@k": 0.75,
    "hypotheses.sector_diversity": 0.7,
    "retrieval.recall@3": 0.85,
    "retrieval.mrr": 0.7,
    "routes.stage_coverage": 0.9,
    "routes.grade_fit": 1.0,
}


def test_ai_quality_does_not_regress(seeded: None, db: Session) -> None:
    summary = run(db).summary()
    failed = {k: round(summary[k], 3) for k, v in THRESHOLDS.items() if summary[k] < v}
    assert not failed, f"Метрики ниже порога: {failed}"
