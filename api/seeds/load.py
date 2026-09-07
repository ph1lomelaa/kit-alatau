"""Загрузка справочников в БД.

Запускается сколько угодно раз: записи сопоставляются по естественным
ключам (code / slug), существующие обновляются, новые создаются.
Ничего не удаляет — снести содержимое клуба скриптом не должно быть можно.

    python -m seeds.load            # всё
    python -m seeds.load curriculum # только программа
"""

import json
import sys
from datetime import time
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import SessionLocal
from app.models.enums import AgeGroup, CriterionUnit
from app.models.membership import Plan
from app.models.progress import BeltRank, CurriculumTopic, PromotionCriterion
from app.models.training import Discipline, Group, ScheduleTemplate

SEEDS_DIR = Path(__file__).parent


def _load(name: str):
    with (SEEDS_DIR / f"{name}.json").open(encoding="utf-8") as f:
        return json.load(f)


def _discipline_map(db: Session) -> dict[str, Discipline]:
    return {d.code: d for d in db.scalars(select(Discipline)).all()}


def seed_disciplines(db: Session) -> int:
    existing = _discipline_map(db)
    for row in _load("disciplines"):
        obj = existing.get(row["code"])
        if obj is None:
            obj = Discipline(code=row["code"])
            db.add(obj)
        obj.name = row["name"]
        obj.description = row.get("description")
        obj.sort_order = row.get("sort_order", 0)
    db.commit()
    return len(_load("disciplines"))


def seed_belts(db: Session) -> int:
    disciplines = _discipline_map(db)
    rows = _load("belts")
    for row in rows:
        discipline = disciplines[row["discipline"]]
        obj = db.scalar(
            select(BeltRank).where(
                BeltRank.discipline_id == discipline.id, BeltRank.code == row["code"]
            )
        )
        if obj is None:
            obj = BeltRank(discipline_id=discipline.id, code=row["code"])
            db.add(obj)
        obj.name = row["name"]
        obj.order_index = row["order_index"]
        obj.color_hex = row["color_hex"]
        obj.max_stripes = row["max_stripes"]
        obj.is_kids = row["is_kids"]
    db.commit()
    return len(rows)


def seed_criteria(db: Session) -> int:
    disciplines = _discipline_map(db)
    rows = _load("criteria")
    for row in rows:
        discipline = disciplines[row["discipline"]]
        obj = db.scalar(
            select(PromotionCriterion).where(
                PromotionCriterion.discipline_id == discipline.id,
                PromotionCriterion.belt_code == row["belt_code"],
                PromotionCriterion.code == row["code"],
            )
        )
        if obj is None:
            obj = PromotionCriterion(
                discipline_id=discipline.id, belt_code=row["belt_code"], code=row["code"]
            )
            db.add(obj)
        obj.title = row["title"]
        obj.unit = CriterionUnit(row["unit"])
        obj.required_value = row["required_value"]
        obj.sort_order = row.get("sort_order", 0)
    db.commit()
    return len(rows)


def seed_curriculum(db: Session) -> int:
    """Дерево в три уровня: раздел → подтема → техника.

    Сопоставление идёт по паре (дисциплина, заголовок, родитель): своего
    поля под внешний ключ у темы нет, а заголовки внутри одного родителя
    уникальны.
    """
    disciplines = _discipline_map(db)
    count = 0

    def upsert(node: dict, parent: CurriculumTopic | None) -> CurriculumTopic:
        nonlocal count
        discipline = disciplines[node["discipline"]]
        parent_id = parent.id if parent else None
        obj = db.scalar(
            select(CurriculumTopic).where(
                CurriculumTopic.discipline_id == discipline.id,
                CurriculumTopic.title == node["title"],
                CurriculumTopic.parent_id.is_(parent_id)
                if parent_id is None
                else CurriculumTopic.parent_id == parent_id,
            )
        )
        if obj is None:
            obj = CurriculumTopic(discipline_id=discipline.id, title=node["title"])
            db.add(obj)
        obj.parent_id = parent_id
        obj.belt_level = node["belt_level"]
        obj.sort_order = node.get("sort_order", 0)
        obj.description = node.get("description")
        obj.video_url = node.get("video_url")
        db.flush()  # нужен id для детей
        count += 1
        for child in node.get("children", []):
            upsert(child, obj)
        return obj

    for section in _load("curriculum"):
        upsert(section, None)
    db.commit()
    return count


def seed_groups(db: Session) -> int:
    disciplines = _discipline_map(db)
    rows = _load("groups")
    for row in rows:
        obj = db.scalar(select(Group).where(Group.slug == row["slug"]))
        if obj is None:
            obj = Group(slug=row["slug"])
            db.add(obj)
        obj.name = row["name"]
        obj.discipline_id = disciplines[row["discipline"]].id
        obj.age_group = AgeGroup(row["age_group"])
        obj.age_min = row.get("age_min")
        obj.age_max = row.get("age_max")
        obj.is_active = True
    db.commit()
    return len(rows)


def seed_schedule(db: Session) -> int:
    groups = {g.slug: g for g in db.scalars(select(Group)).all()}
    rows = _load("schedule")
    for row in rows:
        group = groups[row["group"]]
        hour, minute = (int(p) for p in row["start_time"].split(":"))
        start = time(hour, minute)
        obj = db.scalar(
            select(ScheduleTemplate).where(
                ScheduleTemplate.group_id == group.id,
                ScheduleTemplate.weekday == row["weekday"],
                ScheduleTemplate.start_time == start,
            )
        )
        if obj is None:
            obj = ScheduleTemplate(group_id=group.id, weekday=row["weekday"], start_time=start)
            db.add(obj)
        obj.duration_min = row["duration_min"]
        obj.is_active = True
    db.commit()
    return len(rows)


def seed_plans(db: Session) -> int:
    rows = _load("plans")
    for row in rows:
        obj = db.scalar(select(Plan).where(Plan.code == row["code"]))
        if obj is None:
            obj = Plan(code=row["code"])
            db.add(obj)
        obj.name = row["name"]
        obj.sessions_per_week = row.get("sessions_per_week")
        obj.duration_days = row["duration_days"]
        obj.price_kzt = row["price_kzt"]
        obj.description = row.get("description")
        obj.sort_order = row.get("sort_order", 0)
        obj.is_active = True
    db.commit()
    return len(rows)


# Порядок важен: пояса и группы ссылаются на дисциплины, расписание — на группы.
STEPS = {
    "disciplines": seed_disciplines,
    "belts": seed_belts,
    "criteria": seed_criteria,
    "curriculum": seed_curriculum,
    "groups": seed_groups,
    "schedule": seed_schedule,
    "plans": seed_plans,
}


def main(names: list[str]) -> None:
    selected = names or list(STEPS)
    unknown = [n for n in selected if n not in STEPS]
    if unknown:
        raise SystemExit(f"Неизвестный набор: {', '.join(unknown)}. Доступно: {', '.join(STEPS)}")

    db = SessionLocal()
    try:
        for name in selected:
            written = STEPS[name](db)
            print(f"  {name:<12} {written}")
    finally:
        db.close()
    print("Готово.")


if __name__ == "__main__":
    main(sys.argv[1:])
