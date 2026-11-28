"""Демо-данные для просмотра дизайна. ТОЛЬКО для локальной среды.

Заполняет клуб «живым» составом: 2 тренера, ~30 учеников (взрослые и дети),
история поясов, посещения за год, абонементы (действующие, истекающие,
просроченные), соревнования, заметки, объявления, заявки, сегодняшнее
занятие с отметками и запросами «камера не работает».

Перезапуск безопасен: сначала удаляет то, что создал в прошлый раз
(по телефонам +7701000xxxx из списка ниже), и создаёт заново.
Чужие аккаунты не трогает. Справочники (seeds.load) должны быть загружены.

    docker compose run --rm api python -m seeds.demo
"""

import random
import sys
from datetime import date, datetime, time, timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core import clock
from app.core.config import settings
from app.core.db import SessionLocal
from app.core.security import hash_password
from app.models.attendance import Attendance, CheckinRequest
from app.models.comms import Announcement, Lead
from app.models.enums import (
    Audience, CheckinMethod, CheckinRequestStatus, LeadStatus, MembershipStatus, Participation,
    Role, SessionStatus, TopicProgressStatus,
)
from app.models.membership import Membership, Plan
from app.models.progress import (
    BeltRank, Competition, CompetitionResult, CurriculumTopic, Promotion, StudentTopicProgress,
    TrainerNote,
)
from app.models.training import ClassSession, Discipline, Group, GroupMember, ScheduleTemplate
from app.models.user import StudentProfile, User, Waiver
from app.services.checkin_service import ensure_sessions

PASSWORD = "demo12345"
HISTORY_DAYS = 365
rnd = random.Random(2026)

TRAINERS = [
    ("+77010000010", "Ерлан Сапаров", ["bjj-adults", "bjj-kids"]),
    ("+77010000011", "Данияр Ахметов", ["grappling-adults", "grappling-kids"]),
]

# Уже существующие демо-аккаунты: им дописываем историю, сами аккаунты не пересоздаём.
EXISTING = {
    "+77010000001": dict(groups=["grappling-adults", "bjj-adults"], bjj=("white", 2, 14), grap=("beginner", 0, 8),
                         months=16, p=0.7, mem="active", leave_today=True),
    "+77010000002": dict(groups=["grappling-adults"], grap=("intermediate", 0, 20), months=30, p=0.85,
                         mem="expiring"),
}

# (имя, пол, возраст, группы, bjj (пояс, страйпы, месяцев в поясе) | None,
#  grappling (уровень, 0, месяцев) | None, стаж мес., вероятность прихода, абонемент, особое)
ADULTS = [
    ("Алихан Нурланов", 27, ["bjj-adults"], ("blue", 3, 22), None, 48, 0.9, "active", "ready"),
    ("Тимур Бекжанов", 31, ["bjj-adults", "grappling-adults"], ("purple", 1, 10), ("advanced", 0, 30), 72, 0.85, "active", ""),
    ("Айгерим Касымова", 24, ["bjj-adults"], ("white", 4, 13), None, 15, 0.8, "active", "ready"),
    ("Нурсултан Оспанов", 35, ["bjj-adults"], ("brown", 2, 26), None, 110, 0.75, "active", ""),
    ("Дана Жумабаева", 22, ["bjj-adults"], ("white", 1, 4), None, 4, 0.7, "expiring", ""),
    ("Санжар Абдрахманов", 29, ["grappling-adults"], None, ("intermediate", 0, 14), 26, 0.8, "active", ""),
    ("Мадина Ерлановна", 26, ["grappling-adults"], None, ("beginner", 0, 3), 3, 0.65, "active", ""),
    ("Ержан Тулегенов", 33, ["bjj-adults"], ("blue", 0, 2), None, 30, 0.6, "expired", "dropped"),
    ("Ринат Сагинтаев", 28, ["bjj-adults", "grappling-adults"], ("white", 3, 9), ("beginner", 0, 9), 10, 0.85, "active", ""),
    ("Асель Муратова", 30, ["bjj-adults"], ("blue", 1, 7), None, 34, 0.7, "active", "self"),
    ("Бауыржан Каримов", 38, ["grappling-adults"], None, ("advanced", 0, 18), 60, 0.55, "expired", "dropped"),
    ("Олжас Ибраев", 25, ["bjj-adults"], ("white", 0, 1), None, 1, 0.9, "active", "new"),
    ("Камила Сейтказы", 21, ["grappling-adults"], None, ("beginner", 0, 1), 1, 0.8, "none", "new"),
    ("Арсен Даулетов", 34, [], ("white", 2, 8), None, 8, 0.0, "none", "self"),
    ("Жанар Ахметова", 27, ["bjj-adults"], ("purple", 0, 3), None, 64, 0.8, "active", "observer"),
    ("Ильяс Габдуллин", 23, ["grappling-adults"], None, ("intermediate", 0, 2), 15, 0.75, "expiring", ""),
    ("Виктор Ким", 41, ["bjj-adults"], ("black", 1, 20), None, 160, 0.5, "active", ""),
]

KIDS = [
    ("Амир Султанов", 9, ["bjj-kids"], ("kids_grey", 2, 7), None, 18, 0.85, "active", ""),
    ("Алия Нурланова", 8, ["bjj-kids"], ("kids_white", 3, 9), None, 9, 0.9, "active", "ready"),
    ("Даниял Серикбаев", 11, ["bjj-kids"], ("kids_yellow", 1, 5), None, 30, 0.8, "active", ""),
    ("Айлин Жаксыбекова", 7, ["bjj-kids"], ("kids_white", 1, 3), None, 3, 0.75, "expiring", ""),
    ("Темирлан Ахметов", 12, ["bjj-kids", "grappling-kids"], ("kids_orange", 0, 4), ("intermediate", 0, 10), 44, 0.85, "active", ""),
    ("Мирас Бекболатов", 10, ["grappling-kids"], None, ("beginner", 0, 6), 6, 0.7, "active", ""),
    ("Сабина Оразова", 13, ["grappling-kids"], None, ("beginner", 0, 11), 11, 0.6, "expired", "dropped"),
    ("Нурали Касымов", 6, ["bjj-kids"], ("kids_white", 0, 1), None, 1, 0.8, "active", "new"),
    ("Ая Тлеубаева", 14, ["bjj-kids"], ("kids_green", 2, 9), None, 60, 0.85, "active", ""),
    ("Ислам Жунусов", 9, ["grappling-kids"], None, ("beginner", 0, 4), 4, 0.8, "active", ""),
    ("Еркебулан Маратов", 11, ["bjj-kids"], ("kids_grey", 0, 2), None, 20, 0.7, "none", "self"),
]

COMPETITIONS = ["Кубок Алматы по BJJ", "Чемпионат Казахстана по грэпплингу", "Open Almaty No-Gi",
                "Зимний турнир KTT"]
ANNOUNCEMENTS = ["Аттестация 20 декабря", "В пятницу детская группа с 18:30", "Открытый ковёр в воскресенье"]

BJJ_ADULT = ["white", "blue", "purple", "brown", "black"]
BJJ_KIDS = ["kids_white", "kids_grey", "kids_yellow", "kids_orange", "kids_green"]
GRAP = ["beginner", "intermediate", "advanced"]


def _phones() -> list[str]:
    n = len(ADULTS) + len(KIDS)
    return [f"+7701000{1001 + i}" for i in range(n)]


def _months_ago(today: date, months: int, jitter: int = 10) -> date:
    return today - timedelta(days=int(months * 30.4) + rnd.randint(0, jitter))


def _reset(db: Session) -> None:
    phones = _phones() + [p for p, _, _ in TRAINERS]
    db.execute(delete(User).where(User.phone.in_(phones)))
    ids = list(db.scalars(select(User.id).where(User.phone.in_(list(EXISTING)))))
    for model in (Attendance, Promotion, Membership, GroupMember, CheckinRequest, StudentTopicProgress,
                  TrainerNote, CompetitionResult, Waiver):
        db.execute(delete(model).where(model.student_id.in_(ids)))
    db.execute(delete(Competition).where(Competition.name.in_(COMPETITIONS)))
    db.execute(delete(Announcement).where(Announcement.title.in_(ANNOUNCEMENTS)))
    db.execute(delete(Lead).where(Lead.source == "demo"))
    db.commit()


def _ladder(disc: str, belt: str) -> list[str]:
    if disc == "grappling":
        return GRAP
    return BJJ_KIDS if belt.startswith("kids_") else BJJ_ADULT


def _promotions(db, student, disc: Discipline, belts: dict, belt: str, stripes: int, months_in: int,
                joined: date, today: date, trainer: User, self_reported: bool) -> None:
    ladder = _ladder(disc.code, belt)
    idx = ladder.index(belt)
    current_since = _months_ago(today, months_in)
    current_since = max(current_since, joined)
    rows: list[tuple[str, int, date]] = []
    if self_reported:
        rows.append((belt, stripes, current_since))
    else:
        # Предыдущие пояса — равномерно между вступлением и текущим поясом.
        span = (current_since - joined).days
        for i in range(idx):
            start = joined + timedelta(days=span * i // max(idx, 1))
            rows.append((ladder[i], 0, start))
            if belt_max(belts, disc, ladder[i]) > 0:
                step = span // max(idx, 1) // 5
                for s in range(1, 5):
                    rows.append((ladder[i], s, start + timedelta(days=step * s)))
        rows.append((belt, 0, current_since))
        if stripes:
            step = max((today - current_since).days // (stripes + 1), 7)
            for s in range(1, stripes + 1):
                rows.append((belt, s, current_since + timedelta(days=step * s)))
    prev = None
    for code, s, when in rows:
        to = belts[(disc.id, code)]
        db.add(Promotion(
            student_id=student.id, discipline_id=disc.id, from_belt_id=prev, to_belt_id=to.id, stripes=s,
            promoted_at=min(when, today), awarded_by=None if self_reported else trainer.id,
            self_reported=self_reported,
            note="Уровень указан учеником при регистрации" if self_reported else None,
        ))
        prev = to.id


def belt_max(belts, disc, code) -> int:
    return belts[(disc.id, code)].max_stripes


def main() -> int:
    db = SessionLocal()
    today = clock.today()
    now = clock.now()
    if db.scalar(select(Group).limit(1)) is None:
        print("Сначала справочники: python -m seeds.load", file=sys.stderr)
        return 1
    _reset(db)

    pw = hash_password(PASSWORD)
    groups = {g.slug: g for g in db.scalars(select(Group))}
    discs = {d.code: d for d in db.scalars(select(Discipline))}
    belts = {(b.discipline_id, b.code): b for b in db.scalars(select(BeltRank))}
    owner = db.scalar(select(User).where(User.role == Role.owner).order_by(User.created_at))

    # ── Тренеры ──
    trainers: dict[str, User] = {}
    for phone, name, slugs in TRAINERS:
        t = User(role=Role.trainer, phone=phone, full_name=name, password_hash=pw, consent_at=now)
        db.add(t)
        db.flush()
        for slug in slugs:
            trainers[slug] = t
            groups[slug].trainer_id = t.id
            for tpl in db.scalars(select(ScheduleTemplate).where(ScheduleTemplate.group_id == groups[slug].id)):
                tpl.trainer_id = t.id
    db.commit()

    # ── Занятия за год назад + вперёд ──
    created = ensure_sessions(db, start=today - timedelta(days=HISTORY_DAYS), days=HISTORY_DAYS)
    ensure_sessions(db)
    for slug, t in trainers.items():
        for s in db.scalars(select(ClassSession).where(ClassSession.group_id == groups[slug].id)):
            s.trainer_id = t.id
    sessions = list(db.scalars(select(ClassSession).order_by(ClassSession.starts_at)))
    # Пара отменённых занятий в прошлом и одно перенесённое с заметкой впереди.
    past = [s for s in sessions if s.ends_at < now]
    for s in rnd.sample(past[-60:], 2):
        s.status = SessionStatus.cancelled
        s.note = "Тренер на сборах"
    future = [s for s in sessions if s.starts_at > now]
    if future:
        future[2].note = "Разбираем защиту от гильотины — приходите в рашгарде"
    db.commit()

    # ── Ученики ──
    people = []  # (user, spec dict)
    for i, (row, phone) in enumerate(zip(ADULTS + KIDS, _phones(), strict=True)):
        name, age, slugs, bjj, grap, months, p, mem, flag = row
        birth = today - timedelta(days=age * 365 + rnd.randint(20, 340))
        u = User(role=Role.student, phone=phone, full_name=name, password_hash=pw, birth_date=birth,
                 consent_at=now)
        db.add(u)
        db.flush()
        people.append((u, dict(groups=slugs, bjj=bjj, grap=grap, months=months, p=p, mem=mem, flag=flag,
                               kid=age <= 15)))
    for phone, spec in EXISTING.items():
        u = db.scalar(select(User).where(User.phone == phone))
        if u is None:
            continue
        people.append((u, dict(groups=spec["groups"], bjj=spec.get("bjj"), grap=spec.get("grap"),
                               months=spec["months"], p=spec["p"], mem=spec["mem"], flag="",
                               leave_today=spec.get("leave_today", False), kid=False)))

    parents_note = ["Мама: +7 701 555 12 34", "Папа: +7 702 300 45 67", "Мама: +7 777 120 98 76"]
    for u, sp in people:
        joined = _months_ago(today, sp["months"], 5)
        if u.student_profile is None:
            db.add(StudentProfile(
                user_id=u.id, join_date=joined,
                emergency_contact=rnd.choice(parents_note) if sp["kid"] else None,
                about=rnd.choice([None, "Хочу на соревнования", "Восстанавливаюсь после травмы колена",
                                  "Занимался дзюдо в школе"]) if not sp["kid"] else None,
            ))
        else:
            u.student_profile.join_date = joined
        sp["joined"] = joined
        if sp["flag"] != "new":
            db.add(Waiver(student_id=u.id, version="2026-01", signed_at=datetime.combine(
                joined, time(19), tzinfo=clock.CLUB_TZ), signed_by="Родитель" if sp["kid"] else u.full_name))
        for slug in sp["groups"]:
            db.add(GroupMember(group_id=groups[slug].id, student_id=u.id,
                               joined_at=max(joined, today - timedelta(days=HISTORY_DAYS))))
        for key in ("bjj", "grap"):
            if sp[key]:
                disc = discs["bjj" if key == "bjj" else "grappling"]
                belt, stripes, months_in = sp[key]
                trainer = trainers["bjj-adults" if key == "bjj" else "grappling-adults"]
                _promotions(db, u, disc, belts, belt, stripes, min(months_in, sp["months"]), joined, today,
                            trainer, self_reported=sp["flag"] == "self")
    db.commit()

    # ── Посещения ──
    by_group: dict = {}
    for s in sessions:
        by_group.setdefault(s.group_id, []).append(s)
    today_sessions = [s for s in sessions if s.date == today and s.status != SessionStatus.cancelled]
    live = next((s for s in today_sessions if s.starts_at <= now < s.ends_at), None)
    n_att = 0
    for u, sp in people:
        stop = today - timedelta(days=rnd.randint(24, 45)) if sp["flag"] == "dropped" else None
        injured = sp["flag"] == "observer"
        for slug in sp["groups"]:
            for s in by_group.get(groups[slug].id, []):
                if s.status == SessionStatus.cancelled or s.date < sp["joined"]:
                    continue
                if s.starts_at > now or (stop and s.date > stop):
                    continue
                if s is live:
                    continue  # текущее занятие заполняем отдельно ниже
                if rnd.random() > sp["p"]:
                    continue
                late = rnd.random() < 0.08
                at = s.starts_at + timedelta(minutes=rnd.randint(12, 25) if late else -rnd.randint(1, 20))
                recent = (today - s.date).days < 14
                db.add(Attendance(
                    session_id=s.id, student_id=u.id, checked_in_at=at,
                    method=rnd.choices([CheckinMethod.qr, CheckinMethod.manual, CheckinMethod.mass],
                                       [7, 2, 1])[0],
                    participation=Participation.observer if injured and recent else Participation.training,
                    is_late=late, has_debt=sp["mem"] == "expired" and recent,
                    marked_by=None, geo_ok=True,
                ))
                n_att += 1
    db.commit()

    # Идущее сейчас занятие: часть уже отметилась, двое ждут «камера не работает».
    live_info = "сейчас занятий нет"
    if live is not None:
        members = [u for u, sp in people if any(groups[g].id == live.group_id for g in sp["groups"])
                   and sp["flag"] not in ("dropped",) and not sp.get("leave_today")]
        rnd.shuffle(members)
        marked, waiting = members[:max(len(members) - 3, 1)], members[max(len(members) - 3, 1):][:2]
        for u in marked:
            at = min(now - timedelta(minutes=1), live.starts_at + timedelta(minutes=rnd.randint(-15, 8)))
            db.add(Attendance(session_id=live.id, student_id=u.id, checked_in_at=at, method=CheckinMethod.qr,
                              is_late=at > live.starts_at + timedelta(minutes=settings.checkin_late_after_min)))
        for u in waiting:
            db.add(CheckinRequest(session_id=live.id, student_id=u.id, status=CheckinRequestStatus.pending))
        db.commit()
        live_info = f"{live.group.name}: отмечено {len(marked)}, ждут тренера {len(waiting)}"

    # ── Абонементы ──
    plans = {p.code: p for p in db.scalars(select(Plan))}
    for u, sp in people:
        if sp["mem"] == "none":
            continue
        plan = plans["month-kids"] if sp["kid"] else rnd.choice([plans["month-3"], plans["month-unlimited"]])
        end = {"active": today + timedelta(days=rnd.randint(8, 26)),
               "expiring": today + timedelta(days=rnd.randint(1, 4)),
               "expired": today - timedelta(days=rnd.randint(5, 20))}[sp["mem"]]
        # Цепочка помесячных абонементов назад, до вступления (не больше 6).
        for k in range(6):
            e = end - timedelta(days=30 * k)
            s = e - timedelta(days=plan.duration_days - 1)
            if e < sp["joined"]:
                break
            db.add(Membership(
                student_id=u.id, plan_id=plan.id, starts_at=s, ends_at=e,
                status=MembershipStatus.active if k == 0 and sp["mem"] != "expired" else MembershipStatus.expired,
                marked_paid_by=owner.id if owner else None,
                paid_at=datetime.combine(s, time(19, 30), tzinfo=clock.CLUB_TZ),
                amount_kzt=plan.price_kzt, note=rnd.choice([None, None, "Kaspi", "Наличные"]),
            ))
    db.commit()

    # ── Программа: освоенные техники ──
    leaves = list(db.scalars(
        select(CurriculumTopic).where(~CurriculumTopic.id.in_(
            select(CurriculumTopic.parent_id).where(CurriculumTopic.parent_id.is_not(None))))
    ))
    for u, sp in people:
        if not sp["bjj"] or sp["flag"] == "new":
            continue
        rank = (BJJ_KIDS if sp["kid"] else BJJ_ADULT).index(sp["bjj"][0])
        share = min(0.15 + 0.2 * rank + 0.05 * sp["bjj"][1], 0.95)
        if sp["flag"] == "ready":
            share = 0.6
        for t in leaves:
            r = rnd.random()
            if r < share:
                st = TopicProgressStatus.mastered
            elif r < share + 0.15:
                st = TopicProgressStatus.learning
            else:
                continue
            db.add(StudentTopicProgress(student_id=u.id, topic_id=t.id, status=st,
                                        marked_by=trainers["bjj-adults"].id))
    db.commit()

    # ── Соревнования ──
    comps = [
        Competition(name="Кубок Алматы по BJJ", date=today - timedelta(days=150), location="Алматы, Дворец спорта"),
        Competition(name="Чемпионат Казахстана по грэпплингу", date=today - timedelta(days=60), location="Астана"),
        Competition(name="Open Almaty No-Gi", date=today - timedelta(days=20), location="Алматы"),
        Competition(name="Зимний турнир KTT", date=today + timedelta(days=21), location="Зал KTT",
                    description="Внутренний турнир для всех поясов. Регистрация у тренера."),
    ]
    db.add_all(comps)
    db.flush()
    fighters = [u for u, sp in people if not sp["kid"] and sp["flag"] not in ("new",) and sp["groups"]]
    for c in comps[:3]:
        for u in rnd.sample(fighters, min(5, len(fighters))):
            won = rnd.randint(0, 4)
            db.add(CompetitionResult(competition_id=c.id, student_id=u.id,
                                     division=rnd.choice(["-76 кг", "-82 кг", "-70 кг", "Абсолют"]),
                                     place=rnd.choice([1, 2, 3, None]), matches_won=won,
                                     matches_total=won + rnd.randint(0, 2)))
    db.commit()

    # ── Заметки тренера ──
    notes = [("Хорошая база, работать над пассингом", True), ("Беречь левое плечо", False),
             ("Готовить к аттестации в декабре", True), ("Пропускает по пятницам — работа", False)]
    for (u, sp), (body, vis) in zip(rnd.sample(people, 8), notes * 2, strict=False):
        db.add(TrainerNote(student_id=u.id, author_id=trainers["bjj-adults"].id, body=body,
                           is_visible_to_student=vis))

    # ── Объявления и заявки ──
    db.add_all([
        Announcement(title="Аттестация 20 декабря", body="Список допущенных — у тренера. Белые пояса — в 18:00.",
                     audience=Audience.all, author_id=owner.id if owner else None,
                     published_at=now - timedelta(days=2)),
        Announcement(title="В пятницу детская группа с 18:30", body="Зал занят до 18:30.",
                     audience=Audience.group, group_id=groups["bjj-kids"].id,
                     author_id=trainers["bjj-kids"].id, published_at=now - timedelta(days=5)),
        Announcement(title="Открытый ковёр в воскресенье", body="С 12:00 до 14:00, для всех поясов.",
                     audience=Audience.all, published_at=now - timedelta(days=9)),
    ])
    leads = [("Азамат", "BJJ — взрослые", LeadStatus.new), ("Гульнара (мама Арсения)", "BJJ — дети", LeadStatus.new),
             ("Максим", "Грэпплинг — взрослые", LeadStatus.contacted), ("Сауле", "BJJ — взрослые", LeadStatus.trial),
             ("Ербол", "Грэпплинг — дети", LeadStatus.joined), ("Ольга", "BJJ — взрослые", LeadStatus.lost)]
    for i, (name, interest, st) in enumerate(leads):
        db.add(Lead(name=name, phone=f"+7702000{1001 + i}", interest=interest, source="demo", status=st,
                    comment="Пришла с Instagram" if i % 2 else None))
    db.commit()

    print(f"Готово. Тренеров {len(TRAINERS)}, учеников {len(people)}, занятий создано {created}, "
          f"отметок {n_att}. Сейчас: {live_info}.")
    db.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
