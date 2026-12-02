"""Схема исходных данных графа (YAML) и проверка ссылочной целостности до загрузки в БД."""

from pathlib import Path
from typing import Annotated

import yaml
from pydantic import BaseModel, Field, field_validator, model_validator

from app.models.graph import OpportunityFormat, OrgKind, ProgramLevel, Stage

DATA_DIR = Path(__file__).resolve().parents[2] / "data"

Score = Annotated[float, Field(ge=0, le=1)]
Grade = Annotated[int, Field(ge=1, le=11)]

# Какая стадия маршрута допустима для каждого формата возможности.
FORMAT_STAGES: dict[OpportunityFormat, set[Stage]] = {
    OpportunityFormat.EXCURSION: {Stage.DISCOVER},
    OpportunityFormat.LECTURE: {Stage.DISCOVER},
    OpportunityFormat.TRIAL: {Stage.TRY},
    OpportunityFormat.CLUB: {Stage.DEEPEN},
    OpportunityFormat.PROJECT: {Stage.DEEPEN},
    OpportunityFormat.OLYMPIAD: {Stage.DEEPEN},
    OpportunityFormat.COURSE: {Stage.DEEPEN},
    OpportunityFormat.OPEN_DAY: {Stage.CHOOSE},
    OpportunityFormat.INTERNSHIP: {Stage.EMPLOYER},
    OpportunityFormat.TARGET_TRAINING: {Stage.EMPLOYER},
}


class MunicipalityIn(BaseModel):
    id: str
    name: str
    lat: float = Field(ge=56, le=62)  # границы Свердловской области
    lon: float = Field(ge=57, le=66)


class SkillIn(BaseModel):
    id: str
    name: str
    category: str = Field(pattern="^(subject|hard|soft)$")
    keywords: list[str] = []


class ProfessionIn(BaseModel):
    id: str
    name: str
    sector: str
    description: str = Field(min_length=20)
    riasec: list[Score] = Field(min_length=6, max_length=6)
    klimov: list[Score] = Field(min_length=5, max_length=5)
    subjects: list[str]
    skills: dict[str, Score]
    demand: Score
    salary: tuple[int, int]

    @field_validator("salary")
    @classmethod
    def _salary_order(cls, v: tuple[int, int]) -> tuple[int, int]:
        if v[0] > v[1]:
            raise ValueError("salary: нижняя граница больше верхней")
        return v


class ProgramIn(BaseModel):
    id: str
    name: str
    code: str = Field(pattern=r"^\d{2}\.\d{2}\.\d{2}$")
    level: ProgramLevel
    exams: list[str]
    after_grade: int = Field(ge=9, le=11)
    professions: list[str] = Field(min_length=1)


class OpportunityIn(BaseModel):
    id: str
    title: str
    format: OpportunityFormat
    stage: Stage
    professions: list[str] = Field(min_length=1)
    skills: list[str]
    grades: tuple[Grade, Grade]
    online: bool = False
    schedule: str | None = None
    seats: int | None = Field(default=None, gt=0)
    description: str = Field(min_length=20)

    @model_validator(mode="after")
    def _consistent(self) -> "OpportunityIn":
        if self.grades[0] > self.grades[1]:
            raise ValueError(f"{self.id}: grades — минимальный класс больше максимального")
        if self.stage not in FORMAT_STAGES[self.format]:
            raise ValueError(f"{self.id}: формат {self.format} несовместим со стадией {self.stage}")
        return self


class OrganizationIn(BaseModel):
    id: str
    name: str
    short_name: str
    kind: OrgKind
    municipality: str
    website: str | None = None
    is_partner: bool = False
    description: str
    hires: list[str] = []
    programs: list[ProgramIn] = []
    opportunities: list[OpportunityIn] = []


class GraphData(BaseModel):
    municipalities: list[MunicipalityIn]
    skills: list[SkillIn]
    professions: list[ProfessionIn]
    organizations: list[OrganizationIn]

    @model_validator(mode="after")
    def _references(self) -> "GraphData":
        """Все ссылки указывают на существующие узлы, идентификаторы уникальны."""
        errors: list[str] = []
        muni = _unique("municipality", [m.id for m in self.municipalities], errors)
        skills = _unique("skill", [s.id for s in self.skills], errors)
        profs = _unique("profession", [p.id for p in self.professions], errors)
        _unique("organization", [o.id for o in self.organizations], errors)
        _unique("program", [p.id for o in self.organizations for p in o.programs], errors)
        _unique("opportunity", [x.id for o in self.organizations for x in o.opportunities], errors)
        _unique("profession name", [p.name for p in self.professions], errors)

        for p in self.professions:
            for s in [*p.subjects, *p.skills]:
                if s not in skills:
                    errors.append(f"профессия {p.id}: неизвестный навык {s}")
        for o in self.organizations:
            if o.municipality not in muni:
                errors.append(f"организация {o.id}: неизвестный муниципалитет {o.municipality}")
            if o.hires and o.kind is not OrgKind.ENTERPRISE:
                errors.append(f"организация {o.id}: hires допустимо только у работодателя")
            for pid in o.hires:
                if pid not in profs:
                    errors.append(f"организация {o.id}: неизвестная профессия {pid}")
            for prog in o.programs:
                errors += [
                    f"программа {prog.id}: неизвестная профессия {pid}"
                    for pid in prog.professions
                    if pid not in profs
                ]
                if prog.level is ProgramLevel.SPO and o.kind is not OrgKind.COLLEGE:
                    errors.append(f"программа {prog.id}: СПО может быть только у колледжа")
            for opp in o.opportunities:
                errors += [
                    f"возможность {opp.id}: неизвестная профессия {pid}"
                    for pid in opp.professions
                    if pid not in profs
                ]
                errors += [
                    f"возможность {opp.id}: неизвестный навык {sid}"
                    for sid in opp.skills
                    if sid not in skills
                ]
        if errors:
            raise ValueError("Несогласованные данные графа:\n" + "\n".join(errors))
        return self


def _unique(kind: str, ids: list[str], errors: list[str]) -> set[str]:
    seen: set[str] = set()
    for i in ids:
        if i in seen:
            errors.append(f"повторяющийся идентификатор {kind}: {i}")
        seen.add(i)
    return seen


def load_graph_data(data_dir: Path = DATA_DIR) -> GraphData:
    def read(name: str) -> object:
        with (data_dir / name).open(encoding="utf-8") as f:
            return yaml.safe_load(f)

    return GraphData.model_validate(
        {
            "municipalities": read("municipalities.yaml"),
            "skills": read("skills.yaml"),
            "professions": read("professions.yaml"),
            "organizations": read("organizations.yaml"),
        }
    )
