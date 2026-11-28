"""Рейт-лимит. Отдельный модуль, чтобы роутеры не импортировали main."""

from fastapi import Request
from slowapi import Limiter
from slowapi.util import get_remote_address

from app.core.config import settings


def client_ip(request: Request) -> str:
    """Настоящий IP клиента. Запросы приходят через прокси Next (/api/*),
    который передаёт адрес в X-Forwarded-For; берём первый адрес."""
    if settings.trust_forwarded_for:
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            return forwarded.split(",")[0].strip()
    return get_remote_address(request)


def user_or_ip(request: Request) -> str:
    """Ключ для действий вошедшего пользователя — по нему, а не по IP.

    В зале все телефоны сидят в одном Wi-Fi и выходят в интернет с одного
    адреса: лимит по IP на чек-ин отказал бы 21-му ученику за минуту.
    """
    from app.core.security import decode_token  # локально: security тянет настройки JWT

    auth = request.headers.get("authorization", "")
    if auth.lower().startswith("bearer "):
        try:
            return "user:" + str(decode_token(auth[7:])["sub"])
        except Exception:  # noqa: BLE001 — битый токен: ключ по IP, 401 отдаст зависимость
            pass
    return client_ip(request)


limiter = Limiter(key_func=client_ip, default_limits=[])
