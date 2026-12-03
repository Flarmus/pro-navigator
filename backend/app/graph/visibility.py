"""Какие возможности видит школьник.

Опубликованные, с непросроченными данными и — в боевом режиме — только реальные:
от партнёров или из сборщика с ссылкой на первоисточник. Учебный набор с
придуманными датами показывается, только если включён SHOW_DEMO_DATA.
"""

from datetime import date

from sqlalchemy import ColumnElement

from app.core.config import get_settings
from app.models.graph import DataOrigin, Opportunity, PublicationStatus


def live_conditions(today: date | None = None) -> list[ColumnElement[bool]]:
    conds: list[ColumnElement[bool]] = [
        Opportunity.status == PublicationStatus.PUBLISHED,
        Opportunity.valid_until >= (today or date.today()),
    ]
    if not get_settings().show_demo_data:
        conds.append(Opportunity.origin != DataOrigin.DEMO)
    return conds


def is_live(opp: Opportunity, today: date | None = None) -> bool:
    if opp.status is not PublicationStatus.PUBLISHED or opp.valid_until < (today or date.today()):
        return False
    return get_settings().show_demo_data or opp.origin is not DataOrigin.DEMO
