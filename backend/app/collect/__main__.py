"""python -m app.collect run [источник…] | probe <источник> | check-links | sources

run          — собрать события из всех (или указанных) источников и отправить на модерацию;
probe        — показать, что нашлось бы в источнике, ничего не записывая (проверка разметки);
check-links  — архивировать прошедшие события и те, чьи страницы-источники пропали;
sources      — список источников и результаты последних прогонов.
"""

import logging
import sys

from sqlalchemy import select

from app.collect.fetch import Fetcher
from app.collect.pipeline import check_links, run_source
from app.collect.sources import load_sources
from app.db.session import SessionLocal
from app.models.collect import CollectorRun


def main(argv: list[str]) -> int:
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    cmd, args = (argv[0], argv[1:]) if argv else ("run", [])
    sources = load_sources()
    fetcher = Fetcher()
    try:
        with SessionLocal() as db:
            if cmd in ("run", "probe"):
                chosen = [s for s in sources if not args or s.id in args]
                if not chosen:
                    print(f"Нет источников {args}. Доступны: {[s.id for s in sources]}")
                    return 1
                for cfg in chosen:
                    res = run_source(db, cfg, fetcher, write=cmd == "run")
                    print(
                        f"\n== {cfg.id}: страниц {len(res.pages)}, создано {res.count('created')}"
                    )
                    for err in res.errors:
                        print(f"  ! {err}")
                    for p in res.pages:
                        line = f"  [{p.outcome}] {p.url}"
                        if p.event:
                            line += f" → {p.event.title} · {p.event.starts_on} · {p.event.method}"
                        if p.reason:
                            line += f" ({p.reason})"
                        print(line)
                    if cmd == "run":
                        db.commit()
                    else:
                        db.rollback()
            elif cmd == "check-links":
                report = check_links(db, fetcher)
                db.commit()
                print(f"Проверено ссылок: {report.checked}, в архив: {len(report.archived)}")
                for oid, reason in report.archived:
                    print(f"  {oid}: {reason}")
                for f in report.failed:
                    print(f"  ! {f}")
            elif cmd == "sources":
                for cfg in sources:
                    last = db.scalar(
                        select(CollectorRun)
                        .where(CollectorRun.source_id == cfg.id)
                        .order_by(CollectorRun.started_at.desc())
                    )
                    info = (
                        f"{last.started_at:%d.%m %H:%M}: страниц {last.pages}, создано {last.created}"
                        if last
                        else "ещё не запускался"
                    )
                    print(f"{cfg.id:16} {cfg.name} — {info}")
            else:
                print(__doc__)
                return 1
    finally:
        fetcher.close()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
