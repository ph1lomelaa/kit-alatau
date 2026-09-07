# Короткие команды разработки. Всё идёт через Docker Compose —
# локальный Python и Node нужны только для правки кода, не для запуска.

.PHONY: help up down logs build seed migrate revision test lint psql fresh

help:
	@grep -E '^[a-z-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN{FS=":.*?## "};{printf "  %-10s %s\n", $$1, $$2}'

up:        ## Поднять базу, API и фронт
	docker compose up -d

down:      ## Остановить всё (данные в томе остаются)
	docker compose down

logs:      ## Хвост логов
	docker compose logs -f --tail=100

build:     ## Пересобрать образы
	docker compose build

migrate:   ## Накатить миграции
	docker compose run --rm api alembic upgrade head

revision:  ## Новая миграция из моделей: make revision m="что изменили"
	docker compose run --rm api alembic revision --autogenerate -m "$(m)"

seed:      ## Загрузить справочники клуба
	docker compose run --rm api python -m seeds.load

test:      ## Тесты бэкенда
	docker compose run --rm api pytest

lint:      ## Проверка стиля
	docker compose run --rm api ruff check app seeds tests

psql:      ## Консоль Postgres
	docker compose exec db psql -U ktt -d ktt

fresh:     ## Снести базу и собрать заново: миграции + справочники
	docker compose down -v
	docker compose up -d db
	sleep 5
	$(MAKE) migrate
	$(MAKE) seed
