"""Посещаемость и часы на татами.

Одна точка сбора данных на весь проект: история тренировок в кабинете,
критерии аттестации и список спортсменов считаются из одного и того же
набора «визитов», чтобы цифры в разных экранах не расходились.

Правила счёта:
- ожидаемая тренировка — сессия группы ученика, которая уже закончилась,
  не отменена и попадает в период членства в группе (joined_at … left_at);
- отметка на сессии чужой группы тоже засчитывается — и в «был», и в «всего»;
- наблюдатель (травма) — присутствовал, но часы на татами ему не идут;
- процент посещаемости = присутствовал / всего; если тренировок не было — None.
"""

import uuid
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date, datetime

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core import clock
from app.models.attendance import Attendance
from app.models.enums import Participation, SessionStatus
from app.models.training import ClassSession, Group, GroupMember


@dataclass
class Visit:
    session: ClassSession
    attendance: Attendance | None

    @property
    def present(self) -> bool:
        return self.attendance is not None


@dataclass(frozen=True)
class VisitStats:
    present: int
    total: int
    hours: float

    @property
    def absent(self) -> int:
        return self.total - self.present

    @property
    def attendance_pct(self) -> float | None:
        if self.total == 0:
            return None
        return round(self.present * 100 / self.total, 1)


def summarize(visits: Iterable[Visit]) -> VisitStats:
    present = total = 0
    seconds = 0.0
    for v in visits:
        total += 1
        if v.attendance is None:
            continue
        present += 1
        if v.attendance.participation == Participation.training:
            seconds += (v.session.ends_at - v.session.starts_at).total_seconds()
    return VisitStats(present=present, total=total, hours=round(seconds / 3600, 1))


def collect_visits(
    db: Session,
    student_ids: Sequence[uuid.UUID],
    *,
    discipline_id: uuid.UUID | None = None,
    since: date | None = None,
    until: date | None = None,
    now: datetime | None = None,
) -> dict[uuid.UUID, dict[uuid.UUID, Visit]]:
    """{ученик: {сессия: визит}} за период. Границы дат включительные."""
    result: dict[uuid.UUID, dict[uuid.UUID, Visit]] = {sid: {} for sid in student_ids}
    if not student_ids:
        return result
    now = now or clock.now()

    def _filters(stmt):
        stmt = stmt.where(ClassSession.status != SessionStatus.cancelled)
        if discipline_id is not None:
            stmt = stmt.join(Group, Group.id == ClassSession.group_id).where(
                Group.discipline_id == discipline_id
            )
        if since is not None:
            stmt = stmt.where(ClassSession.date >= since)
        if until is not None:
            stmt = stmt.where(ClassSession.date <= until)
        return stmt

    expected = _filters(
        select(GroupMember.student_id, ClassSession)
        .join(ClassSession, ClassSession.group_id == GroupMember.group_id)
        .where(
            GroupMember.student_id.in_(student_ids),
            ClassSession.ends_at <= now,
            ClassSession.date >= GroupMember.joined_at,
            or_(GroupMember.left_at.is_(None), ClassSession.date <= GroupMember.left_at),
        )
    )
    for student_id, session in db.execute(expected).all():
        result[student_id].setdefault(session.id, Visit(session=session, attendance=None))

    attended = _filters(
        select(Attendance, ClassSession)
        .join(ClassSession, ClassSession.id == Attendance.session_id)
        .where(Attendance.student_id.in_(student_ids))
    )
    for attendance, session in db.execute(attended).all():
        result[attendance.student_id][session.id] = Visit(session=session, attendance=attendance)

    return result


def visit_stats(
    db: Session,
    student_ids: Sequence[uuid.UUID],
    **kwargs,
) -> dict[uuid.UUID, VisitStats]:
    visits = collect_visits(db, student_ids, **kwargs)
    return {sid: summarize(v.values()) for sid, v in visits.items()}
