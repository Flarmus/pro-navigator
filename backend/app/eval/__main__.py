"""python -m app.eval [путь к отчёту] — прогон оценки на текущей базе."""

import sys
from pathlib import Path

from sqlalchemy import select

from app.db.session import SessionLocal
from app.eval.metrics import run, to_markdown
from app.models.graph import Profession


def main() -> None:
    with SessionLocal() as db:
        report = run(db)
        names = {p.id: p.name for p in db.scalars(select(Profession))}
        db.rollback()
    md = to_markdown(report, names)
    if len(sys.argv) > 1:
        Path(sys.argv[1]).write_text(md, "utf-8")
    for k, v in report.summary().items():
        print(f"{k:36} {v:.3f}")


if __name__ == "__main__":
    main()
