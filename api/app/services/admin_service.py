"""Панель тренера: персонал и спортсмены."""

import re
import secrets
import uuid
from types import SimpleNamespace
from datetime import UTC, date, datetime

from fastapi import HTTPException, status
from sqlalchemy import exists, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core import clock
from app.core.security import hash_password
from app.models.attendance import Attendance
from app.models.enums import Role
from app.models.progress import Promotion
from app.models.training import ClassSession, GroupMember
from app.models.user import User
from app.schemas.admin import (
    BeltSet,
    StudentCreate,
    StudentCreatedOut,
    BeltBadgeOut,
    StudentCardOut,
    StudentListItemOut,
    StudentListOut,
)
from app.schemas.student import GroupBriefOut, ProgressOut
from app.services import auth_service, progress_service, stats_service, student_service


def create_staff(
    db: Session,
    *,
    role: Role,
    full_name: str,
    phone: str,
    password: str,
    email: str | None = None,
) -> User:
    """Тренер или владелец. Профиля ученика у персонала нет."""
    if role == Role.student:
        raise ValueError("create_staff создаёт только персонал")
    if db.scalar(select(User).where(User.phone == phone)) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Пользователь с таким телефоном уже зарегистрирован",
        )
    if email and db.scalar(select(User).where(User.email == email)) is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Эта почта уже используется")

    user = User(
        role=role,
        full_name=full_name.strip(),
        phone=phone,
        email=email,
        password_hash=hash_password(password),
        consent_at=datetime.now(UTC),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def get_student(db: Session, student_id: uuid.UUID) -> User:
    user = db.get(User, student_id)
    if user is None or user.role != Role.student:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Спортсмен не найден")
    return user


def _like(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def list_students(
    db: Session,
    *,
    q: str | None = None,
    group_id: uuid.UUID | None = None,
    limit: int = 50,
    offset: int = 0,
) -> StudentListOut:
    today = clock.today()
    stmt = select(User).where(User.role == Role.student)

    if q and q.strip():
        q = q.strip()
        conditions = [User.full_name.ilike(_like(q), escape="\\")]
        digits = re.sub(r"\D", "", q)
        if len(digits) >= 3:
            conditions.append(User.phone.contains(digits, autoescape=True))
        stmt = stmt.where(or_(*conditions))

    if group_id is not None:
        stmt = stmt.where(
            exists().where(
                GroupMember.student_id == User.id,
                GroupMember.group_id == group_id,
                GroupMember.joined_at <= today,
                (GroupMember.left_at.is_(None)) | (GroupMember.left_at >= today),
            )
        )

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    users = db.scalars(
        stmt.options(selectinload(User.student_profile))
        .order_by(User.full_name, User.id)
        .limit(limit)
        .offset(offset)
    ).all()
    ids = [u.id for u in users]

    belts = progress_service.resolve_belts(db, users, today=today)
    groups = student_service.active_groups(db, ids, today)
    stats = stats_service.visit_stats(db, ids)
    memberships = student_service.membership_summary(db, ids, today)
    last_visits = _last_visits(db, ids)

    items = []
    for u in users:
        state, ends_at = memberships[u.id]
        items.append(
            StudentListItemOut(
                id=u.id,
                full_name=u.full_name,
                phone=u.phone,
                birth_date=u.birth_date,
                age=progress_service.age_on(u.birth_date, today),
                is_active=u.is_active,
                belts=[
                    BeltBadgeOut(
                        discipline_code=d.code,
                        discipline_name=d.name,
                        belt_code=cb.belt.code,
                        belt_name=cb.belt.name,
                        color_hex=cb.belt.color_hex,
                        stripes=cb.stripes,
                        max_stripes=cb.belt.max_stripes,
                        is_default=cb.is_default,
                        self_reported=cb.self_reported,
                    )
                    for d, cb in belts[u.id]
                ],
                groups=[GroupBriefOut.model_validate(g) for _, g in groups[u.id]],
                training_hours=stats[u.id].hours,
                attendance_pct=stats[u.id].attendance_pct,
                membership_status=state,
                membership_ends_at=ends_at,
                last_visit_at=last_visits.get(u.id),
            )
        )
    return StudentListOut(total=total, items=items)


def _last_visits(db: Session, ids: list[uuid.UUID]) -> dict[uuid.UUID, date]:
    if not ids:
        return {}
    rows = db.execute(
        select(Attendance.student_id, func.max(ClassSession.starts_at))
        .join(ClassSession, ClassSession.id == Attendance.session_id)
        .where(Attendance.student_id.in_(ids))
        .group_by(Attendance.student_id)
    ).all()
    return {sid: ts.astimezone(clock.CLUB_TZ).date() for sid, ts in rows}


def student_card(db: Session, student_id: uuid.UUID) -> StudentCardOut:
    student = get_student(db, student_id)
    stats = stats_service.visit_stats(db, [student.id])[student.id]
    state, ends_at = student_service.membership_summary(db, [student.id])[student.id]
    return StudentCardOut(
        profile=student_service.profile_out(student),
        is_active=student.is_active,
        groups=student_service.my_groups(db, student),
        progress=progress_service.progress_for_student(db, student),
        training_hours=stats.hours,
        attendance_pct=stats.attendance_pct,
        membership_status=state,
        membership_ends_at=ends_at,
    )


def _temp_password() -> str:
    """8 цифр: легко продиктовать в зале, ученик сменит после входа."""
    return "".join(secrets.choice("0123456789") for _ in range(8))


def create_student(db: Session, data: StudentCreate, staff: User) -> StudentCreatedOut:
    temp = None if data.password else _temp_password()
    student = auth_service.register_student(db, data.model_copy(update={"password": data.password or temp}))

    # Пояс указал тренер, а не ученик со слов — пометка «проверить» не нужна.
    for p in db.scalars(select(Promotion).where(Promotion.student_id == student.id)).all():
        p.self_reported = False
        p.awarded_by = staff.id
        p.note = "Указан тренером при добавлении"
    db.commit()

    if data.group_ids:
        student_service.set_groups(db, student, data.group_ids)
    return StudentCreatedOut(id=student.id, temp_password=temp)


def set_belt(db: Session, student: User, data: BeltSet, staff: User) -> list[ProgressOut]:
    """Поправить или подтвердить текущий пояс.

    Если последний пояс в дисциплине указан учеником сам — правим эту же запись
    и снимаем пометку: история не обрастает «исправлениями». Иначе добавляем
    новую запись, как при аттестации.
    """
    today = clock.today()
    discipline, belt = auth_service._starting_belt(  # noqa: SLF001 — общая проверка пояса
        db,
        SimpleNamespace(
            discipline_code=data.discipline_code,
            belt_code=data.belt_code,
            stripes=data.stripes,
            birth_date=student.birth_date,
        ),
        today,
    )
    last = db.scalar(
        select(Promotion)
        .where(Promotion.student_id == student.id, Promotion.discipline_id == discipline.id)
        .order_by(Promotion.promoted_at.desc(), Promotion.created_at.desc())
        .limit(1)
    )
    if last is not None and last.self_reported:
        last.to_belt_id = belt.id
        last.stripes = data.stripes
        last.promoted_at = data.belt_since or last.promoted_at
        last.self_reported = False
        last.edited_by = staff.id
    else:
        db.add(
            Promotion(
                student_id=student.id,
                discipline_id=discipline.id,
                from_belt_id=last.to_belt_id if last else None,
                to_belt_id=belt.id,
                stripes=data.stripes,
                promoted_at=data.belt_since or today,
                awarded_by=staff.id,
            )
        )
    db.commit()
    db.expire_all()
    return progress_service.progress_for_student(db, student)
