"""Панель тренера. Роль проверяется зависимостью на каждом эндпоинте."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Query, status

from app.core.deps import DbSession, OwnerUser, StaffUser
from app.models.enums import Role
from app.schemas.admin import (
    BeltSet,
    SetGroupsRequest,
    StaffCreate,
    StudentCardOut,
    StudentCreate,
    StudentCreatedOut,
    StudentListOut,
)
from app.schemas.auth import UserOut
from app.schemas.student import MyGroupOut, ProgressOut
from app.services import admin_service, student_service

router = APIRouter(prefix="/admin", tags=["admin"])


@router.post("/staff", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_trainer(data: StaffCreate, _: OwnerUser, db: DbSession):
    """Только владелец заводит тренеров. Первого владельца — `python -m app.cli create-owner`."""
    return admin_service.create_staff(
        db,
        role=Role.trainer,
        full_name=data.full_name,
        phone=data.phone,
        password=data.password,
        email=data.email,
    )


@router.get("/students", response_model=StudentListOut)
def list_students(
    _: StaffUser,
    db: DbSession,
    q: Annotated[str | None, Query(max_length=100, description="Имя или часть телефона")] = None,
    group_id: uuid.UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    return admin_service.list_students(db, q=q, group_id=group_id, limit=limit, offset=offset)


@router.post("/students", response_model=StudentCreatedOut, status_code=status.HTTP_201_CREATED)
def create_student(data: StudentCreate, staff: StaffUser, db: DbSession):
    return admin_service.create_student(db, data, staff)


@router.get("/students/{student_id}", response_model=StudentCardOut)
def get_student(student_id: uuid.UUID, _: StaffUser, db: DbSession):
    return admin_service.student_card(db, student_id)


@router.put("/students/{student_id}/groups", response_model=list[MyGroupOut])
def set_student_groups(
    student_id: uuid.UUID, data: SetGroupsRequest, _: StaffUser, db: DbSession
):
    student = admin_service.get_student(db, student_id)
    return student_service.set_groups(db, student, data.group_ids)


@router.put("/students/{student_id}/belt", response_model=list[ProgressOut])
def set_student_belt(student_id: uuid.UUID, data: BeltSet, staff: StaffUser, db: DbSession):
    student = admin_service.get_student(db, student_id)
    return admin_service.set_belt(db, student, data, staff)
