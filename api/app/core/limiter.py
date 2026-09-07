"""Рейт-лимит. Отдельный модуль, чтобы роутеры не импортировали main."""

from slowapi import Limiter
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address, default_limits=[])
