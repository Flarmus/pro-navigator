"""Все модели импортируются здесь, чтобы Alembic видел полную схему."""

from app.models.graph import (
    EducationProgram,
    Municipality,
    Opportunity,
    OpportunityFormat,
    Organization,
    OrgKind,
    Profession,
    ProgramLevel,
    PublicationStatus,
    Skill,
    Stage,
)
from app.models.user import Role, User

__all__ = [
    "EducationProgram",
    "Municipality",
    "Opportunity",
    "OpportunityFormat",
    "OrgKind",
    "Organization",
    "Profession",
    "ProgramLevel",
    "PublicationStatus",
    "Role",
    "Skill",
    "Stage",
    "User",
]
