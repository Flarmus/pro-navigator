"""Запуск: python -m app.seed — наполняет базу демо-данными."""

from app.db.session import SessionLocal
from app.seed.users import seed_users


def main() -> None:
    with SessionLocal() as db:
        seed_users(db)
        db.commit()
    print("Сид выполнен: демо-пользователи созданы.")


if __name__ == "__main__":
    main()
