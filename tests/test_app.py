"""Tests that use a real database (TEST_DATABASE_URL, which is emptied first)."""

import os
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
if (ROOT / ".env").exists():
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
        if re.match(r"^[A-Z_]+=", line):
            key, value = line.split("=", 1)
            os.environ.setdefault(key, value)
if "TEST_DATABASE_URL" not in os.environ:
    pytest.skip("TEST_DATABASE_URL is not set", allow_module_level=True)
assert os.environ["TEST_DATABASE_URL"].split("?")[0].endswith("_test"), "The test database's name must end in _test"
os.environ["DATABASE_URL"] = os.environ["TEST_DATABASE_URL"]

from fastapi.testclient import TestClient  # noqa: E402

from app import db, main  # noqa: E402
from app.dates import add_working_days, today  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def tables():
    with db.transaction() as conn:
        conn.execute(db.SCHEMA.read_text(encoding="utf-8"))
    yield
    db.pool().close()


client = TestClient(main.app)


class Visitor:
    def __init__(self, role="employee"):
        main._hits.clear()
        self.token = client.post("/api/demo", json={"role": role}).json()["token"]

    def switch(self, role):
        self.token = self.post("/api/demo/switch", {"role": role}).json()["token"]
        return self

    def _send(self, method, path, body=None):
        return client.request(method, path, json=body, headers={"Authorization": f"Bearer {self.token}"})

    def get(self, path):
        return self._send("GET", path)

    def post(self, path, body=None):
        return self._send("POST", path, body)

    def patch(self, path, body):
        return self._send("PATCH", path, body)

    def put(self, path, body):
        return self._send("PUT", path, body)


def code(response):
    return response.json()["error"]["code"]


def free_dates(days=2, ahead=60):
    """Working dates inside one year, far from the sample leave."""
    start = add_working_days(today() + timedelta(ahead), 1)
    end = add_working_days(start, days)
    if start.year != end.year:
        start = add_working_days(date(end.year, 1, 3), 1)
        end = add_working_days(start, days)
    return {"kind": "annual", "start": start.isoformat(), "end": end.isoformat()}


# --- Leave -----------------------------------------------------------------


def test_request_then_approve_changes_the_balance():
    v = Visitor()
    dates = free_dates(3)
    assert v.post("/api/leave/preview", dates).json()["days"] == 3
    made = v.post("/api/leave", {**dates, "note": "Trip"})
    assert made.status_code == 201
    request_id = made.json()["id"]
    v.switch("manager")
    assert request_id in [r["id"] for r in v.get("/api/approvals").json()]
    assert v.post(f"/api/approvals/{request_id}", {"approve": True}).json() == {"status": "approved"}
    v.switch("employee")
    mine = next(r for r in v.get("/api/leave").json() if r["id"] == request_id)
    assert mine["status"] == "approved" and mine["decided_by"] == "Dev Rajcoomar"


def test_preview_saves_nothing():
    v = Visitor()
    before = v.get("/api/leave").json()
    v.post("/api/leave/preview", free_dates())
    assert v.get("/api/leave").json() == before


@pytest.mark.parametrize("change, expected", [
    ({"start": "2020-01-06", "end": "2020-01-07"}, "annual_future"),
    ({"kind": "holiday"}, "bad_input"),
    ({"start": "2027-02-30"}, "bad_input"),
    ({"extra": 1}, "bad_input"),
    ({"start": (today() + timedelta(900)).isoformat(), "end": (today() + timedelta(901)).isoformat()}, "too_far"),
])
def test_bad_requests_are_refused(change, expected):
    r = Visitor().post("/api/leave", {**free_dates(), **change})
    assert r.status_code == 400 and code(r) == expected


def test_end_before_start_weekends_and_two_years():
    v = Visitor()
    saturday = today() + timedelta((5 - today().weekday()) % 7 + 7)
    r = v.post("/api/leave", {"kind": "annual", "start": saturday.isoformat(), "end": (saturday + timedelta(1)).isoformat()})
    assert code(r) == "no_working_days"
    d = free_dates(2)
    assert code(v.post("/api/leave", {**d, "start": d["end"], "end": d["start"]})) == "end_before_start"
    year = today().year
    r = v.post("/api/leave", {"kind": "annual", "start": f"{year}-12-31", "end": f"{year + 1}-01-05"})
    assert code(r) in ("two_years", "annual_future")


def test_a_year_without_official_holidays_is_refused():
    from app.dates import YEARS
    day = date(max(YEARS) + 1, 1, 5)
    r = Visitor().post("/api/leave", {"kind": "annual", "start": day.isoformat(), "end": day.isoformat()})
    assert code(r) == ("year_not_ready" if day <= today() + timedelta(400) else "too_far")


def test_too_many_days():
    v = Visitor()
    start = date(today().year + 1, 1, 4)
    end = min(start + timedelta(80), today() + timedelta(399))
    r = v.post("/api/leave", {"kind": "annual", "start": start.isoformat(), "end": end.isoformat()})
    assert r.status_code == 409 and code(r) == "not_enough"


def test_old_sick_leave_is_refused():
    day = today() - timedelta(20)
    r = Visitor().post("/api/leave", {"kind": "sick", "start": day.isoformat(), "end": day.isoformat()})
    assert code(r) in ("sick_too_old",)


def test_same_request_ten_times_at_once_is_saved_once():
    v = Visitor()
    dates = free_dates(2)
    with ThreadPoolExecutor(10) as many:
        results = [r.status_code for r in many.map(lambda _: v.post("/api/leave", dates), range(10))]
    assert sorted(results) == [201] + [409] * 9


def test_requests_at_once_cannot_spend_more_days_than_are_left():
    v = Visitor()
    v.switch("hr")
    maya = next(p for p in v.get("/api/staff").json() if p["first_name"] == "Maya")
    year = today().year + 1
    assert v.patch(f"/api/staff/{maya['id']}", {"annual_days": 5}).status_code == 200
    v.switch("employee")
    weeks, day = [], date(year, 6, 1)
    while len(weeks) < 6 and day < today() + timedelta(390):
        if day.weekday() == 0:
            weeks.append({"kind": "annual", "start": day.isoformat(), "end": (day + timedelta(2)).isoformat()})
        day += timedelta(1)
    with ThreadPoolExecutor(6) as many:
        done = list(many.map(lambda w: v.post("/api/leave", w), weeks))
    assert sum(r.status_code == 201 for r in done) == 1, "5 days allow only one 3-day request"


def test_two_people_deciding_at_once_only_one_counts():
    v = Visitor()
    request_id = v.post("/api/leave", free_dates()).json()["id"]
    manager = v.switch("manager").token
    hr = v.switch("hr").token

    def send(args):
        token, approve = args
        return client.post(f"/api/approvals/{request_id}", json={"approve": approve}, headers={"Authorization": f"Bearer {token}"})

    with ThreadPoolExecutor(8) as many:
        codes = [r.status_code for r in many.map(send, [(manager, True), (hr, False)] * 4)]
    assert codes.count(200) == 1 and codes.count(409) == 7


def test_cancel_gives_the_days_back_and_cannot_be_approved():
    v = Visitor()
    dates = free_dates(3)
    first = v.post("/api/leave/preview", dates).json()["left_now"]
    request_id = v.post("/api/leave", dates).json()["id"]
    assert v.post(f"/api/leave/{request_id}/cancel").status_code == 200
    assert v.post("/api/leave/preview", dates).json()["left_now"] == first
    assert code(v.post(f"/api/leave/{request_id}/cancel")) == "cannot_cancel"
    v.switch("manager")
    assert code(v.post(f"/api/approvals/{request_id}", {"approve": True})) == "already_decided"


# --- Who may do what -------------------------------------------------------


def test_nobody_approves_their_own_leave():
    for role in ("manager", "hr"):
        v = Visitor(role)
        request_id = v.post("/api/leave", free_dates()).json()["id"]
        assert request_id not in [r["id"] for r in v.get("/api/approvals").json()]
        r = v.post(f"/api/approvals/{request_id}", {"approve": True})
        assert r.status_code == 403 and code(r) == "own_request"


def test_manager_sees_and_decides_only_their_own_team():
    v = Visitor("hr")
    everyone = v.get("/api/approvals").json()
    other = next(r for r in everyone if r["department"] == "Design")
    v.switch("manager")
    mine = v.get("/api/approvals").json()
    assert mine and {r["department"] for r in mine} == {"Engineering"}
    assert v.post(f"/api/approvals/{other['id']}", {"approve": True}).status_code == 404


def test_hr_pages_are_closed_to_others():
    for role in ("employee", "manager"):
        v = Visitor(role)
        for method, path, body in [
            ("GET", "/api/staff", None), ("GET", "/api/activity", None), ("PATCH", "/api/staff/1", {"annual_days": 60}),
            ("PUT", "/api/policies/travel/en", {"title": "x", "sections": [{"heading": "a", "text": "b"}]}),
            ("POST", "/api/staff", {"first_name": "A", "last_name": "B", "email": "a@example.com", "job": "J",
                                    "department": "D", "manager_id": 1, "start_date": "2026-01-05"}),
        ]:
            assert v._send(method, path, body).status_code == 403, (role, path)
    assert Visitor("employee").get("/api/approvals").status_code == 403


def test_colleagues_never_see_the_type_or_note_of_leave():
    v = Visitor()
    start, end = today() - timedelta(30), today() + timedelta(60)
    response = v.get(f"/api/calendar?start={start}&end={end}")
    away = response.json()["away"]
    assert away and all(set(a) == {"first_name", "last_name", "start_date", "end_date"} for a in away)
    assert "sick" not in response.text and "Trip to Rodrigues" not in response.text


def test_hr_cannot_raise_their_own_allowance():
    v = Visitor("hr")
    me = v.get("/api/me").json()["id"]
    assert code(v.patch(f"/api/staff/{me}", {"annual_days": 60})) == "own_record"


def test_no_sign_in_bad_sign_in_and_switching():
    assert client.get("/api/me").status_code == 401
    assert client.get("/api/me", headers={"Authorization": "Bearer nonsense"}).status_code == 401
    v = Visitor()
    assert v.post("/api/demo/switch", {"role": "boss"}).status_code == 400


# --- One visitor can never reach another's data ----------------------------


def test_visitors_are_kept_apart():
    a, b = Visitor(), Visitor("hr")
    request_id = a.post("/api/leave", {**free_dates(), "note": "SECRET-A"}).json()["id"]
    a_person = a.get("/api/me").json()["id"]
    assert b.post(f"/api/approvals/{request_id}", {"approve": True}).status_code == 404
    assert b.post(f"/api/leave/{request_id}/cancel").status_code == 404
    assert b.patch(f"/api/staff/{a_person}", {"annual_days": 0}).status_code == 404
    for path in ("/api/approvals", "/api/staff", "/api/activity", "/api/leave"):
        assert "SECRET-A" not in b.get(path).text
        ids = re.findall(r'"(?:id|employee_id)":(\d+)', b.get(path).text)
        assert str(a_person) not in ids
    # Not even as someone's manager.
    someone = b.get("/api/staff").json()[0]["id"]
    assert code(b.patch(f"/api/staff/{someone}", {"manager_id": a_person})) == "bad_manager"
    # Changing company rules touches only your own copy.
    b.put("/api/policies/travel/en", {"title": "CHANGED", "sections": [{"heading": "h", "text": "t"}]})
    assert "CHANGED" in b.get("/api/policies?lang=en").text
    assert "CHANGED" not in a.get("/api/policies?lang=en").text


def test_the_database_itself_refuses_to_mix_visitors():
    import psycopg

    a, b = Visitor().get("/api/me").json()["id"], Visitor().get("/api/me").json()["id"]
    with pytest.raises(psycopg.errors.ForeignKeyViolation), db.transaction() as conn:
        conn.execute("UPDATE employees SET manager_id = %s WHERE id = %s", (b, a))


# --- HR --------------------------------------------------------------------


def test_hr_adds_and_changes_staff():
    v = Visitor("hr")
    staff = v.get("/api/staff").json()
    assert len(staff) == 24
    boss = next(p for p in staff if p["role"] == "manager")["id"]
    new = {"first_name": "New", "last_name": "Person", "email": "new.person@example.com", "job": "Tester",
           "department": "Engineering", "manager_id": boss, "start_date": "2026-12-01"}
    assert v.post("/api/staff", new).status_code == 201
    assert code(v.post("/api/staff", {**new, "email": "NEW.person@example.com"})) == "email_used"
    assert code(v.post("/api/staff", {**new, "email": "real@gmail.com"})) == "demo_email"
    assert "staff_added" in [a["action"] for a in v.get("/api/activity").json()]


def test_managers_cannot_go_in_a_circle_and_teams_are_not_left_alone():
    v = Visitor("hr")
    staff = {p["first_name"]: p for p in v.get("/api/staff").json()}
    r = v.patch(f"/api/staff/{staff['Nadia']['id']}", {"manager_id": staff["Dev"]["id"]})
    assert code(r) == "manager_loop"
    assert code(v.patch(f"/api/staff/{staff['Rachel']['id']}", {"active": False})) == "has_team"
    assert code(v.patch(f"/api/staff/{staff['Maya']['id']}", {"active": False})) == "demo_person"
    assert v.patch(f"/api/staff/{staff['Alan']['id']}", {"active": False}).status_code == 200


def test_lowering_the_allowance_blocks_approval():
    v = Visitor()
    request_id = v.post("/api/leave", free_dates(5)).json()["id"]
    v.switch("hr")
    maya = next(p for p in v.get("/api/staff").json() if p["first_name"] == "Maya")
    v.patch(f"/api/staff/{maya['id']}", {"annual_days": 0, "carried_days": 0})
    assert code(v.post(f"/api/approvals/{request_id}", {"approve": True})) == "not_enough_now"
    assert v.post(f"/api/approvals/{request_id}", {"approve": False, "comment": "Sorry"}).status_code == 200


def test_rules_exist_in_both_languages():
    v = Visitor()
    en, fr = v.get("/api/policies?lang=en").json(), v.get("/api/policies?lang=fr").json()
    assert [p["slug"] for p in en] == [p["slug"] for p in fr] and len(en) == 6
    assert all(len(a["sections"]) == len(b["sections"]) for a, b in zip(en, fr))


# --- Clean-up and limits ---------------------------------------------------


def test_cleanup_needs_the_secret():
    v = Visitor()
    assert client.get("/api/cron/cleanup").status_code == 401
    assert client.get("/api/cron/cleanup", headers={"Authorization": "Bearer é".encode("latin-1")}).status_code == 401
    assert v.get("/api/me").status_code == 200


def test_cleanup_removes_everything():
    v = Visitor()
    r = client.get("/api/cron/cleanup", headers={"Authorization": f"Bearer {os.environ['CRON_SECRET']}"})
    assert r.status_code == 200 and r.json()["removed"] >= 1
    assert v.get("/api/me").status_code == 401
    with db.transaction() as conn:
        for table in ("employees", "leave_requests", "policies", "activity"):
            assert conn.execute(f"SELECT count(*) AS n FROM {table}").fetchone()["n"] == 0


def test_too_many_demos_from_one_address():
    main._hits.clear()
    codes = [client.post("/api/demo", json={"role": "employee"}).status_code for _ in range(22)]
    assert codes.count(201) == 20 and codes[-1] == 429
    main._hits.clear()
