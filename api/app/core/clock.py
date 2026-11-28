"""Время клуба.

Клуб живёт по Алматы. С марта 2024 года весь Казахстан — UTC+5 без перехода
на летнее время, поэтому хватает фиксированного смещения и не нужен tzdata
в образе. «Сегодня» считаем по залу, а не по UTC: тренировка в 23:30 по UTC
для клуба уже завтрашняя.
"""

from datetime import UTC, date, datetime, timedelta, timezone

CLUB_TZ = timezone(timedelta(hours=5), "Asia/Almaty")


def now() -> datetime:
    return datetime.now(UTC)


def today() -> date:
    return datetime.now(CLUB_TZ).date()
