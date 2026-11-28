"""Чек-ин ученика и экран занятия у тренера."""

import uuid
from datetime import date

from fastapi import APIRouter, HTTPException, Request, status

from app.core import clock
from app.core.deps import CurrentUser, DbSession, StaffUser
from app.core.limiter import limiter, user_or_ip
from app.models.enums import Role
from app.schemas.checkin import (
    CheckinIn,
    CheckinOut,
    CheckinRequestIn,
    CurrentSessionOut,
    MarkIn,
    SessionDetailOut,
    SessionListItemOut,
    SessionPatch,
    TokenOut,
)
from app.services import checkin_service

router = APIRouter(tags=["checkin"])


def _student_only(user: CurrentUser) -> None:
    if user.role != Role.student:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Отмечаются только ученики")


# ── Ученик ──────────────────────────────────────────────────────────────


@router.get("/checkin/current", response_model=CurrentSessionOut)
def current(user: CurrentUser, db: DbSession):
    _student_only(user)
    return checkin_service.current_for_student(db, user)


@router.post("/checkin", response_model=CheckinOut)
@limiter.limit("20/minute", key_func=user_or_ip)
def check_in(request: Request, data: CheckinIn, user: CurrentUser, db: DbSession):
    _student_only(user)
    return checkin_service.check_in(db, user, data.token, data.participation)


@router.post("/checkin/request", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit("10/minute", key_func=user_or_ip)
def request_checkin(request: Request, data: CheckinRequestIn, user: CurrentUser, db: DbSession):
    _student_only(user)
    checkin_service.request_checkin(db, user, data.session_id, data.participation)


# ── Тренер ──────────────────────────────────────────────────────────────


@router.get("/admin/sessions", response_model=list[SessionListItemOut])
def list_sessions(_: StaffUser, db: DbSession, day: date | None = None):
    return checkin_service.list_sessions(db, day or clock.today())


@router.get("/admin/sessions/{session_id}", response_model=SessionDetailOut)
def session_detail(session_id: uuid.UUID, _: StaffUser, db: DbSession):
    return checkin_service.session_detail(db, session_id)


@router.patch("/admin/sessions/{session_id}", response_model=SessionDetailOut)
def patch_session(session_id: uuid.UUID, data: SessionPatch, _: StaffUser, db: DbSession):
    return checkin_service.patch_session(db, session_id, data)


@router.post("/admin/sessions/{session_id}/token", response_model=TokenOut)
def issue_token(session_id: uuid.UUID, _: StaffUser, db: DbSession):
    return checkin_service.issue_token(db, checkin_service.get_session(db, session_id))


@router.post("/admin/sessions/{session_id}/attendance", response_model=SessionDetailOut)
def mark(session_id: uuid.UUID, data: MarkIn, staff: StaffUser, db: DbSession):
    return checkin_service.mark(db, session_id, data.student_ids, data.participation, staff)


@router.delete("/admin/sessions/{session_id}/attendance/{student_id}", response_model=SessionDetailOut)
def unmark(session_id: uuid.UUID, student_id: uuid.UUID, _: StaffUser, db: DbSession):
    return checkin_service.unmark(db, session_id, student_id)


@router.post("/admin/sessions/{session_id}/requests/{student_id}/reject", response_model=SessionDetailOut)
def reject(session_id: uuid.UUID, student_id: uuid.UUID, staff: StaffUser, db: DbSession):
    return checkin_service.reject_request(db, session_id, student_id, staff)
