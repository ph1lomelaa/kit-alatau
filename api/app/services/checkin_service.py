"""Чек-ин: занятия из расписания, QR-токены, отметки, запросы «камера не работает».

Правила:
- занятия генерируются из шаблонов расписания на N дней вперёд; повторная
  генерация ничего не дублирует (ключ — шаблон + дата), перенесённое или
  отменённое занятие не пересоздаётся;
- QR — ссылка с токеном; экран тренера берёт новый токен каждые 20 с,
  токен живёт 40 с; в базе — только HMAC токена;
- отметиться можно за 30 минут до начала и до конца занятия; позже
  10 минут от начала — опоздание;
- отметка в чужой группе допустима (гость из другой группы) и считается
  в статистике так же, как своя (см. stats_service);
- истёкший абонемент не блокирует вход: has_debt = True.
"""

import hashlib
import hmac
import secrets
import uuid
from datetime import date, datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.core import clock
from app.core.config import settings
from app.models.attendance import Attendance, CheckinRequest, CheckinToken
from app.models.enums import CheckinMethod, CheckinRequestStatus, Participation, Role, SessionStatus
from app.models.training import ClassSession, Group, GroupMember, ScheduleTemplate
from app.models.user import User
from app.schemas.checkin import (
    CheckinOut,
    CurrentSessionOut,
    MyCheckinOut,
    RequestItemOut,
    RosterItemOut,
    SessionBriefOut,
    SessionDetailOut,
    SessionListItemOut,
    SessionPatch,
    TokenOut,
)
from app.services import student_service


def _err(code: int, detail: str) -> HTTPException:
    return HTTPException(status_code=code, detail=detail)


# ── Занятия ─────────────────────────────────────────────────────────────


def ensure_sessions(db: Session, start: date | None = None, days: int | None = None) -> int:
    """Создать недостающие занятия на [start, start + days). Возвращает, сколько создано."""
    start = start or clock.today()
    days = settings.sessions_ahead_days if days is None else days
    end = start + timedelta(days=days)

    templates = db.scalars(
        select(ScheduleTemplate)
        .join(Group, Group.id == ScheduleTemplate.group_id)
        .where(ScheduleTemplate.is_active.is_(True), Group.is_active.is_(True))
    ).all()
    if not templates:
        return 0

    existing = db.execute(
        select(ClassSession.template_id, ClassSession.date, ClassSession.group_id, ClassSession.starts_at)
        .where(ClassSession.date >= start, ClassSession.date < end)
    ).all()
    by_template = {(t, d) for t, d, _, _ in existing if t is not None}
    by_slot = {(g, s) for _, _, g, s in existing}

    created = 0
    for day in (start + timedelta(days=i) for i in range(days)):
        for t in templates:
            if t.weekday != day.weekday() or (t.id, day) in by_template:
                continue
            starts = datetime.combine(day, t.start_time, tzinfo=clock.CLUB_TZ)
            if (t.group_id, starts) in by_slot:
                continue
            db.add(
                ClassSession(
                    template_id=t.id,
                    group_id=t.group_id,
                    date=day,
                    starts_at=starts,
                    ends_at=starts + timedelta(minutes=t.duration_min),
                    trainer_id=t.trainer_id,
                    status=SessionStatus.planned,
                )
            )
            by_slot.add((t.group_id, starts))
            created += 1
    if created:
        try:
            db.commit()
        except IntegrityError:  # параллельный запрос успел создать те же занятия
            db.rollback()
            return 0
    return created


def _window(s: ClassSession) -> tuple[datetime, datetime]:
    return s.starts_at - timedelta(minutes=settings.checkin_open_before_min), s.ends_at


def is_now(s: ClassSession, now: datetime | None = None) -> bool:
    now = now or clock.now()
    opens, closes = _window(s)
    return s.status != SessionStatus.cancelled and opens <= now <= closes


def _brief(s: ClassSession) -> SessionBriefOut:
    return SessionBriefOut(
        id=s.id,
        group_id=s.group_id,
        group_name=s.group.name,
        discipline_name=s.group.discipline.name,
        starts_at=s.starts_at,
        ends_at=s.ends_at,
        status=s.status,
        note=s.note,
    )


def get_session(db: Session, session_id: uuid.UUID) -> ClassSession:
    s = db.scalar(
        select(ClassSession)
        .options(joinedload(ClassSession.group).joinedload(Group.discipline))
        .where(ClassSession.id == session_id)
    )
    if s is None:
        raise _err(status.HTTP_404_NOT_FOUND, "Занятие не найдено")
    return s


def _attendance_out(a: Attendance) -> MyCheckinOut:
    return MyCheckinOut(
        participation=a.participation, is_late=a.is_late, checked_in_at=a.checked_in_at, method=a.method
    )


# ── QR-токены ───────────────────────────────────────────────────────────


def _hash(token: str) -> str:
    return hmac.new(settings.checkin_secret.encode(), token.encode(), hashlib.sha256).hexdigest()


def issue_token(db: Session, session: ClassSession) -> TokenOut:
    if session.status == SessionStatus.cancelled:
        raise _err(status.HTTP_409_CONFLICT, "Занятие отменено")
    now = clock.now()
    if now > session.ends_at:
        raise _err(status.HTTP_409_CONFLICT, "Занятие уже закончилось")
    token = secrets.token_urlsafe(18)
    expires = now + timedelta(seconds=settings.checkin_token_ttl_sec)
    db.add(CheckinToken(session_id=session.id, token_hash=_hash(token), issued_at=now, expires_at=expires))
    if session.status == SessionStatus.planned:
        session.status = SessionStatus.open
    # Протухшие токены больше не нужны — чистим попутно, без фоновых задач.
    db.execute(delete(CheckinToken).where(CheckinToken.expires_at < now - timedelta(hours=1)))
    db.commit()
    return TokenOut(token=token, expires_at=expires, rotate_sec=settings.checkin_rotate_sec)


# ── Отметка ─────────────────────────────────────────────────────────────


def _has_debt(db: Session, student_id: uuid.UUID) -> bool:
    state, _ = student_service.membership_summary(db, [student_id])[student_id]
    return state == "expired"


def _create_attendance(
    db: Session,
    session: ClassSession,
    student_id: uuid.UUID,
    *,
    method: CheckinMethod,
    participation: Participation,
    marked_by: uuid.UUID | None,
    now: datetime,
) -> Attendance:
    a = Attendance(
        session_id=session.id,
        student_id=student_id,
        checked_in_at=now,
        method=method,
        participation=participation,
        is_late=now > session.starts_at + timedelta(minutes=settings.checkin_late_after_min),
        has_debt=_has_debt(db, student_id),
        marked_by=marked_by,
    )
    db.add(a)
    # Запрос «камера не работает» по этому занятию больше не нужен.
    req = db.scalar(
        select(CheckinRequest).where(
            CheckinRequest.session_id == session.id, CheckinRequest.student_id == student_id
        )
    )
    if req is not None and req.status == CheckinRequestStatus.pending:
        req.status = CheckinRequestStatus.approved
        req.resolved_by = marked_by
    return a


def check_in(db: Session, student: User, token: str, participation: Participation) -> CheckinOut:
    now = clock.now()
    row = db.scalar(select(CheckinToken).where(CheckinToken.token_hash == _hash(token)))
    if row is None:
        raise _err(status.HTTP_404_NOT_FOUND, "Код не распознан. Отсканируйте QR на экране тренера")
    if row.expires_at < now:
        raise _err(status.HTTP_410_GONE, "Код устарел — отсканируйте QR ещё раз")
    session = get_session(db, row.session_id)
    if not is_now(session, now):
        raise _err(status.HTTP_409_CONFLICT, "Отметка на это занятие сейчас закрыта")

    existing = db.scalar(
        select(Attendance).where(Attendance.session_id == session.id, Attendance.student_id == student.id)
    )
    if existing is not None:
        return CheckinOut(session=_brief(session), attendance=_attendance_out(existing), already=True,
                          has_debt=existing.has_debt)

    a = _create_attendance(db, session, student.id, method=CheckinMethod.qr,
                           participation=participation, marked_by=None, now=now)
    row.used_count += 1
    try:
        db.commit()
    except IntegrityError:  # двойной тап: вторая отметка упёрлась в уникальность
        db.rollback()
        a = db.scalar(
            select(Attendance).where(Attendance.session_id == session.id, Attendance.student_id == student.id)
        )
        return CheckinOut(session=_brief(session), attendance=_attendance_out(a), already=True,
                          has_debt=a.has_debt)
    return CheckinOut(session=_brief(session), attendance=_attendance_out(a), already=False, has_debt=a.has_debt)


def _student_sessions(db: Session, student: User, day: date) -> list[ClassSession]:
    group_ids = [g.id for _, g in student_service.active_groups(db, [student.id], day)[student.id]]
    if not group_ids:
        return []
    return list(
        db.scalars(
            select(ClassSession)
            .options(joinedload(ClassSession.group).joinedload(Group.discipline))
            .where(ClassSession.group_id.in_(group_ids), ClassSession.date == day,
                   ClassSession.status != SessionStatus.cancelled)
            .order_by(ClassSession.starts_at)
        ).all()
    )


def current_for_student(db: Session, student: User) -> CurrentSessionOut:
    """Занятие, на которое ученик может отметиться сейчас, иначе — ближайшее сегодня."""
    now = clock.now()
    today = clock.today()
    ensure_sessions(db, today)
    sessions = _student_sessions(db, student, today)
    open_now = [s for s in sessions if is_now(s, now)]
    upcoming = [s for s in sessions if _window(s)[0] > now]
    s = open_now[0] if open_now else (upcoming[0] if upcoming else None)
    if s is None:
        return CurrentSessionOut(session=None, can_check_in=False, opens_at=None, attendance=None, request=None)

    a = db.scalar(select(Attendance).where(Attendance.session_id == s.id, Attendance.student_id == student.id))
    req = db.scalar(
        select(CheckinRequest).where(CheckinRequest.session_id == s.id, CheckinRequest.student_id == student.id)
    )
    req_state = req.status.value if req is not None and req.status != CheckinRequestStatus.approved else None
    return CurrentSessionOut(
        session=_brief(s),
        can_check_in=bool(open_now),
        opens_at=_window(s)[0],
        attendance=_attendance_out(a) if a else None,
        request=req_state,  # type: ignore[arg-type]
    )


def request_checkin(db: Session, student: User, session_id: uuid.UUID, participation: Participation) -> None:
    session = get_session(db, session_id)
    if not is_now(session):
        raise _err(status.HTTP_409_CONFLICT, "Отметка на это занятие сейчас закрыта")
    member_groups = {g.id for _, g in student_service.active_groups(db, [student.id])[student.id]}
    if session.group_id not in member_groups:
        raise _err(status.HTTP_403_FORBIDDEN, "Это занятие не вашей группы — попросите тренера отметить вас")
    if db.scalar(select(Attendance.id).where(Attendance.session_id == session.id,
                                             Attendance.student_id == student.id)):
        raise _err(status.HTTP_409_CONFLICT, "Вы уже отмечены")
    req = db.scalar(
        select(CheckinRequest).where(CheckinRequest.session_id == session.id,
                                     CheckinRequest.student_id == student.id)
    )
    if req is None:
        db.add(CheckinRequest(session_id=session.id, student_id=student.id, participation=participation))
    else:  # повторная просьба после отказа — снова в очередь
        req.status = CheckinRequestStatus.pending
        req.participation = participation
        req.resolved_by = None
    db.commit()


# ── Тренер ──────────────────────────────────────────────────────────────


def _expected(db: Session, sessions: list[ClassSession]) -> dict[uuid.UUID, set[uuid.UUID]]:
    """Члены группы на дату занятия — кого ждём."""
    if not sessions:
        return {}
    group_ids = {s.group_id for s in sessions}
    rows = db.execute(
        select(GroupMember.group_id, GroupMember.student_id, GroupMember.joined_at, GroupMember.left_at)
        .join(User, User.id == GroupMember.student_id)
        .where(GroupMember.group_id.in_(group_ids), User.is_active.is_(True))
    ).all()
    result: dict[uuid.UUID, set[uuid.UUID]] = {}
    for s in sessions:
        result[s.id] = {
            sid for gid, sid, joined, left in rows
            if gid == s.group_id and joined <= s.date and (left is None or left >= s.date)
        }
    return result


def list_sessions(db: Session, day: date) -> list[SessionListItemOut]:
    ensure_sessions(db, min(day, clock.today()))
    sessions = list(
        db.scalars(
            select(ClassSession)
            .options(joinedload(ClassSession.group).joinedload(Group.discipline))
            .where(ClassSession.date == day)
            .order_by(ClassSession.starts_at, ClassSession.id)
        ).all()
    )
    ids = [s.id for s in sessions]
    present = dict(
        db.execute(
            select(Attendance.session_id, func.count()).where(Attendance.session_id.in_(ids))
            .group_by(Attendance.session_id)
        ).all()
    ) if ids else {}
    pending = dict(
        db.execute(
            select(CheckinRequest.session_id, func.count())
            .where(CheckinRequest.session_id.in_(ids), CheckinRequest.status == CheckinRequestStatus.pending)
            .group_by(CheckinRequest.session_id)
        ).all()
    ) if ids else {}
    expected = _expected(db, sessions)
    now = clock.now()
    return [
        SessionListItemOut(
            **_brief(s).model_dump(),
            present=present.get(s.id, 0),
            expected=len(expected[s.id]),
            pending_requests=pending.get(s.id, 0),
            is_now=is_now(s, now),
        )
        for s in sessions
    ]


def session_detail(db: Session, session_id: uuid.UUID) -> SessionDetailOut:
    s = get_session(db, session_id)
    expected = _expected(db, [s])[s.id]
    attendance = {a.student_id: a for a in db.scalars(select(Attendance).where(Attendance.session_id == s.id))}
    requests = db.scalars(
        select(CheckinRequest).where(CheckinRequest.session_id == s.id,
                                     CheckinRequest.status == CheckinRequestStatus.pending)
        .order_by(CheckinRequest.created_at)
    ).all()
    ids = expected | set(attendance) | {r.student_id for r in requests}
    users = {u.id: u for u in db.scalars(select(User).where(User.id.in_(ids)))} if ids else {}
    memberships = student_service.membership_summary(db, list(ids)) if ids else {}

    roster = [
        RosterItemOut(
            student_id=uid,
            full_name=users[uid].full_name,
            in_group=uid in expected,
            membership_status=memberships[uid][0],  # type: ignore[arg-type]
            attendance=_attendance_out(attendance[uid]) if uid in attendance else None,
            has_debt=attendance[uid].has_debt if uid in attendance else memberships[uid][0] == "expired",
        )
        for uid in expected | set(attendance)
    ]
    # Сначала не отмеченные (их надо отметить), потом пришедшие; внутри — по имени.
    roster.sort(key=lambda r: (r.attendance is not None, r.full_name))
    return SessionDetailOut(
        session=_brief(s),
        is_now=is_now(s),
        roster=roster,
        requests=[
            RequestItemOut(student_id=r.student_id, full_name=users[r.student_id].full_name,
                           participation=r.participation, created_at=r.created_at)
            for r in requests
        ],
    )


def mark(db: Session, session_id: uuid.UUID, student_ids: list[uuid.UUID], participation: Participation,
         staff: User) -> SessionDetailOut:
    """Ручная (один) или массовая (несколько) отметка. Уже отмеченному меняем участие."""
    s = get_session(db, session_id)
    if s.status == SessionStatus.cancelled:
        raise _err(status.HTTP_409_CONFLICT, "Занятие отменено")
    found = set(db.scalars(select(User.id).where(User.id.in_(student_ids), User.role == Role.student)))
    if missing := set(student_ids) - found:
        raise _err(status.HTTP_422_UNPROCESSABLE_ENTITY, f"Ученики не найдены: {len(missing)}")
    existing = {a.student_id: a for a in db.scalars(
        select(Attendance).where(Attendance.session_id == s.id, Attendance.student_id.in_(student_ids))
    )}
    now = clock.now()
    # Отмечают часто после тренировки — тогда отметка ставится временем начала
    # занятия: человек был с начала, «опоздания» нет.
    when = s.starts_at if now > s.ends_at else now
    method = CheckinMethod.manual if len(student_ids) == 1 else CheckinMethod.mass
    for sid in dict.fromkeys(student_ids):
        if sid in existing:
            existing[sid].participation = participation
            continue
        _create_attendance(db, s, sid, method=method, participation=participation,
                           marked_by=staff.id, now=when)
    if s.status == SessionStatus.planned:
        s.status = SessionStatus.open
    db.commit()
    return session_detail(db, s.id)


def unmark(db: Session, session_id: uuid.UUID, student_id: uuid.UUID) -> SessionDetailOut:
    s = get_session(db, session_id)
    db.execute(delete(Attendance).where(Attendance.session_id == s.id, Attendance.student_id == student_id))
    db.commit()
    return session_detail(db, s.id)


def reject_request(db: Session, session_id: uuid.UUID, student_id: uuid.UUID, staff: User) -> SessionDetailOut:
    req = db.scalar(select(CheckinRequest).where(CheckinRequest.session_id == session_id,
                                                 CheckinRequest.student_id == student_id))
    if req is None:
        raise _err(status.HTTP_404_NOT_FOUND, "Запроса нет")
    req.status = CheckinRequestStatus.rejected
    req.resolved_by = staff.id
    db.commit()
    return session_detail(db, session_id)


def patch_session(db: Session, session_id: uuid.UUID, data: SessionPatch) -> SessionDetailOut:
    s = get_session(db, session_id)
    if data.status is not None:
        s.status = SessionStatus(data.status)
    if data.starts_at is not None or data.duration_min is not None:
        duration = data.duration_min or int((s.ends_at - s.starts_at).total_seconds() // 60)
        starts = data.starts_at or s.starts_at
        s.starts_at = starts
        s.ends_at = starts + timedelta(minutes=duration)
        s.date = starts.astimezone(clock.CLUB_TZ).date()
    if "note" in data.model_fields_set:
        s.note = data.note or None
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise _err(status.HTTP_409_CONFLICT, "У группы уже есть занятие в это время") from None
    return session_detail(db, s.id)

