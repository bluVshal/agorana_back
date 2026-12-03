"""Working days, in Mauritius time. No database here, so it is easy to test."""

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

ZONE = ZoneInfo("Indian/Mauritius")

# Official Mauritius public holidays, from the Prime Minister's Office:
# 2026: General Notice No. 611 of 2026. 2027: General Notice No. 1088 of 2026.
# Eid-Ul-Fitr depends on the moon: check the date when it is confirmed.
# Add each new year here when its notice comes out.
HOLIDAYS = {
    date(2026, 1, 1): ("New Year", "Nouvel An"),
    date(2026, 1, 2): ("New Year", "Nouvel An"),
    date(2026, 2, 1): ("Abolition of Slavery; Thaipoosam Cavadee", "Abolition de l’esclavage ; Thaipoosam Cavadee"),
    date(2026, 2, 15): ("Maha Shivaratree", "Maha Shivaratree"),
    date(2026, 2, 17): ("Chinese Spring Festival", "Fête du Printemps chinoise"),
    date(2026, 3, 12): ("Independence Day and Republic Day", "Fête de l’Indépendance et de la République"),
    date(2026, 3, 19): ("Ougadi", "Ougadi"),
    date(2026, 3, 21): ("Eid-Ul-Fitr", "Eid-Ul-Fitr"),
    date(2026, 5, 1): ("Labour Day", "Fête du Travail"),
    date(2026, 8, 15): ("Assumption of the Blessed Virgin Mary", "Assomption de la Vierge Marie"),
    date(2026, 9, 15): ("Ganesh Chaturthi", "Ganesh Chaturthi"),
    date(2026, 11, 2): ("Arrival of Indentured Labourers", "Arrivée des travailleurs engagés"),
    date(2026, 11, 8): ("Divali", "Divali"),
    date(2026, 12, 25): ("Christmas", "Noël"),
    date(2027, 1, 1): ("New Year", "Nouvel An"),
    date(2027, 1, 2): ("New Year", "Nouvel An"),
    date(2027, 1, 22): ("Thaipoosam Cavadee", "Thaipoosam Cavadee"),
    date(2027, 2, 1): ("Abolition of Slavery", "Abolition de l’esclavage"),
    date(2027, 2, 6): ("Chinese Spring Festival", "Fête du Printemps chinoise"),
    date(2027, 3, 6): ("Maha Shivaratree", "Maha Shivaratree"),
    date(2027, 3, 10): ("Eid-Ul-Fitr (to be confirmed)", "Eid-Ul-Fitr (à confirmer)"),
    date(2027, 3, 12): ("Independence Day and Republic Day", "Fête de l’Indépendance et de la République"),
    date(2027, 4, 7): ("Ougadi", "Ougadi"),
    date(2027, 5, 1): ("Labour Day", "Fête du Travail"),
    date(2027, 9, 5): ("Ganesh Chaturthi", "Ganesh Chaturthi"),
    date(2027, 9, 6): ("Holiday after Ganesh Chaturthi", "Congé après Ganesh Chaturthi"),
    date(2027, 10, 29): ("Divali", "Divali"),
    date(2027, 11, 1): ("All Saints Day", "Toussaint"),
    date(2027, 11, 2): ("Arrival of Indentured Labourers", "Arrivée des travailleurs engagés"),
    date(2027, 12, 25): ("Christmas", "Noël"),
}
YEARS = {day.year for day in HOLIDAYS}


def today() -> date:
    return datetime.now(ZONE).date()


def holiday(day: date):
    """The (English, French) name of the holiday on a day, or None."""
    return HOLIDAYS.get(day)


def is_working_day(day: date) -> bool:
    return day.weekday() < 5 and holiday(day) is None


def working_days(start: date, end: date) -> int:
    """How many working days there are from start to end, both included."""
    return sum(is_working_day(start + timedelta(n)) for n in range((end - start).days + 1))


def add_working_days(start: date, count: int) -> date:
    """The last day of `count` working days that begin on or after `start`."""
    day = start
    while not is_working_day(day):
        day += timedelta(1)
    while count > 1:
        day += timedelta(1)
        if is_working_day(day):
            count -= 1
    return day


def holidays_between(start: date, end: date):
    for n in range((end - start).days + 1):
        day = start + timedelta(n)
        name = holiday(day)
        if name:
            yield day, name
