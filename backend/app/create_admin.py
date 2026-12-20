"""Создать администратора: python -m app.create_admin --email admin@minobr.ru --name "Иванов И. И."

Пароль вводится в терминале и нигде не сохраняется. В Docker:
docker compose exec api python -m app.create_admin --email ... --name ...
Через сайт стать администратором нельзя: следующих администраторов приглашает уже
существующий на экране «Пользователи».
"""

import argparse
import getpass
import sys

from app.admins import AdminError, create_admin
from app.core import audit
from app.db.session import SessionLocal


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Создать администратора системы")
    parser.add_argument("--email", required=True)
    parser.add_argument("--name", required=True, help="ФИО администратора")
    args = parser.parse_args(argv)

    password = getpass.getpass("Пароль (не короче 12 символов, буквы и цифры): ")
    if password != getpass.getpass("Повторите пароль: "):
        print("Пароли не совпадают", file=sys.stderr)
        return 1
    with SessionLocal() as db:
        try:
            user = create_admin(db, args.email, args.name, password)
        except AdminError as exc:
            print(exc, file=sys.stderr)
            return 1
    audit.record("admin.create_cli", user, detail={"via": "server console"})
    print(f"Администратор {user.email} создан. Вход через сайт с кодом на эту почту.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
