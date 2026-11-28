"""Пояс, время в поясе и путь к следующему.

Здесь лежит правило «готов ли к аттестации» — оно будет меняться чаще
остальных, поэтому чистые функции (без БД) отделены от загрузки данных
и покрыты юнит-тестами.

Как читаются данные:
- текущий пояс — последняя запись `promotions` по дисциплине. Страйп —
  это тоже запись с тем же поясом, поэтому время в поясе считается от
  первой записи в хвосте истории с этим поясом, а не от последнего страйпа;
- аттестаций нет — первый пояс линейки по order_index: детская линейка
  до 15 лет включительно (если в дисциплине она есть), иначе взрослая;
  отсчёт времени — с даты вступления в клуб;
- критерии `promotion_criteria.belt_code` — это пояс-источник: критерии
  белого пояса описывают переход с белого на синий;
- все счётные критерии (часы, посещаемость, соревнования, месяцы) берутся
  за время в текущем поясе; техники — доля освоенных от всей программы
  дисциплины, в процентах 0…100.
"""

import uuid
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, aliased

from app.core import clock
from app.models.enums import CriterionUnit, TopicProgressStatus
from app.models.progress import (
    BeltRank,
    Competition,
    CompetitionResult,
    CurriculumTopic,
    Promotion,
    PromotionCriterion,
    StudentTopicProgress,
)
from app.models.training import Discipline, Group, GroupMember
from app.models.user import User
from app.schemas.public import BeltOut
from app.schemas.student import CriterionOut, DisciplineBriefOut, ProgressOut
from app.services import stats_service

# До какого возраста включительно ученик идёт по детской линейке поясов
# (IBJJF: детские пояса до 15 лет, взрослые — с 16).
KIDS_MAX_AGE = 15


# ── Чистые функции ──────────────────────────────────────────────────────


def age_on(birth_date: date | None, today: date) -> int | None:
    if birth_date is None:
        return None
    years = today.year - birth_date.year
    if (today.month, today.day) < (birth_date.month, birth_date.day):
        years -= 1
    return years


def full_months_between(start: date, end: date) -> int:
    """Полные календарные месяцы. 15.01 → 14.02 — ноль, 15.01 → 15.02 — один.
    31.01 → 28.02 — один: конец короткого месяца считается полным."""
    if end <= start:
        return 0
    months = (end.year - start.year) * 12 + end.month - start.month
    if end.day < start.day:
        next_day = date.fromordinal(end.toordinal() + 1)
        end_is_month_last_day = next_day.month != end.month
        if not end_is_month_last_day:
            months -= 1
    return max(months, 0)


@dataclass(frozen=True)
class CurrentBelt:
    belt: BeltRank
    stripes: int
    since: date
    is_default: bool
    # Пояс со слов ученика, тренер ещё не подтвердил и не поправил.
    self_reported: bool = False


def resolve_current_belt(
    belts: Sequence[BeltRank],
    promotions: Sequence[Promotion],
    *,
    birth_date: date | None,
    join_date: date | None,
    today: date,
) -> CurrentBelt | None:
    """belts — пояса одной дисциплины; promotions — история ученика по ней
    в хронологическом порядке. None — в дисциплине не заведено ни одного пояса."""
    by_id = {b.id: b for b in belts}
    history = [p for p in promotions if p.to_belt_id in by_id]
    if history:
        last = history[-1]
        since = last.promoted_at
        for p in reversed(history):
            if p.to_belt_id != last.to_belt_id:
                break
            since = p.promoted_at
        return CurrentBelt(belt=by_id[last.to_belt_id], stripes=last.stripes, since=since,
                           is_default=False, self_reported=last.self_reported)

    if not belts:
        return None
    age = age_on(birth_date, today)
    kids = age is not None and age <= KIDS_MAX_AGE and any(b.is_kids for b in belts)
    line = [b for b in belts if b.is_kids == kids] or list(belts)
    first = min(line, key=lambda b: b.order_index)
    return CurrentBelt(belt=first, stripes=0, since=join_date or today, is_default=True)


def next_belt(belts: Sequence[BeltRank], current: BeltRank) -> BeltRank | None:
    """Следующий в той же линейке (детской или взрослой). Переход с детской
    на взрослую тренер делает аттестацией — автоматически его не предлагаем."""
    higher = [
        b for b in belts if b.is_kids == current.is_kids and b.order_index > current.order_index
    ]
    return min(higher, key=lambda b: b.order_index) if higher else None


@dataclass(frozen=True)
class Metrics:
    hours: float
    months_in_belt: int
    topics_pct: float
    attendance_pct: float | None
    competitions: int


@dataclass(frozen=True)
class Readiness:
    criteria: list[CriterionOut]
    readiness_pct: int | None
    ready: bool


def _current_value(unit: CriterionUnit, m: Metrics) -> float | None:
    match unit:
        case CriterionUnit.hours:
            return m.hours
        case CriterionUnit.months_in_belt:
            return float(m.months_in_belt)
        case CriterionUnit.topics_ratio:
            return m.topics_pct
        case CriterionUnit.attendance_pct:
            return m.attendance_pct if m.attendance_pct is not None else 0.0
        case CriterionUnit.competitions:
            return float(m.competitions)
    return None  # manual


def evaluate_criteria(criteria: Sequence[PromotionCriterion], metrics: Metrics) -> Readiness:
    """Процент готовности — среднее по критериям, каждый вклад ограничен 100 %:
    перевыполнение часов не должно прикрывать недостающие месяцы."""
    items: list[CriterionOut] = []
    shares: list[float] = []
    for c in sorted(criteria, key=lambda c: c.sort_order):
        required = float(c.required_value)
        current = _current_value(c.unit, metrics)
        if current is None:
            met, share = False, 0.0
        elif required <= 0:
            met, share = True, 1.0
        else:
            met, share = current >= required, min(current / required, 1.0)
        shares.append(share)
        items.append(
            CriterionOut(
                code=c.code,
                title=c.title,
                unit=c.unit,
                required_value=required,
                current_value=None if current is None else round(current, 1),
                met=met,
            )
        )
    if not items:
        return Readiness(criteria=[], readiness_pct=None, ready=False)
    pct = int(sum(shares) * 100 / len(shares))  # вниз: 99.6 % — ещё не 100
    return Readiness(criteria=items, readiness_pct=pct, ready=all(i.met for i in items))


# ── Загрузка из БД ──────────────────────────────────────────────────────


def _active_group_disciplines(
    db: Session, student_ids: Sequence[uuid.UUID], today: date
) -> dict[uuid.UUID, set[uuid.UUID]]:
    rows = db.execute(
        select(GroupMember.student_id, Group.discipline_id)
        .join(Group, Group.id == GroupMember.group_id)
        .where(
            GroupMember.student_id.in_(student_ids),
            GroupMember.joined_at <= today,
            (GroupMember.left_at.is_(None)) | (GroupMember.left_at >= today),
        )
    ).all()
    result: dict[uuid.UUID, set[uuid.UUID]] = defaultdict(set)
    for sid, did in rows:
        result[sid].add(did)
    return result


def resolve_belts(
    db: Session,
    students: Sequence[User],
    *,
    today: date | None = None,
    only_discipline: Discipline | None = None,
) -> dict[uuid.UUID, list[tuple[Discipline, CurrentBelt]]]:
    """Текущие пояса пачкой: {ученик: [(дисциплина, пояс)]}.

    Дисциплины ученика — те, где у него есть аттестации или активная группа.
    only_discipline — посчитать только её, даже если ученик туда не записан.
    """
    today = today or clock.today()
    ids = [s.id for s in students]
    result: dict[uuid.UUID, list[tuple[Discipline, CurrentBelt]]] = {sid: [] for sid in ids}
    if not ids:
        return result

    disciplines = {d.id: d for d in db.scalars(select(Discipline)).all()}
    belts: dict[uuid.UUID, list[BeltRank]] = defaultdict(list)
    for b in db.scalars(select(BeltRank)).all():
        belts[b.discipline_id].append(b)

    promotions: dict[tuple[uuid.UUID, uuid.UUID], list[Promotion]] = defaultdict(list)
    promoted_in: dict[uuid.UUID, set[uuid.UUID]] = defaultdict(set)
    for p in db.scalars(
        select(Promotion)
        .where(Promotion.student_id.in_(ids))
        .order_by(Promotion.promoted_at, Promotion.created_at)
    ).all():
        promotions[(p.student_id, p.discipline_id)].append(p)
        promoted_in[p.student_id].add(p.discipline_id)

    group_disciplines = _active_group_disciplines(db, ids, today)

    for s in students:
        if only_discipline is not None:
            wanted = {only_discipline.id}
        else:
            wanted = promoted_in[s.id] | group_disciplines[s.id]
        profile = s.student_profile
        for did in sorted(wanted, key=lambda d: (disciplines[d].sort_order, disciplines[d].code)):
            current = resolve_current_belt(
                belts[did],
                promotions[(s.id, did)],
                birth_date=s.birth_date,
                join_date=profile.join_date if profile else None,
                today=today,
            )
            if current is not None:
                result[s.id].append((disciplines[did], current))
    return result


def topic_counts(db: Session, student_id: uuid.UUID, discipline_id: uuid.UUID) -> tuple[int, int]:
    """(освоено, всего) по техникам — листьям дерева программы.
    Разделы и подтемы не считаем: иначе «Guard» весил бы как одна техника."""
    child = aliased(CurriculumTopic)
    leaf = ~select(child.id).where(child.parent_id == CurriculumTopic.id).exists()
    total = db.scalar(
        select(func.count()).select_from(CurriculumTopic).where(
            CurriculumTopic.discipline_id == discipline_id, leaf
        )
    )
    mastered = db.scalar(
        select(func.count())
        .select_from(StudentTopicProgress)
        .join(CurriculumTopic, CurriculumTopic.id == StudentTopicProgress.topic_id)
        .where(
            StudentTopicProgress.student_id == student_id,
            StudentTopicProgress.status == TopicProgressStatus.mastered,
            CurriculumTopic.discipline_id == discipline_id,
            leaf,
        )
    )
    return mastered or 0, total or 0


def competitions_count(db: Session, student_id: uuid.UUID, since: date, until: date) -> int:
    """Соревнования без привязки к дисциплине — в схеме её нет, считаем все старты."""
    return db.scalar(
        select(func.count(func.distinct(CompetitionResult.competition_id)))
        .join(Competition, Competition.id == CompetitionResult.competition_id)
        .where(
            CompetitionResult.student_id == student_id,
            Competition.date >= since,
            Competition.date <= until,
        )
    ) or 0


def build_progress(
    db: Session,
    student: User,
    discipline: Discipline,
    current: CurrentBelt,
    *,
    today: date,
    now: datetime,
) -> ProgressOut:
    belts = db.scalars(select(BeltRank).where(BeltRank.discipline_id == discipline.id)).all()
    upcoming = next_belt(belts, current.belt)
    criteria = db.scalars(
        select(PromotionCriterion).where(
            PromotionCriterion.discipline_id == discipline.id,
            PromotionCriterion.belt_code == current.belt.code,
        )
    ).all()

    in_belt = stats_service.visit_stats(
        db, [student.id], discipline_id=discipline.id, since=current.since, now=now
    )[student.id]
    total = stats_service.visit_stats(
        db, [student.id], discipline_id=discipline.id, now=now
    )[student.id]
    mastered, topics_total = topic_counts(db, student.id, discipline.id)
    competitions = competitions_count(db, student.id, current.since, today)
    months = full_months_between(current.since, today)

    readiness = evaluate_criteria(
        criteria,
        Metrics(
            hours=in_belt.hours,
            months_in_belt=months,
            topics_pct=mastered * 100 / topics_total if topics_total else 0.0,
            attendance_pct=in_belt.attendance_pct,
            competitions=competitions,
        ),
    )
    # Последний пояс линейки: критерии, если они и заведены, вести уже некуда.
    if upcoming is None:
        readiness = Readiness(criteria=[], readiness_pct=None, ready=False)

    return ProgressOut(
        discipline=DisciplineBriefOut.model_validate(discipline),
        current_belt=BeltOut.model_validate(current.belt),
        stripes=current.stripes,
        is_default_belt=current.is_default,
        self_reported=current.self_reported,
        belt_since=current.since,
        days_in_belt=max((today - current.since).days, 0),
        months_in_belt=months,
        next_belt=BeltOut.model_validate(upcoming) if upcoming else None,
        criteria=readiness.criteria,
        readiness_pct=readiness.readiness_pct,
        ready_for_promotion=readiness.ready,
        training_hours_in_belt=in_belt.hours,
        training_hours_total=total.hours,
        attendance_pct_in_belt=in_belt.attendance_pct,
        attendance_pct_total=total.attendance_pct,
        topics_mastered=mastered,
        topics_total=topics_total,
        competitions_in_belt=competitions,
    )


def progress_for_student(
    db: Session,
    student: User,
    discipline_code: str | None = None,
    *,
    today: date | None = None,
    now: datetime | None = None,
) -> list[ProgressOut]:
    today = today or clock.today()
    now = now or clock.now()
    only = None
    if discipline_code is not None:
        only = db.scalar(select(Discipline).where(Discipline.code == discipline_code))
        if only is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Дисциплина не найдена")
    belts = resolve_belts(db, [student], today=today, only_discipline=only)[student.id]
    return [build_progress(db, student, d, cb, today=today, now=now) for d, cb in belts]
