from datetime import date, timedelta

import pytest

from app.dates import HOLIDAYS, add_working_days, holiday, working_days
from app.demo import PEOPLE, sample_leave


def test_weekends_and_holidays_are_not_counted():
    assert working_days(date(2027, 1, 4), date(2027, 1, 8)) == 5
    assert working_days(date(2027, 1, 4), date(2027, 1, 10)) == 5
    assert working_days(date(2027, 1, 18), date(2027, 1, 22)) == 4  # Cavadee on the Friday
    assert working_days(date(2027, 1, 2), date(2027, 1, 3)) == 0


def test_official_holidays():
    assert len([d for d in HOLIDAYS if d.year == 2027]) == 16
    assert len([d for d in HOLIDAYS if d.year == 2026]) == 14  # two share 1 February
    assert holiday(date(2027, 9, 6)) and holiday(date(2027, 11, 1))[0] == "All Saints Day"
    assert holiday(date(2027, 3, 10))[0].startswith("Eid") and "confirm" in holiday(date(2027, 3, 10))[0]
    assert holiday(date(2027, 8, 15)) is None and holiday(date(2026, 8, 15))
    weekdays = {(1, 1): 4, (1, 22): 4, (2, 1): 0, (3, 10): 2, (3, 12): 4, (4, 7): 2, (9, 6): 0, (10, 29): 4, (11, 1): 0, (11, 2): 1}
    for (month, day), weekday in weekdays.items():
        assert date(2027, month, day).weekday() == weekday and holiday(date(2027, month, day))


def test_add_working_days_skips_weekends():
    assert add_working_days(date(2027, 1, 8), 2) == date(2027, 1, 11)
    assert add_working_days(date(2027, 1, 9), 1) == date(2027, 1, 11)


@pytest.mark.parametrize("offset", range(0, 366, 3))
def test_sample_leave_is_valid_whatever_day_the_demo_starts(offset):
    now = date(2026, 12, 3) + timedelta(offset)
    taken = {}
    for person, _kind, start, end, days, _status, _note in sample_leave(now):
        assert start <= end and start.year == end.year and days > 0
        for s, e in taken.setdefault(person, []):
            assert end < s or start > e, "sample requests overlap"
        taken[person].append((start, end))


def test_everyone_has_a_manager_except_the_director():
    numbers = {p[0] for p in PEOPLE}
    assert [p[0] for p in PEOPLE if p[6] is None] == [1]
    assert all(p[6] in numbers for p in PEOPLE if p[6])
