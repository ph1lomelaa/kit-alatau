"""Кабинет ученика: всё про самого себя.

Идентификатор ученика берётся только из токена — в путях его нет,
поэтому прочитать чужие данные через /me невозможно в принципе.
"""

from typing import Annotated

from fastapi import APIRouter, Query

from app.core.deps import CurrentUser, DbSession
from app.schemas.student import (
    AttendanceMonthOut,
    MyGroupOut,
    MyScheduleOut,
    ProfileOut,
    ProfileUpdate,
    ProgressOut,
)
from app.services import progress_service, student_service

router = APIRouter(prefix="/me", tags=["me"])


@router.get("/profile", response_model=ProfileOut)
def get_profile(user: CurrentUser):
    return student_service.profile_out(user)


@router.patch("/profile", response_model=ProfileOut)
def patch_profile(data: ProfileUpdate, user: CurrentUser, db: DbSession):
    return student_service.update_profile(db, user, data)


@router.get("/progress", response_model=list[ProgressOut])
def get_progress(
    user: CurrentUser,
    db: DbSession,
    discipline: Annotated[
        str | None, Query(max_length=32, description="Код дисциплины: bjj, grappling")
    ] = None,
):
    """Пояс и путь к следующему — по каждой дисциплине ученика
    (есть аттестация или активная группа) либо по одной из запроса."""
    return progress_service.progress_for_student(db, user, discipline)


@router.get("/groups", response_model=list[MyGroupOut])
def get_groups(user: CurrentUser, db: DbSession):
    return student_service.my_groups(db, user)


@router.get("/schedule", response_model=MyScheduleOut)
def get_schedule(user: CurrentUser, db: DbSession):
    return student_service.my_schedule(db, user)


@router.get("/attendance", response_model=AttendanceMonthOut)
def get_attendance(
    user: CurrentUser,
    db: DbSession,
    month: Annotated[
        str | None,
        Query(pattern=r"^\d{4}-(0[1-9]|1[0-2])$", description="YYYY-MM, по умолчанию текущий"),
    ] = None,
):
    return student_service.attendance_month(db, user, month)
