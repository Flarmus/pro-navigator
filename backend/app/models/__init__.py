"""Все модели импортируются здесь, чтобы Alembic видел полную схему."""

from app.models.ai import LLMCache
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
from app.models.journey import (
    Diagnostic,
    DiagnosticSource,
    EventKind,
    Feedback,
    Hypothesis,
    HypothesisEvent,
    HypothesisStatus,
    RouteStep,
    StepKind,
    StepOrigin,
    StepStatus,
)
from app.models.user import Role, User

__all__ = [
    "Diagnostic",
    "DiagnosticSource",
    "EducationProgram",
    "EventKind",
    "Feedback",
    "Hypothesis",
    "HypothesisEvent",
    "HypothesisStatus",
    "LLMCache",
    "Municipality",
    "Opportunity",
    "OpportunityFormat",
    "OrgKind",
    "Organization",
    "Profession",
    "ProgramLevel",
    "PublicationStatus",
    "Role",
    "RouteStep",
    "Skill",
    "Stage",
    "StepKind",
    "StepOrigin",
    "StepStatus",
    "User",
]
