"""Точка входа FastAPI."""

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from app.core.config import settings
from app.core.limiter import limiter
from app.routers import admin, auth, checkin, health, me, public

app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description=(
        "API клуба Kazakhstan Top Team: витрина, кабинет ученика, панель тренера.\n\n"
        "Спринт 2: кабинет ученика (профиль, пояс и путь к следующему, группы, "
        "расписание, история тренировок) и основа панели тренера."
    ),
    docs_url="/docs",
    openapi_url="/openapi.json",
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(SlowAPIMiddleware)

# Куки с refresh-токеном ходят кросс-доменно, поэтому allow_credentials
# обязателен, а список origin — точечный, без «*».
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(auth.router)
app.include_router(public.router)
app.include_router(me.router)
app.include_router(admin.router)
app.include_router(checkin.router)


@app.exception_handler(ValueError)
async def value_error_handler(_: Request, exc: ValueError) -> JSONResponse:
    return JSONResponse(status_code=422, content={"detail": str(exc)})


@app.get("/", include_in_schema=False)
def root():
    return {"name": settings.app_name, "docs": "/docs"}
