"""Все модели импортируются здесь, чтобы Alembic видел полную схему."""

from app.models.user import Role, User

__all__ = ["Role", "User"]
