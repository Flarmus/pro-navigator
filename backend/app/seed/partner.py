"""Демо-заявка партнёра, чтобы у администратора была очередь модерации."""

from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.graph import Opportunity, OpportunityFormat, Organization
from app.partners.service import OpportunityData, create_opportunity

TITLE = "Хакатон «Умный город» для школьников"


def seed_partner_submission(db: Session) -> bool:
    org = db.get(Organization, "kvant-ekb")
    if org is None or db.scalar(select(Opportunity.id).where(Opportunity.title == TITLE)):
        return False
    start = date.today() + timedelta(days=24)
    create_opportunity(
        db,
        org,
        OpportunityData(
            title=TITLE,
            description="Командный хакатон: за два дня собрать прототип датчиков для умного двора "
            "на Arduino и защитить проект перед инженерами.",
            format=OpportunityFormat.PROJECT,
            grade_min=8,
            grade_max=11,
            municipality_id="ekb",
            starts_on=start,
            ends_on=start + timedelta(days=1),
            seats=40,
            profession_ids=["mechatronics_engineer", "electronics_engineer", "software_developer"],
            skill_ids=["robotics", "electronics", "programming"],
        ),
    )
    return True
