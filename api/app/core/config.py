"""Настройки приложения. Всё читается из окружения — секретов в коде нет."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "Kazakhstan Top Team API"
    environment: str = "development"
    debug: bool = True

    database_url: str = "postgresql+psycopg://ktt:ktt@db:5432/ktt"

    # JWT: короткий access + длинный refresh в httpOnly-куке (раздел 12 плана)
    jwt_secret: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    access_token_ttl_min: int = 15
    refresh_token_ttl_days: int = 30

    # Подпись QR-токенов чек-ина живёт отдельно от подписи сессий:
    # утечка одного ключа не должна давать возможность выпускать другое.
    checkin_secret: str = "change-me-too"
    checkin_token_ttl_sec: int = 40
    checkin_rotate_sec: int = 20
    # Окно отметки: за сколько минут до начала можно отметиться и после
    # скольких минут от начала отметка считается опозданием. До конца занятия
    # отметиться можно всегда — опоздавший всё равно тренировался.
    checkin_open_before_min: int = 30
    checkin_late_after_min: int = 10
    # На сколько дней вперёд держать сгенерированные занятия.
    sessions_ahead_days: int = 14

    # API стоит за прокси Next (/api/*): без X-Forwarded-For рейт-лимит видел бы
    # всех пользователей как один IP контейнера web. Напрямую API наружу
    # не публикуется — иначе заголовок можно подделать.
    trust_forwarded_for: bool = True

    cookie_secure: bool = False
    cookie_domain: str | None = None
    refresh_cookie_name: str = "ktt_refresh"

    cors_origins: str = "http://localhost:3000"

    google_client_id: str = ""

    password_min_length: int = 8

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
