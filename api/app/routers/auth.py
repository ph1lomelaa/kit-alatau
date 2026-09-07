"""Роутер авторизации. HTTP и куки — здесь, бизнес-логика — в services."""

from fastapi import APIRouter, HTTPException, Request, Response, status

from app.core.config import settings
from app.core.deps import CurrentUser, DbSession
from app.core.limiter import limiter
from app.schemas.auth import (
    LoginRequest,
    MeResponse,
    RegisterRequest,
    StudentProfileOut,
    TokenResponse,
    UserOut,
)
from app.schemas.common import Message
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


def _set_refresh_cookie(response: Response, raw: str) -> None:
    response.set_cookie(
        key=settings.refresh_cookie_name,
        value=raw,
        httponly=True,           # JavaScript до токена не добирается
        secure=settings.cookie_secure,
        samesite="lax",
        domain=settings.cookie_domain,
        max_age=settings.refresh_token_ttl_days * 24 * 3600,
        path="/",
    )


def _token_response(access: str) -> TokenResponse:
    return TokenResponse(access_token=access, expires_in=settings.access_token_ttl_min * 60)


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit("10/hour")
def register(data: RegisterRequest, request: Request, response: Response, db: DbSession):
    user = auth_service.register_student(db, data)
    access, raw = auth_service.issue_tokens(db, user, request.headers.get("user-agent"))
    _set_refresh_cookie(response, raw)
    return _token_response(access)


@router.post("/login", response_model=TokenResponse)
@limiter.limit("10/minute")
def login(data: LoginRequest, request: Request, response: Response, db: DbSession):
    user = auth_service.authenticate(db, data.phone, data.password)
    access, raw = auth_service.issue_tokens(db, user, request.headers.get("user-agent"))
    _set_refresh_cookie(response, raw)
    return _token_response(access)


@router.post("/refresh", response_model=TokenResponse)
def refresh(request: Request, response: Response, db: DbSession):
    raw = request.cookies.get(settings.refresh_cookie_name)
    if not raw:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Нет refresh-токена"
        )
    access, new_raw, _ = auth_service.rotate_refresh(db, raw, request.headers.get("user-agent"))
    _set_refresh_cookie(response, new_raw)
    return _token_response(access)


@router.post("/logout", response_model=Message)
def logout(request: Request, response: Response, db: DbSession):
    raw = request.cookies.get(settings.refresh_cookie_name)
    if raw:
        auth_service.revoke_refresh(db, raw)
    response.delete_cookie(
        settings.refresh_cookie_name, path="/", domain=settings.cookie_domain
    )
    return Message(detail="Выход выполнен")


@router.get("/me", response_model=MeResponse)
def me(user: CurrentUser):
    profile = user.student_profile
    return MeResponse(
        user=UserOut.model_validate(user),
        profile=StudentProfileOut.model_validate(profile) if profile else None,
    )
