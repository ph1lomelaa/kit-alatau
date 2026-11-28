"""Регистрация, вход, ротация refresh-токена.

Логика живёт здесь, а не в роутере: роутер отвечает только за HTTP.
"""

import uuid
from datetime import UTC, date, datetime

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.security import (
    create_access_token,
    hash_password,
    hash_refresh_token,
    new_refresh_token,
    verify_password,
)
from app.models.enums import Role
from app.models.progress import BeltRank, Promotion
from app.models.training import Discipline
from app.models.user import RefreshToken, StudentProfile, User
from app.schemas.auth import RegisterRequest
from app.services.progress_service import KIDS_MAX_AGE, age_on, resolve_current_belt

_BAD_CREDENTIALS = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED, detail="Неверный телефон или пароль"
)


def register_student(db: Session, data: RegisterRequest, *, google_sub: str | None = None) -> User:
    exists = db.scalar(select(User).where(User.phone == data.phone))
    if exists is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Пользователь с таким телефоном уже зарегистрирован",
        )
    if data.email and db.scalar(select(User).where(User.email == data.email)):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Эта почта уже используется"
        )

    now = datetime.now(UTC)
    today = clock.today()
    # Проверяем до создания пользователя: при ошибке в сессии не должно
    # остаться полузаписанного аккаунта.
    start = _starting_belt(db, data, today) if data.discipline_code else None

    user = User(
        role=Role.student,
        google_sub=google_sub,
        full_name=data.full_name.strip(),
        phone=data.phone,
        email=data.email,
        password_hash=hash_password(data.password),
        birth_date=data.birth_date,
        consent_at=now,
    )
    user.student_profile = StudentProfile(
        join_date=today,
        about=data.about,
        emergency_contact=data.emergency_contact,
    )
    db.add(user)
    if start is not None:
        db.flush()  # нужен user.id
        discipline, belt = start
        # Первая запись истории поясов — с неё считается время в поясе,
        # и по ней ученик числится в дисциплине.
        db.add(
            Promotion(
                student_id=user.id,
                discipline_id=discipline.id,
                from_belt_id=None,
                to_belt_id=belt.id,
                stripes=data.stripes,
                promoted_at=data.belt_since or today,
                awarded_by=None,
                self_reported=True,
                note="Уровень указан учеником при регистрации",
            )
        )
    db.commit()
    db.refresh(user)
    return user


def _starting_belt(
    db: Session, data: RegisterRequest, today: date
) -> tuple[Discipline, BeltRank]:
    def _bad(detail: str) -> HTTPException:
        return HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=detail)

    discipline = db.scalar(select(Discipline).where(Discipline.code == data.discipline_code))
    if discipline is None:
        raise _bad("Неизвестная дисциплина")
    belts = db.scalars(select(BeltRank).where(BeltRank.discipline_id == discipline.id)).all()

    if data.belt_code is None:
        current = resolve_current_belt(
            belts, [], birth_date=data.birth_date, join_date=today, today=today
        )
        if current is None:
            raise _bad("Для этой дисциплины не заведены пояса")
        belt = current.belt
    else:
        belt = next((b for b in belts if b.code == data.belt_code), None)
        if belt is None:
            raise _bad("Такого пояса в этой дисциплине нет")
        age = age_on(data.birth_date, today)
        has_kids_line = any(b.is_kids for b in belts)
        if age is not None and has_kids_line:
            if belt.is_kids and age > KIDS_MAX_AGE:
                raise _bad("Детский пояс — только до 15 лет")
            if not belt.is_kids and age <= KIDS_MAX_AGE:
                raise _bad("До 16 лет — детская линейка поясов")

    if data.stripes > belt.max_stripes:
        raise _bad(f"У этого пояса не больше {belt.max_stripes} страйпов")
    return discipline, belt


def authenticate(db: Session, phone: str, password: str) -> User:
    user = db.scalar(select(User).where(User.phone == phone))
    # Хеш проверяем даже когда пользователя нет: иначе разница во времени
    # ответа подскажет, какие телефоны зарегистрированы.
    if user is None:
        hash_password(password)
        raise _BAD_CREDENTIALS
    if not verify_password(password, user.password_hash):
        raise _BAD_CREDENTIALS
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Аккаунт отключён")
    return user


def issue_tokens(db: Session, user: User, user_agent: str | None = None) -> tuple[str, str]:
    """Возвращает (access, сырой refresh). Сырой refresh в БД не попадает."""
    raw, token_hash, expires_at = new_refresh_token()
    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=token_hash,
            issued_at=datetime.now(UTC),
            expires_at=expires_at,
            user_agent=(user_agent or "")[:255] or None,
        )
    )
    db.commit()
    return create_access_token(user.id, user.role.value), raw


def rotate_refresh(db: Session, raw_token: str, user_agent: str | None = None) -> tuple[str, str, User]:
    """Обменивает refresh на новую пару и гасит старый.

    Одноразовость важна: если токен утёк, повторное использование
    уже отозванного — сигнал, а не рабочий вход.
    """
    record = db.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == hash_refresh_token(raw_token))
    )
    now = datetime.now(UTC)
    if record is None or record.revoked_at is not None or record.expires_at <= now:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Сессия истекла, войдите заново"
        )

    record.revoked_at = now
    user = db.get(User, record.user_id)
    if user is None or not user.is_active:
        db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Аккаунт недоступен")

    access, new_raw = issue_tokens(db, user, user_agent)
    return access, new_raw, user


def revoke_refresh(db: Session, raw_token: str) -> None:
    record = db.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == hash_refresh_token(raw_token))
    )
    if record is not None and record.revoked_at is None:
        record.revoked_at = datetime.now(UTC)
        db.commit()


def revoke_all_for_user(db: Session, user_id: uuid.UUID) -> int:
    now = datetime.now(UTC)
    tokens = db.scalars(
        select(RefreshToken).where(
            RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None)
        )
    ).all()
    for token in tokens:
        token.revoked_at = now
    db.commit()
    return len(tokens)


def authenticate_google(db: Session, claims: dict, data) -> User:
    """Identify by Google's immutable subject; never auto-link matching email."""
    import secrets

    user = db.scalar(select(User).where(User.google_sub == claims["sub"]))
    if user is not None:
        if not user.is_active:
            raise HTTPException(status_code=403, detail="Аккаунт отключён")
        return user
    if not data.phone or not data.consent:
        raise HTTPException(status_code=428, detail="Укажите телефон и подтвердите согласие")
    # register_student checks phone/email conflicts and creates the student profile.
    registration = RegisterRequest(
        full_name=claims.get("name") or claims["email"].split("@")[0],
        phone=data.phone, email=claims["email"],
        password=secrets.token_urlsafe(48), consent=data.consent,
    )
    return register_student(db, registration, google_sub=claims["sub"])
