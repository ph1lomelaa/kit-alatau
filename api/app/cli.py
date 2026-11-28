"""Консольные команды администрирования.

Первый владелец создаётся только отсюда: эндпоинта «стать владельцем» нет
и быть не должно — иначе владельцем стал бы тот, кто первым до него доберётся.
Дальше владелец заводит тренеров через POST /admin/staff.

    docker compose run --rm api python -m app.cli create-owner \\
        --phone +77011234567 --name "Имя Фамилия"

Пароль спросит интерактивно. Флаг --password тоже есть, но так пароль
остаётся в истории shell — годится только для локальной разработки.
"""

import argparse
import getpass
import sys
from collections.abc import Sequence

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.db import SessionLocal
from app.models.enums import Role
from app.schemas.auth import _normalize_phone
from app.services.admin_service import create_staff


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    sub = parser.add_subparsers(dest="command", required=True)
    owner = sub.add_parser("create-owner", help="Создать владельца клуба")
    owner.add_argument("--phone", required=True)
    owner.add_argument("--name", required=True)
    owner.add_argument("--email")
    owner.add_argument("--password", help="Если не указан — будет запрошен")
    gen = sub.add_parser("generate-sessions", help="Создать занятия из расписания на N дней вперёд")
    gen.add_argument("--days", type=int, default=settings.sessions_ahead_days)
    return parser


def run(argv: Sequence[str], db: Session) -> int:
    args = _parser().parse_args(argv)

    if args.command == "generate-sessions":
        from app.services.checkin_service import ensure_sessions

        created = ensure_sessions(db, days=args.days)
        print(f"Создано занятий: {created}")
        return 0

    try:
        phone = _normalize_phone(args.phone)
    except ValueError as exc:
        print(f"Ошибка: {exc}", file=sys.stderr)
        return 2

    password = args.password or getpass.getpass("Пароль: ")
    if len(password) < settings.password_min_length:
        print(f"Ошибка: пароль не короче {settings.password_min_length} символов", file=sys.stderr)
        return 2

    try:
        user = create_staff(
            db, role=Role.owner, full_name=args.name, phone=phone, password=password,
            email=args.email,
        )
    except HTTPException as exc:
        print(f"Ошибка: {exc.detail}", file=sys.stderr)
        return 1

    print(f"Владелец создан: {user.full_name}, {user.phone}, id={user.id}")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    db = SessionLocal()
    try:
        return run(sys.argv[1:] if argv is None else argv, db)
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
