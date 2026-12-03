"""Граф возможностей Свердловской области.

Узлы: муниципалитеты, навыки, профессии, организации, образовательные программы, возможности.
Рёбра — типизированные таблицы связей с весом. Типизация (а не одна общая таблица рёбер)
даёт ссылочную целостность на уровне БД: невозможно сослаться на несуществующий узел.
"""

import enum
from datetime import date, datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    SmallInteger,
    String,
    Table,
    Text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin

EMBEDDING_DIM = 384


def _enum(cls: type[enum.Enum], name: str) -> Enum:
    return Enum(cls, name=name, values_callable=lambda e: [m.value for m in e])


class OrgKind(enum.StrEnum):
    UNIVERSITY = "university"
    COLLEGE = "college"
    EXTRA_EDUCATION = "extra_education"  # Кванториумы, IT-кубы, дворцы творчества
    ENTERPRISE = "enterprise"


class ProgramLevel(enum.StrEnum):
    SPO = "spo"  # среднее профессиональное
    BACHELOR = "bachelor"
    SPECIALIST = "specialist"


class OpportunityFormat(enum.StrEnum):
    EXCURSION = "excursion"
    LECTURE = "lecture"
    TRIAL = "trial"  # профессиональная проба
    CLUB = "club"  # кружок / объединение
    PROJECT = "project"
    OLYMPIAD = "olympiad"
    OPEN_DAY = "open_day"
    COURSE = "course"
    INTERNSHIP = "internship"
    TARGET_TRAINING = "target_training"  # целевое обучение


class Stage(enum.StrEnum):
    """Стадия маршрута: от знакомства до работодателя."""

    DISCOVER = "discover"
    TRY = "try"
    DEEPEN = "deepen"
    CHOOSE = "choose"
    EMPLOYER = "employer"


class PublicationStatus(enum.StrEnum):
    DRAFT = "draft"
    PENDING = "pending"  # ждёт модерации
    PUBLISHED = "published"
    REJECTED = "rejected"
    ARCHIVED = "archived"


class DataOrigin(enum.StrEnum):
    DEMO = "demo"
    PARTNER = "partner"
    COLLECTED = "collected"


# ---------- рёбра ----------

profession_skills = Table(
    "profession_skills",
    Base.metadata,
    Column("profession_id", ForeignKey("professions.id", ondelete="CASCADE"), primary_key=True),
    Column("skill_id", ForeignKey("skills.id", ondelete="CASCADE"), primary_key=True),
    Column("weight", Float, nullable=False, default=1.0),
)

opportunity_professions = Table(
    "opportunity_professions",
    Base.metadata,
    Column("opportunity_id", ForeignKey("opportunities.id", ondelete="CASCADE"), primary_key=True),
    Column("profession_id", ForeignKey("professions.id", ondelete="CASCADE"), primary_key=True),
)

opportunity_skills = Table(
    "opportunity_skills",
    Base.metadata,
    Column("opportunity_id", ForeignKey("opportunities.id", ondelete="CASCADE"), primary_key=True),
    Column("skill_id", ForeignKey("skills.id", ondelete="CASCADE"), primary_key=True),
)

program_professions = Table(
    "program_professions",
    Base.metadata,
    Column("program_id", ForeignKey("programs.id", ondelete="CASCADE"), primary_key=True),
    Column("profession_id", ForeignKey("professions.id", ondelete="CASCADE"), primary_key=True),
)

employer_professions = Table(
    "employer_professions",
    Base.metadata,
    Column("organization_id", ForeignKey("organizations.id", ondelete="CASCADE"), primary_key=True),
    Column("profession_id", ForeignKey("professions.id", ondelete="CASCADE"), primary_key=True),
)


# ---------- узлы ----------


class Municipality(Base):
    __tablename__ = "municipalities"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    lat: Mapped[float] = mapped_column(Float)
    lon: Mapped[float] = mapped_column(Float)


class Skill(Base):
    __tablename__ = "skills"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    category: Mapped[str] = mapped_column(String(32))  # subject | hard | soft
    keywords: Mapped[list[str]] = mapped_column(ARRAY(String), default=list)
    embedding: Mapped[list[float] | None] = mapped_column(Vector(EMBEDDING_DIM))


class Profession(TimestampMixin, Base):
    __tablename__ = "professions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(160), unique=True)
    sector: Mapped[str] = mapped_column(String(64))
    description: Mapped[str] = mapped_column(Text)
    # Профили интересов: RIASEC (R, I, A, S, E, C) и Климов (П, Т, Ч, З, Х), значения 0..1
    riasec: Mapped[list[float]] = mapped_column(ARRAY(Float))
    klimov: Mapped[list[float]] = mapped_column(ARRAY(Float))
    subjects: Mapped[list[str]] = mapped_column(ARRAY(String))
    demand: Mapped[float] = mapped_column(Float)  # востребованность в регионе 0..1
    salary_from: Mapped[int | None] = mapped_column(Integer)
    salary_to: Mapped[int | None] = mapped_column(Integer)
    embedding: Mapped[list[float] | None] = mapped_column(Vector(EMBEDDING_DIM))

    skills: Mapped[list[Skill]] = relationship(secondary=profession_skills)
    employers: Mapped[list["Organization"]] = relationship(
        secondary=employer_professions, back_populates="hires"
    )


class Organization(TimestampMixin, Base):
    __tablename__ = "organizations"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(255), unique=True)
    short_name: Mapped[str] = mapped_column(String(80))
    kind: Mapped[OrgKind] = mapped_column(_enum(OrgKind, "org_kind"))
    municipality_id: Mapped[str] = mapped_column(ForeignKey("municipalities.id"))
    website: Mapped[str | None] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text)
    is_partner: Mapped[bool] = mapped_column(Boolean, default=False)

    municipality: Mapped[Municipality] = relationship()
    hires: Mapped[list[Profession]] = relationship(
        secondary=employer_professions, back_populates="employers"
    )
    opportunities: Mapped[list["Opportunity"]] = relationship(back_populates="organization")
    programs: Mapped[list["EducationProgram"]] = relationship(back_populates="organization")


class EducationProgram(Base):
    __tablename__ = "programs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    code: Mapped[str] = mapped_column(String(16))  # код специальности, напр. 09.03.04
    level: Mapped[ProgramLevel] = mapped_column(_enum(ProgramLevel, "program_level"))
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"))
    exams: Mapped[list[str]] = mapped_column(ARRAY(String))  # ЕГЭ или «после 9 класса»
    after_grade: Mapped[int] = mapped_column(SmallInteger)  # 9 или 11

    organization: Mapped[Organization] = relationship(back_populates="programs")
    professions: Mapped[list[Profession]] = relationship(secondary=program_professions)


class Opportunity(TimestampMixin, Base):
    __tablename__ = "opportunities"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    title: Mapped[str] = mapped_column(String(255))
    description: Mapped[str] = mapped_column(Text)
    format: Mapped[OpportunityFormat] = mapped_column(_enum(OpportunityFormat, "opp_format"))
    stage: Mapped[Stage] = mapped_column(_enum(Stage, "route_stage"))
    organization_id: Mapped[str] = mapped_column(ForeignKey("organizations.id"))
    municipality_id: Mapped[str] = mapped_column(ForeignKey("municipalities.id"))
    grade_min: Mapped[int] = mapped_column(SmallInteger)
    grade_max: Mapped[int] = mapped_column(SmallInteger)
    online: Mapped[bool] = mapped_column(Boolean, default=False)
    starts_on: Mapped[date | None] = mapped_column(Date)
    ends_on: Mapped[date | None] = mapped_column(Date)
    schedule: Mapped[str | None] = mapped_column(String(255))
    seats: Mapped[int | None] = mapped_column(Integer)
    valid_until: Mapped[date] = mapped_column(Date)  # «данные актуальны до»
    status: Mapped[PublicationStatus] = mapped_column(
        _enum(PublicationStatus, "publication_status"), default=PublicationStatus.PUBLISHED
    )
    is_demo: Mapped[bool] = mapped_column(Boolean, default=True)
    # Откуда данные: demo — учебный набор, partner — кабинет партнёра, collected — сборщик.
    origin: Mapped[DataOrigin] = mapped_column(
        _enum(DataOrigin, "data_origin"), default=DataOrigin.DEMO, server_default="demo"
    )
    source_url: Mapped[str | None] = mapped_column(String(1000))  # страница-первоисточник
    source_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    extra: Mapped[dict[str, object]] = mapped_column(JSONB, default=dict)
    embedding: Mapped[list[float] | None] = mapped_column(Vector(EMBEDDING_DIM))

    organization: Mapped[Organization] = relationship(back_populates="opportunities")
    municipality: Mapped[Municipality] = relationship()
    professions: Mapped[list[Profession]] = relationship(secondary=opportunity_professions)
    skills: Mapped[list[Skill]] = relationship(secondary=opportunity_skills)
