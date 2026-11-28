"""Расчёт пояса, посещаемости и готовности к аттестации — сервисный слой.

Раздел 14 плана: «расчёт часов и процента посещаемости, готовность
к аттестации, режим наблюдателя не ломает статистику часов».
"""

import uuid
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest

from app.models.enums import CriterionUnit, Participation, SessionStatus, TopicProgressStatus
from app.models.progress import BeltRank, Promotion, PromotionCriterion, StudentTopicProgress
from app.services import progress_service as ps
from app.services import stats_service

NOW = datetime(2025, 4, 1, 12, 0, tzinfo=UTC)
TODAY = date(2025, 4, 1)


def _belt(code, order, kids=False):
    return BeltRank(id=uuid.uuid4(), code=code, name=code, order_index=order,
                    color_hex="#000000", max_stripes=4, is_kids=kids)


@pytest.fixture
def bjj_belts():
    return [_belt("white", 1), _belt("blue", 2), _belt("purple", 3),
            _belt("kids_white", 1, True), _belt("kids_grey", 2, True)]


def _promo(belt, on, stripes=0):
    return Promotion(to_belt_id=belt.id, promoted_at=on, stripes=stripes)


# ── Текущий пояс ────────────────────────────────────────────────────────


def test_adult_without_promotions_gets_first_adult_belt(bjj_belts):
    cb = ps.resolve_current_belt(bjj_belts, [], birth_date=date(2000, 1, 1),
                                 join_date=date(2025, 2, 1), today=TODAY)
    assert cb.belt.code == "white"
    assert cb.is_default and cb.stripes == 0
    assert cb.since == date(2025, 2, 1)  # время в поясе — с даты вступления


@pytest.mark.parametrize(
    ("birth", "expected"),
    [
        (date(2015, 6, 1), "kids_white"),   # 9 лет
        (date(2009, 4, 2), "kids_white"),   # 15 лет, 16 исполнится завтра
        (date(2009, 4, 1), "white"),        # ровно 16 сегодня
        (None, "white"),                    # возраст неизвестен — взрослая линейка
    ],
)
def test_kids_or_adults_line_by_age(bjj_belts, birth, expected):
    cb = ps.resolve_current_belt(bjj_belts, [], birth_date=birth, join_date=None, today=TODAY)
    assert cb.belt.code == expected
    assert cb.since == TODAY


def test_kid_in_discipline_without_kids_line_gets_adult_belt():
    levels = [_belt("beginner", 1), _belt("intermediate", 2)]
    cb = ps.resolve_current_belt(levels, [], birth_date=date(2016, 1, 1), join_date=None,
                                 today=TODAY)
    assert cb.belt.code == "beginner"


def test_no_belts_in_discipline_gives_none():
    assert ps.resolve_current_belt([], [], birth_date=None, join_date=None, today=TODAY) is None


def test_latest_promotion_wins_and_stripes_do_not_reset_time_in_belt(bjj_belts):
    white, blue = bjj_belts[0], bjj_belts[1]
    history = [
        _promo(white, date(2023, 1, 1)),
        _promo(blue, date(2024, 1, 10)),
        _promo(blue, date(2024, 9, 1), stripes=1),
    ]
    cb = ps.resolve_current_belt(bjj_belts, history, birth_date=date(2000, 1, 1),
                                 join_date=date(2022, 1, 1), today=TODAY)
    assert cb.belt.code == "blue"
    assert cb.stripes == 1
    assert cb.since == date(2024, 1, 10)
    assert not cb.is_default


def test_next_belt_stays_in_its_line(bjj_belts):
    by_code = {b.code: b for b in bjj_belts}
    assert ps.next_belt(bjj_belts, by_code["white"]).code == "blue"
    assert ps.next_belt(bjj_belts, by_code["kids_white"]).code == "kids_grey"
    assert ps.next_belt(bjj_belts, by_code["purple"]) is None
    assert ps.next_belt(bjj_belts, by_code["kids_grey"]) is None


@pytest.mark.parametrize(
    ("start", "end", "months"),
    [
        (date(2025, 1, 15), date(2025, 2, 14), 0),
        (date(2025, 1, 15), date(2025, 2, 15), 1),
        (date(2024, 3, 1), date(2025, 4, 1), 13),
        (date(2025, 1, 31), date(2025, 2, 28), 1),  # конец короткого месяца
        (date(2025, 4, 1), date(2025, 3, 1), 0),
    ],
)
def test_full_months_between(start, end, months):
    assert ps.full_months_between(start, end) == months


# ── Критерии ────────────────────────────────────────────────────────────


def _criteria(*rows):
    return [
        PromotionCriterion(code=code, title=code, unit=unit, required_value=Decimal(req),
                           sort_order=i)
        for i, (code, unit, req) in enumerate(rows)
    ]


WHITE = _criteria(
    ("hours", CriterionUnit.hours, 100),
    ("attendance", CriterionUnit.attendance_pct, 70),
    ("topics", CriterionUnit.topics_ratio, 30),
    ("months", CriterionUnit.months_in_belt, 12),
)


def test_all_criteria_met_means_ready():
    r = ps.evaluate_criteria(WHITE, ps.Metrics(hours=120, months_in_belt=12, topics_pct=30,
                                               attendance_pct=71, competitions=0))
    assert r.ready is True
    assert r.readiness_pct == 100
    assert all(c.met for c in r.criteria)


def test_partial_progress_is_averaged_and_capped():
    # часы 200/100 → 1.0 (не 2.0), посещаемость 35/70 → 0.5, темы 15/30 → 0.5, месяцы 3/12 → 0.25
    r = ps.evaluate_criteria(WHITE, ps.Metrics(hours=200, months_in_belt=3, topics_pct=15,
                                               attendance_pct=35, competitions=0))
    assert r.ready is False
    assert r.readiness_pct == 56  # (1 + 0.5 + 0.5 + 0.25) / 4 = 56.25 → вниз
    met = {c.code: c.met for c in r.criteria}
    assert met == {"hours": True, "attendance": False, "topics": False, "months": False}
    assert {c.code: c.current_value for c in r.criteria}["hours"] == 200


def test_no_attendance_data_counts_as_zero_not_as_met():
    r = ps.evaluate_criteria(WHITE, ps.Metrics(hours=0, months_in_belt=0, topics_pct=0,
                                               attendance_pct=None, competitions=0))
    assert r.readiness_pct == 0
    assert {c.code: c.current_value for c in r.criteria}["attendance"] == 0


def test_manual_criterion_is_never_met_automatically():
    crit = _criteria(("hours", CriterionUnit.hours, 1), ("kata", CriterionUnit.manual, 1))
    r = ps.evaluate_criteria(crit, ps.Metrics(hours=5, months_in_belt=0, topics_pct=0,
                                              attendance_pct=None, competitions=0))
    assert r.ready is False
    assert r.readiness_pct == 50
    assert r.criteria[1].current_value is None


def test_belt_without_criteria_is_not_ready():
    r = ps.evaluate_criteria([], ps.Metrics(0, 0, 0, None, 0))
    assert r.readiness_pct is None and r.ready is False


# ── Посещаемость и часы (с базой) ───────────────────────────────────────


@pytest.fixture
def march(club, make_user, make_session, attend, join_group):
    """Март 2025: ученик в bjj-adults с 1 марта по 20 марта."""
    s = make_user()
    join_group(s, club.bjj_adults, joined_at=date(2025, 3, 1), left_at=date(2025, 3, 20))
    g = club.bjj_adults
    before_join = make_session(g, datetime(2025, 2, 25, 19))
    trained = make_session(g, datetime(2025, 3, 3, 19))           # 90 мин, тренировался
    observed = make_session(g, datetime(2025, 3, 5, 19))          # наблюдатель
    make_session(g, datetime(2025, 3, 7, 19))                     # пропуск
    make_session(g, datetime(2025, 3, 10, 19), status=SessionStatus.cancelled)
    make_session(g, datetime(2025, 3, 24, 19))                    # уже вышел из группы
    other = make_session(club.grappling_adults, datetime(2025, 3, 12, 20), minutes=60)
    attend(trained, s)
    attend(observed, s, Participation.observer)
    attend(other, s)  # чужая группа, пришёл сам
    return s, before_join


def test_visit_stats_counts_expected_and_attended(db, march):
    student, _ = march
    st = stats_service.visit_stats(db, [student.id], now=NOW)[student.id]
    # всего: 03.03, 05.03, 07.03, 12.03 (чужая группа); был на трёх
    assert (st.present, st.total) == (3, 4)
    assert st.attendance_pct == 75.0
    # 1.5 ч (03.03) + 1 ч (12.03); наблюдатель часов не получает
    assert st.hours == 2.5


def test_visit_stats_by_discipline_and_period(db, club, march):
    student, _ = march
    st = stats_service.visit_stats(db, [student.id], discipline_id=club.bjj.id, now=NOW)[student.id]
    assert (st.present, st.total, st.hours) == (2, 3, 1.5)
    assert st.attendance_pct == 66.7

    st = stats_service.visit_stats(db, [student.id], since=date(2025, 3, 6),
                                   until=date(2025, 3, 31), now=NOW)[student.id]
    assert (st.present, st.total) == (1, 2)


def test_future_session_is_not_an_absence(db, club, make_user, make_session, join_group):
    s = make_user()
    join_group(s, club.bjj_adults, joined_at=date(2025, 3, 1))
    make_session(club.bjj_adults, datetime(2025, 4, 1, 19))  # вечером, сейчас полдень
    st = stats_service.visit_stats(db, [s.id], now=NOW)[s.id]
    assert st.total == 0 and st.attendance_pct is None


# ── Путь к следующему поясу (с базой) ───────────────────────────────────


def test_progress_from_real_data(db, club, make_user, make_session, attend, join_group):
    s = make_user(join_date=date(2024, 12, 1))
    db.add(Promotion(student_id=s.id, discipline_id=club.bjj.id, to_belt_id=club.white.id,
                     stripes=2, promoted_at=date(2025, 1, 1)))
    join_group(s, club.bjj_adults, joined_at=date(2025, 1, 1))
    for day in (3, 5):
        attend(make_session(club.bjj_adults, datetime(2025, 3, day, 19)), s)
    make_session(club.bjj_adults, datetime(2025, 3, 7, 19))  # пропуск
    # до начала пояса — в «за пояс» не входит, в «всего» входит
    attend(make_session(club.bjj_adults, datetime(2024, 12, 20, 19)), s)
    db.add(StudentTopicProgress(student_id=s.id, topic_id=club.techniques[0].id,
                                status=TopicProgressStatus.mastered))
    # освоенный раздел — не техника и в счёт не идёт
    db.add(StudentTopicProgress(student_id=s.id, topic_id=club.sections[0].id,
                                status=TopicProgressStatus.mastered))
    db.add(StudentTopicProgress(student_id=s.id, topic_id=club.techniques[1].id,
                                status=TopicProgressStatus.learning))
    db.flush()

    [p] = ps.progress_for_student(db, s, today=TODAY, now=NOW)
    assert p.current_belt.code == "white" and p.stripes == 2 and not p.is_default_belt
    assert p.belt_since == date(2025, 1, 1)
    assert (p.days_in_belt, p.months_in_belt) == (90, 3)
    assert p.next_belt.code == "blue"
    assert (p.topics_mastered, p.topics_total) == (1, 4)
    assert (p.training_hours_in_belt, p.training_hours_total) == (3.0, 4.5)
    assert p.attendance_pct_in_belt == 66.7

    crit = {c.code: c for c in p.criteria}
    assert crit["mat_hours"].met and crit["mat_hours"].current_value == 3.0
    assert crit["attendance"].met
    assert crit["months"].met and crit["months"].current_value == 3
    assert not crit["topics"].met and crit["topics"].current_value == 25.0
    assert p.readiness_pct == 87  # (1 + 1 + 0.5 + 1) / 4
    assert p.ready_for_promotion is False

    db.add(StudentTopicProgress(student_id=s.id, topic_id=club.techniques[2].id,
                                status=TopicProgressStatus.mastered))
    db.flush()
    [p] = ps.progress_for_student(db, s, today=TODAY, now=NOW)
    assert p.readiness_pct == 100
    assert p.ready_for_promotion is True


def test_progress_without_promotions_for_kid(db, club, make_user):
    kid = make_user(birth_date=date(2016, 5, 5), join_date=date(2025, 3, 1))
    [p] = ps.progress_for_student(db, kid, "bjj", today=TODAY, now=NOW)
    assert p.current_belt.code == "kids_white" and p.is_default_belt
    assert p.next_belt.code == "kids_grey"
    assert p.criteria == [] and p.readiness_pct is None  # детские критерии не заведены
    assert p.training_hours_total == 0.0 and p.attendance_pct_total is None


def test_student_without_disciplines_has_empty_progress(db, club, make_user):
    assert ps.progress_for_student(db, make_user(), today=TODAY, now=NOW) == []
