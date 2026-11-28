# Короткие команды разработки. Всё идёт через Docker Compose —
# локальный Python и Node нужны только для правки кода, не для запуска.

.PHONY: help up down logs build seed demo migrate revision test lint psql fresh tokens

help:
	@grep -E '^[a-z-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN{FS=":.*?## "};{printf "  %-10s %s\n", $$1, $$2}'

up:        ## Поднять всё: база → миграции и seed → API → фронт
	docker compose up -d
	@echo "Сайт: http://localhost:3000 · API: http://localhost:8000/docs"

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

demo:      ## Демо-данные для просмотра (только локально; перезапуск пересоздаёт их)
	docker compose exec api python -m seeds.demo

test:      ## Тесты бэкенда
	docker compose run --rm api pytest

lint:      ## Проверка стиля
	docker compose run --rm api ruff check app seeds tests

psql:      ## Консоль Postgres
	docker compose exec db psql -U ktt -d ktt

fresh:     ## Снести базу и собрать заново (миграции и seed идут сами при up)
	docker compose down -v
	docker compose up -d

tokens:    ## Скопировать design/tokens.css в web/styles/ (источник — design/)
	@printf '/* СГЕНЕРИРОВАНО — не править здесь.\n   Источник: design/tokens.css. После правки источника: make tokens\n   Дублируется, потому что Next.js не видит файлы выше своей папки. */\n\n' > web/styles/tokens.css
	@cat design/tokens.css >> web/styles/tokens.css
	@echo "web/styles/tokens.css обновлён из design/tokens.css"
