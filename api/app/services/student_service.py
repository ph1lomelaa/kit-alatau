"""Кабинет ученика: профиль, группы, расписание, история тренировок, абонемент."""

import uuid
from collections import defaultdict
from collections.abc import Sequence
from datetime import date, datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core import clock
from app.models.enums import MembershipStatus
from app.models.membership import Membership
from app.models.training import Group, GroupMember, ScheduleTemplate
from app.models.user import User
from app.schemas.public import DisciplineOut, ScheduleSlotOut
from app.schemas.student import (
    AttendanceItemOut,
    AttendanceMonthOut,
    MyGroupOut,
    MyScheduleOut,
    ProfileOut,
    ProfileUpdate,
)
from app.services import stats_service
from app.services.progress_service import age_on

# ── Профиль ─────────────────────────────────────────────────────────────


def profile_out(user: User, today: date | None = None) -> ProfileOut:
    profile = user.student_profile
    return ProfileOut(
        id=user.id,
        role=user.role,
        full_name=user.full_name,
        phone=user.phone,
        email=user.email,
        birth_date=user.birth_date,
        age=age_on(user.birth_date, today or clock.today()),
        join_date=profile.join_date if profile else None,
        about=profile.about if profile else None,
        emergency_contact=profile.emergency_contact if profile else None,
    )


def update_profile(db: Session, user: User, data: ProfileUpdate) -> ProfileOut:
    fields = data.model_dump(exclude_unset=True)
    profile = user.student_profile
    if profile is None and ({"about", "emergency_contact"} & fields.keys()):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="У этого аккаунта нет профиля ученика",
        )
    for name in ("full_name", "birth_date"):
        if name in fields:
            setattr(user, name, fields[name])
    for name in ("about", "emergency_contact"):
        if name in fields:
            setattr(profile, name, fields[name])
    db.commit()
    db.refresh(user)
    return profile_out(user)


# ── Группы и расписание ─────────────────────────────────────────────────


def active_groups(
    db: Session, student_ids: Sequence[uuid.UUID], today: date | None = None
) -> dict[uuid.UUID, list[tuple[GroupMember, Group]]]:
    """Текущие группы: вступил не позже сегодня и ещё не вышел."""
    today = today or clock.today()
    result: dict[uuid.UUID, list[tuple[GroupMember, Group]]] = {sid: [] for sid in student_ids}
    if not student_ids:
        return result
    rows = db.execute(
        select(GroupMember, Group)
        .join(Group, Group.id == GroupMember.group_id)
        .options(joinedload(Group.discipline))
        .where(
            GroupMember.student_id.in_(student_ids),
            GroupMember.joined_at <= today,
            (GroupMember.left_at.is_(None)) | (GroupMember.left_at >= today),
            Group.is_active.is_(True),
        )
        .order_by(Group.name)
    ).all()
    for member, group in rows:
        result[member.student_id].append((member, group))
    return result


def groups_out(db: Session, rows: Sequence[tuple[GroupMember, Group]]) -> list[MyGroupOut]:
    trainer_ids = {g.trainer_id for _, g in rows if g.trainer_id}
    trainers = (
        dict(db.execute(select(User.id, User.full_name).where(User.id.in_(trainer_ids))).all())
        if trainer_ids
        else {}
    )
    return [
        MyGroupOut(
            id=g.id,
            name=g.name,
            slug=g.slug,
            age_group=g.age_group,
            age_min=g.age_min,
            age_max=g.age_max,
            discipline=DisciplineOut.model_validate(g.discipline),
            joined_at=m.joined_at,
            trainer_name=trainers.get(g.trainer_id),
        )
        for m, g in rows
    ]


def my_groups(db: Session, user: User) -> list[MyGroupOut]:
    return groups_out(db, active_groups(db, [user.id])[user.id])


def schedule_slots(db: Session, group_ids: Sequence[uuid.UUID] | None = None) -> list[ScheduleSlotOut]:
    stmt = (
        select(ScheduleTemplate)
        .join(Group, Group.id == ScheduleTemplate.group_id)
        .options(joinedload(ScheduleTemplate.group).joinedload(Group.discipline))
        .where(ScheduleTemplate.is_active.is_(True), Group.is_active.is_(True))
        .order_by(ScheduleTemplate.weekday, ScheduleTemplate.start_time)
    )
    if group_ids is not None:
        stmt = stmt.where(ScheduleTemplate.group_id.in_(group_ids))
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


def my_schedule(db: Session, user: User) -> MyScheduleOut:
    """Ученик без групп видит всё расписание клуба — пусть выберет,
    куда прийти, — и фронт узнаёт об этом по has_groups=false."""
    group_ids = [g.id for _, g in active_groups(db, [user.id])[user.id]]
    if not group_ids:
        return MyScheduleOut(has_groups=False, slots=schedule_slots(db))
    return MyScheduleOut(has_groups=True, slots=schedule_slots(db, group_ids))


def set_groups(
    db: Session, student: User, group_ids: Sequence[uuid.UUID], today: date | None = None
) -> list[MyGroupOut]:
    """Заменяет набор текущих групп ученика.

    Из группы не удаляем, а закрываем членство вчерашним днём: прошлые
    тренировки этой группы должны остаться в статистике посещаемости.
    Запись, созданную сегодня же, удаляем — истории у неё ещё нет.
    """
    today = today or clock.today()
    wanted = set(group_ids)
    found = {
        g.id for g in db.scalars(
            select(Group).where(Group.id.in_(wanted), Group.is_active.is_(True))
        ).all()
    } if wanted else set()
    if missing := wanted - found:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Группы не найдены: " + ", ".join(sorted(str(g) for g in missing)),
        )

    rows = {
        m.group_id: m
        for m in db.scalars(select(GroupMember).where(GroupMember.student_id == student.id)).all()
    }
    for group_id, member in rows.items():
        is_active = member.joined_at <= today and (member.left_at is None or member.left_at >= today)
        if group_id in wanted:
            if not is_active:
                # У группы одна строка на ученика: повторное вступление
                # открывает новый период, прежний период теряется.
                member.joined_at = today
                member.left_at = None
        elif is_active:
            if member.joined_at >= today:
                db.delete(member)
            else:
                member.left_at = today - timedelta(days=1)
    for group_id in wanted - rows.keys():
        db.add(GroupMember(group_id=group_id, student_id=student.id, joined_at=today))
    db.commit()
    return groups_out(db, active_groups(db, [student.id], today)[student.id])


# ── История тренировок ──────────────────────────────────────────────────


def parse_month(month: str | None, today: date | None = None) -> tuple[date, date]:
    if month is None:
        first = (today or clock.today()).replace(day=1)
    else:
        try:
            year, mon = (int(p) for p in month.split("-"))
            first = date(year, mon, 1)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Месяц в формате YYYY-MM",
            ) from exc
    next_first = date(first.year + first.month // 12, first.month % 12 + 1, 1)
    return first, next_first - timedelta(days=1)


def attendance_month(
    db: Session, user: User, month: str | None = None, *, now: datetime | None = None
) -> AttendanceMonthOut:
    first, last = parse_month(month)
    visits = list(
        stats_service.collect_visits(db, [user.id], since=first, until=last, now=now)[user.id].values()
    )
    visits.sort(key=lambda v: v.session.starts_at, reverse=True)  # свежие сверху
    group_names = (
        dict(db.execute(
            select(Group.id, Group.name).where(Group.id.in_({v.session.group_id for v in visits}))
        ).all())
        if visits
        else {}
    )
    stats = stats_service.summarize(visits)
    return AttendanceMonthOut(
        month=first.strftime("%Y-%m"),
        items=[
            AttendanceItemOut(
                session_id=v.session.id,
                date=v.session.date,
                starts_at=v.session.starts_at,
                ends_at=v.session.ends_at,
                group_id=v.session.group_id,
                group_name=group_names.get(v.session.group_id, ""),
                status="present" if v.present else "absent",
                status_label="Присутствовал" if v.present else "Пропуск",
                participation=v.attendance.participation if v.attendance else None,
                is_late=bool(v.attendance and v.attendance.is_late),
                checked_in_at=v.attendance.checked_in_at if v.attendance else None,
            )
            for v in visits
        ],
        present=stats.present,
        absent=stats.absent,
        total=stats.total,
        attendance_pct=stats.attendance_pct,
        training_hours=stats.hours,
    )


# ── Абонемент ───────────────────────────────────────────────────────────


def membership_summary(
    db: Session, student_ids: Sequence[uuid.UUID], today: date | None = None
) -> dict[uuid.UUID, tuple[str, date | None]]:
    """{ученик: (active | expired | none, дата окончания)}.

    active — абонемент со статусом active, и сегодня внутри его срока;
    expired — был абонемент, начавшийся не позже сегодня, но действующего нет
    (сюда же попадают замороженные и отменённые);
    none — абонементов не было (или есть только будущие).
    """
    today = today or clock.today()
    by_student: dict[uuid.UUID, list[Membership]] = defaultdict(list)
    if student_ids:
        for m in db.scalars(select(Membership).where(Membership.student_id.in_(student_ids))).all():
            by_student[m.student_id].append(m)

    result: dict[uuid.UUID, tuple[str, date | None]] = {}
    for sid in student_ids:
        items = by_student[sid]
        active = [
            m for m in items
            if m.status == MembershipStatus.active and m.starts_at <= today <= m.ends_at
        ]
        started = [m for m in items if m.starts_at <= today]
        if active:
            result[sid] = ("active", max(m.ends_at for m in active))
        elif started:
            result[sid] = ("expired", max(m.ends_at for m in started))
        else:
            result[sid] = ("none", None)
    return result
