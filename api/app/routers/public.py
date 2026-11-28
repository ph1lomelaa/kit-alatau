"""Витрина: справочники и форма заявки. Без авторизации."""

from fastapi import APIRouter, Request, status
from sqlalchemy import select
from sqlalchemy.orm import joinedload

from app.core.deps import DbSession
from app.core.limiter import limiter
from app.models.comms import Lead
from app.models.membership import Plan
from app.models.progress import BeltRank
from app.models.training import Discipline, Group, ScheduleTemplate
from app.schemas.public import (
    BeltOut,
    DisciplineOut,
    GroupOut,
    LeadCreate,
    LeadOut,
    PlanOut,
    ScheduleSlotOut,
)

router = APIRouter(prefix="/public", tags=["public"])


@router.get("/disciplines", response_model=list[DisciplineOut])
def list_disciplines(db: DbSession):
    return db.scalars(select(Discipline).order_by(Discipline.sort_order)).all()


@router.get("/groups", response_model=list[GroupOut])
def list_groups(db: DbSession):
    stmt = (
        select(Group)
        .options(joinedload(Group.discipline))
        .where(Group.is_active.is_(True))
        .order_by(Group.name)
    )
    return db.scalars(stmt).all()


@router.get("/schedule", response_model=list[ScheduleSlotOut])
def list_schedule(db: DbSession):
    """Сетка расписания как она висит на стене: шаблоны, а не сессии."""
    stmt = (
        select(ScheduleTemplate)
        .options(joinedload(ScheduleTemplate.group).joinedload(Group.discipline))
        .where(ScheduleTemplate.is_active.is_(True))
        .order_by(ScheduleTemplate.weekday, ScheduleTemplate.start_time)
    )
    return [
        ScheduleSlotOut(
            id=t.id,
            group_id=t.group_id,
            group_name=t.group.name,
            discipline=t.group.discipline.name,
            age_group=t.group.age_group,
            weekday=t.weekday,
            start_time=t.start_time,
            duration_min=t.duration_min,
        )
        for t in db.scalars(stmt).all()
    ]


@router.get("/plans", response_model=list[PlanOut])
def list_plans(db: DbSession):
    stmt = select(Plan).where(Plan.is_active.is_(True)).order_by(Plan.sort_order)
    return db.scalars(stmt).all()


@router.get("/belts", response_model=list[BeltOut])
def list_belts(db: DbSession, kids: bool | None = None, discipline: str | None = None):
    """discipline — код дисциплины (bjj, grappling): линейка одной дисциплины,
    нужна экрану выбора пояса при регистрации."""
    stmt = select(BeltRank).order_by(BeltRank.is_kids, BeltRank.order_index)
    if kids is not None:
        stmt = stmt.where(BeltRank.is_kids.is_(kids))
    if discipline is not None:
        stmt = stmt.join(Discipline, Discipline.id == BeltRank.discipline_id).where(
            Discipline.code == discipline
        )
    return db.scalars(stmt).all()


@router.post("/leads", response_model=LeadOut, status_code=status.HTTP_201_CREATED)
@limiter.limit("5/hour")
def create_lead(request: Request, data: LeadCreate, db: DbSession):
    lead = Lead(**data.model_dump())
    db.add(lead)
    db.commit()
    db.refresh(lead)
    return lead
