"""Демо-пользователи для всех ролей."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routes.auth import DEMO_ACCOUNTS
from app.core.security import hash_password
from app.models.graph import Organization
from app.models.user import Role, User

DEMO_PASSWORD = "demo12345"
# Код класса демо-профориентолога: по нему новый школьник попадает в её список.
DEMO_CLASS_CODE = "DEMO9A"


def seed_users(db: Session) -> dict[Role, User]:
    """Создаёт (или находит) демо-аккаунты. Идемпотентно."""
    profiles: dict[Role, dict[str, object]] = {
        Role.COUNSELOR: {"full_name": "Ирина Сергеевна Миронова", "class_code": DEMO_CLASS_CODE},
        Role.STUDENT: {
            "full_name": "Артём Волков",
            "grade": 9,
            "municipality": "Екатеринбург",
            "school": "МАОУ СОШ № 1 (демо)",
        },
        Role.PARTNER: {
            "full_name": "Елена Викторовна Орлова",
            "organization_id": "kvant-ekb",  # Кванториум Екатеринбург
        },
        Role.ADMIN: {"full_name": "Администратор графа"},
    }
    users: dict[Role, User] = {}
    for role, fields in profiles.items():
        email = DEMO_ACCOUNTS[role]
        user = db.scalar(select(User).where(User.email == email))
        if user is None:
            user = User(email=email, password_hash=hash_password(DEMO_PASSWORD), role=role)
            db.add(user)
        for key, value in fields.items():
            if key == "organization_id" and db.get(Organization, value) is None:
                continue  # граф ещё не загружен — привяжем при следующем сиде
            setattr(user, key, value)
        users[role] = user
    db.flush()
    users[Role.STUDENT].counselor_id = users[Role.COUNSELOR].id
    return users
