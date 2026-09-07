"""Проверка живости. Нужна оркестратору и мониторингу, не пользователю."""

from fastapi import APIRouter
from sqlalchemy import text

from app.core.config import settings
from app.core.deps import DbSession

router = APIRouter(tags=["service"])


@router.get("/health")
def health():
    return {"status": "ok", "env": settings.environment}


@router.get("/health/db")
def health_db(db: DbSession):
    db.execute(text("select 1"))
    return {"status": "ok", "database": "reachable"}
