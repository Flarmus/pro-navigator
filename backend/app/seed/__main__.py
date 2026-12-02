"""Запуск: python -m app.seed — загружает граф возможностей и демо-пользователей."""

from app.ai.embeddings import get_embedder
from app.ai.index import index_graph
from app.db.session import SessionLocal
from app.graph.loader import load_graph
from app.graph.quality import check_graph
from app.models.user import Role
from app.seed.journeys import seed_demo_students
from app.seed.partner import seed_partner_submission
from app.seed.users import seed_users


def main() -> None:
    with SessionLocal() as db:
        load_graph(db)
        embedder = get_embedder()
        indexed = index_graph(db, embedder)
        print(f"Эмбеддинги ({embedder.name}): {indexed} узлов")
        users = seed_users(db)
        demo = seed_demo_students(db, users[Role.COUNSELOR])
        print(f"Демо-подопечных создано: {demo}")
        if seed_partner_submission(db):
            print("Демо-заявка партнёра ждёт модерации")
        db.commit()
        report = check_graph(db)
    print(f"Граф загружен: {report.counts}")
    print(f"Качество: ошибок {report.errors}, предупреждений {report.warnings}")
    for issue in report.issues:
        print(f"  [{issue.level}] {issue.message}")


if __name__ == "__main__":
    main()
