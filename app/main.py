import hmac
import json
import logging
import os
import time
from collections import defaultdict, deque
from datetime import date
from typing import Annotated, Literal

import psycopg
from fastapi import FastAPI, Header, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints

from . import ai, assistant, leave
from .auth import Person, make_token
from .dates import holidays_between, today
from .db import transaction
from .demo import create_workspace, play
from .errors import AppError, not_found

app = FastAPI(title="Agorana HR", docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in os.environ.get("CLIENT_URLS", "http://localhost:5182").split(",")],
    allow_methods=["GET", "POST", "PATCH", "PUT"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.middleware("http")
async def safe_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Robots-Tag"] = "noindex, nofollow"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cache-Control"] = "no-store"
    return response


def problem(status: int, code: str, message: str, params=None):
    return JSONResponse({"error": {"code": code, "message": message, "params": params or {}}}, status)


@app.exception_handler(AppError)
async def app_error(_request, error: AppError):
    return problem(error.status, error.code, error.message, error.params)


@app.exception_handler(RequestValidationError)
async def bad_input(_request, _error):
    return problem(400, "bad_input", "Some of the information is missing or not valid.")


@app.exception_handler(Exception)
async def unexpected(_request, error):
    logging.exception("Unexpected error", exc_info=error)
    return problem(500, "server", "Something went wrong on our side. Please try again.")


# A simple limit per address. Each server copy counts on its own, and the number
# of demo workspaces is limited in the database as well.
_hits: dict[str, deque] = defaultdict(deque)


def slow_down(request: Request, limit: int, seconds: int = 900):
    address = (request.headers.get("x-real-ip") if os.environ.get("VERCEL") else None) or (request.client.host if request.client else "?")
    hits, now = _hits[address], time.monotonic()
    while hits and hits[0] < now - seconds:
        hits.popleft()
    if len(hits) >= limit:
        raise AppError(429, "too_many", "Too many tries. Please wait a few minutes.")
    hits.append(now)
    if len(_hits) > 5000:
        _hits.clear()


Role = Literal["employee", "manager", "hr"]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
RequestId = Annotated[int, Field(ge=1, le=2**62)]


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class RoleBody(Body):
    role: Role


class LeaveDates(Body):
    kind: Literal["annual", "sick"]
    start: date
    end: date


class LeaveBody(LeaveDates):
    note: Annotated[str, StringConstraints(max_length=300)] | None = None


class DecisionBody(Body):
    approve: bool
    comment: Annotated[str, StringConstraints(max_length=300)] | None = None


class StaffBody(Body):
    first_name: Text
    last_name: Text
    email: EmailStr
    job: Text
    department: Text
    manager_id: RequestId
    start_date: date


class StaffChange(Body):
    job: Text | None = None
    department: Text | None = None
    manager_id: RequestId | None = None
    annual_days: Annotated[int, Field(ge=0, le=60)] | None = None
    carried_days: Annotated[int, Field(ge=0, le=10)] | None = None
    sick_days: Annotated[int, Field(ge=0, le=60)] | None = None
    active: bool | None = None


class Section(Body):
    heading: Text
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]


class PolicyBody(Body):
    title: Text
    sections: Annotated[list[Section], Field(min_length=1, max_length=12)]


# --- Start -----------------------------------------------------------------


@app.get("/api/health")
def health():
    return {"ok": True}


@app.post("/api/demo", status_code=201)
def start_demo(body: RoleBody, request: Request):
    slow_down(request, 20)
    with transaction() as conn:
        return {"token": make_token(play(conn, create_workspace(conn), body.role))}


@app.post("/api/demo/switch")
def switch_role(body: RoleBody, person: Person):
    """Plays another person, always inside the visitor's own workspace."""
    with transaction() as conn:
        return {"token": make_token(play(conn, person["workspace_id"], body.role))}


# --- Everyone --------------------------------------------------------------


@app.get("/api/me")
def me(person: Person):
    year = today().year
    with transaction() as conn:
        manager = conn.execute(
            "SELECT first_name, last_name FROM employees WHERE workspace_id = %s AND id = %s",
            (person["workspace_id"], person["manager_id"]),
        ).fetchone()
        waiting = 0
        if person["role"] != "employee":
            waiting = len(_to_decide(conn, person))
        return {
            "id": person["id"],
            "first_name": person["first_name"],
            "last_name": person["last_name"],
            "email": person["email"],
            "job": person["job"],
            "department": person["department"],
            "role": person["role"],
            "manager": manager and f"{manager['first_name']} {manager['last_name']}",
            "start_date": person["start_date"],
            "today": today(),
            "balances": [leave.balance(conn, person, kind, year) for kind in leave.KINDS],
            "waiting": waiting,
        }


@app.get("/api/leave")
def my_leave(person: Person):
    with transaction() as conn:
        return conn.execute(
            """SELECT l.id, l.kind, l.start_date, l.end_date, l.days, l.note, l.status, l.comment, l.created_at,
                      d.first_name || ' ' || d.last_name AS decided_by,
                      (l.status = 'pending' OR (l.status = 'approved' AND l.start_date > %s)) AS can_cancel
               FROM leave_requests l
               LEFT JOIN employees d ON d.workspace_id = l.workspace_id AND d.id = l.decided_by
               WHERE l.workspace_id = %s AND l.employee_id = %s ORDER BY l.start_date DESC, l.id DESC""",
            (today(), person["workspace_id"], person["id"]),
        ).fetchall()


@app.post("/api/leave/preview")
def preview_leave(body: LeaveDates, person: Person):
    """What a request would do, without saving anything."""
    with transaction() as conn:
        result = leave.check(conn, person, body.kind, body.start, body.end)
        return {
            **result,
            "away": leave.team_away(conn, person, body.start, body.end),
            "holidays": [{"date": d, "en": n[0], "fr": n[1]} for d, n in holidays_between(body.start, body.end)],
        }


@app.post("/api/leave", status_code=201)
def ask_leave(body: LeaveBody, person: Person):
    with transaction() as conn:
        return leave.create(conn, person, body.kind, body.start, body.end, body.note)


@app.post("/api/leave/{request_id}/cancel")
def cancel_leave(request_id: RequestId, person: Person):
    with transaction() as conn:
        leave.cancel(conn, person, request_id)
    return {"ok": True}


@app.get("/api/calendar")
def calendar(person: Person, start: date, end: date):
    if not 0 <= (end - start).days <= 92:
        raise AppError(400, "bad_input", "Choose a shorter period.")
    with transaction() as conn:
        return {
            "away": leave.team_away(conn, person, start, end),
            "holidays": [{"date": d, "en": n[0], "fr": n[1]} for d, n in holidays_between(start, end)],
        }


@app.get("/api/policies")
def policies(person: Person, lang: Literal["en", "fr"] = "en"):
    with transaction() as conn:
        return conn.execute(
            """SELECT slug, title, sections, updated_at FROM policies
               WHERE workspace_id = %s AND lang = %s ORDER BY position""",
            (person["workspace_id"], lang),
        ).fetchall()


class Question(Body):
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=400)]
    lang: Literal["en", "fr"] = "en"


@app.get("/api/assistant")
def assistant_status(_person: Person):
    return {"available": ai.available()}


@app.post("/api/assistant")
def ask_assistant(body: Question, person: Person):
    if not ai.available():
        raise AppError(503, "assistant_off", "The assistant is not available.")
    with transaction() as conn:
        assistant.count_question(conn, person)
        pages = conn.execute(
            "SELECT slug, title, sections FROM policies WHERE workspace_id = %s AND lang = %s ORDER BY position",
            (person["workspace_id"], body.lang),
        ).fetchall()
    rules = assistant.flat_rules(pages)
    # No database connection is held while the AI works.
    try:
        choice = assistant.choose(body.question, rules, today())
    except ai.AiError as error:
        logging.warning("Assistant: %s", error)
        raise AppError(503, "assistant_down", "The assistant can't answer right now.") from None
    with transaction() as conn:
        return assistant.answer(conn, person, choice, rules)


# --- Managers and HR -------------------------------------------------------


def _to_decide(conn, person):
    return conn.execute(
        """SELECT l.id, l.kind, l.start_date, l.end_date, l.days, l.note, l.created_at,
                  e.first_name, e.last_name, e.department, e.id AS employee_id
           FROM leave_requests l JOIN employees e ON e.workspace_id = l.workspace_id AND e.id = l.employee_id
           WHERE l.workspace_id = %(w)s AND l.status = 'pending' AND e.id <> %(me)s
             AND (%(role)s = 'hr' OR (%(role)s = 'manager' AND e.manager_id = %(me)s))
           ORDER BY l.start_date, l.id""",
        {"w": person["workspace_id"], "me": person["id"], "role": person["role"]},
    ).fetchall()


@app.get("/api/approvals")
def approvals(person: Person):
    leave.require_role(person, "manager", "hr")
    with transaction() as conn:
        rows = _to_decide(conn, person)
        people = {r["id"]: r for r in conn.execute(
            "SELECT * FROM employees WHERE workspace_id = %s AND id = ANY(%s)",
            (person["workspace_id"], [r["employee_id"] for r in rows]),
        ).fetchall()}
        for r in rows:
            employee = people[r["employee_id"]]
            r["left_if_approved"] = leave.balance(conn, employee, r["kind"], r["start_date"].year)["left"]
            r["away"] = leave.team_away(conn, employee, r["start_date"], r["end_date"])
        return rows


@app.post("/api/approvals/{request_id}")
def decide(request_id: RequestId, body: DecisionBody, person: Person):
    leave.require_role(person, "manager", "hr")
    with transaction() as conn:
        return {"status": leave.decide(conn, person, request_id, body.approve, body.comment)}


# --- HR --------------------------------------------------------------------


@app.get("/api/staff")
def staff(person: Person):
    leave.require_role(person, "hr")
    with transaction() as conn:
        rows = conn.execute(
            """SELECT e.id, e.first_name, e.last_name, e.email, e.job, e.department, e.role, e.manager_id, e.start_date,
                      e.annual_days, e.carried_days, e.sick_days, e.active, e.workspace_id,
                      m.first_name || ' ' || m.last_name AS manager,
                      COALESCE((SELECT sum(l.days) FROM leave_requests l
                        WHERE l.workspace_id = e.workspace_id AND l.employee_id = e.id AND l.kind = 'annual'
                          AND l.status IN ('pending', 'approved') AND extract(year FROM l.start_date) = %s), 0)::int AS used
               FROM employees e LEFT JOIN employees m ON m.workspace_id = e.workspace_id AND m.id = e.manager_id
               WHERE e.workspace_id = %s ORDER BY e.active DESC, e.last_name, e.first_name""",
            (today().year, person["workspace_id"]),
        ).fetchall()
    for r in rows:
        r["annual_left"] = r["annual_days"] + r["carried_days"] - r.pop("used")
        del r["workspace_id"]
    return rows


def _check_manager(conn, workspace, manager_id, employee_id=None):
    """A manager must be an active manager or HR, and not someone who reports to this person."""
    manager = conn.execute(
        "SELECT id FROM employees WHERE workspace_id = %s AND id = %s AND active AND role IN ('manager', 'hr')",
        (workspace, manager_id),
    ).fetchone()
    if not manager:
        raise AppError(400, "bad_manager", "Choose another manager.")
    if employee_id is None:
        return
    loop = conn.execute(
        """WITH RECURSIVE up AS (
             SELECT id, manager_id FROM employees WHERE workspace_id = %(w)s AND id = %(m)s
             UNION SELECT e.id, e.manager_id FROM employees e JOIN up ON e.id = up.manager_id WHERE e.workspace_id = %(w)s)
           SELECT 1 FROM up WHERE id = %(e)s""",
        {"w": workspace, "m": manager_id, "e": employee_id},
    ).fetchone()
    if loop:
        raise AppError(400, "manager_loop", "That person reports to this employee.")


@app.post("/api/staff", status_code=201)
def add_staff(body: StaffBody, person: Person):
    leave.require_role(person, "hr")
    if not str(body.email).lower().endswith("@example.com"):
        raise AppError(400, "demo_email", "Use an @example.com address. This demo must not hold real details.")
    with transaction() as conn:
        # Waits for other changes in this workspace, so the limit can't be passed.
        conn.execute("SELECT 1 FROM workspaces WHERE id = %s FOR UPDATE", (person["workspace_id"],))
        count = conn.execute("SELECT count(*) AS n FROM employees WHERE workspace_id = %s", (person["workspace_id"],)).fetchone()["n"]
        if count >= 60:
            raise AppError(409, "staff_full", "The demo company can have up to 60 people.")
        _check_manager(conn, person["workspace_id"], body.manager_id)
        try:
            row = conn.execute(
                """INSERT INTO employees (workspace_id, first_name, last_name, email, job, department, role, manager_id, start_date)
                   VALUES (%s, %s, %s, lower(%s), %s, %s, 'employee', %s, %s) RETURNING id""",
                (person["workspace_id"], body.first_name, body.last_name, str(body.email), body.job,
                 body.department, body.manager_id, body.start_date),
            ).fetchone()
        except psycopg.errors.UniqueViolation:
            raise AppError(409, "email_used", "Someone already has that email address.") from None
        leave.log(conn, person, "staff_added", f"{body.first_name} {body.last_name}")
    return row


@app.patch("/api/staff/{employee_id}")
def change_staff(employee_id: RequestId, body: StaffChange, person: Person):
    leave.require_role(person, "hr")
    changes = body.model_dump(exclude_none=True)
    if not changes:
        raise AppError(400, "bad_input", "Nothing to change.")
    allowances = {"annual_days", "carried_days", "sick_days"}
    if employee_id == person["id"] and (allowances & changes.keys() or "active" in changes):
        raise AppError(403, "own_record", "Ask another HR colleague to change your own record.")
    with transaction() as conn:
        conn.execute("SELECT 1 FROM workspaces WHERE id = %s FOR UPDATE", (person["workspace_id"],))
        employee = leave.lock_employee(conn, person["workspace_id"], employee_id)
        if "manager_id" in changes:
            _check_manager(conn, person["workspace_id"], changes["manager_id"], employee_id)
        if changes.get("active") is False:
            team = conn.execute(
                "SELECT 1 FROM employees WHERE workspace_id = %s AND manager_id = %s AND active LIMIT 1",
                (person["workspace_id"], employee_id),
            ).fetchone()
            if team:
                raise AppError(409, "has_team", "Give this person’s team another manager first.")
            # These three are the people a visitor plays.
            if employee["seed_no"] in (2, 4, 5):
                raise AppError(409, "demo_person", "This person is needed for the demo.")
        # Column names come from the fixed list in StaffChange, never from the visitor.
        fields = ", ".join(f"{name} = %({name})s" for name in changes)
        conn.execute(f"UPDATE employees SET {fields} WHERE workspace_id = %(w)s AND id = %(id)s",
                     {**changes, "w": person["workspace_id"], "id": employee_id})
        leave.log(conn, person, "staff_changed", f"{employee['first_name']} {employee['last_name']}: {', '.join(changes)}")
    return {"ok": True}


@app.put("/api/policies/{slug}/{lang}")
def change_policy(slug: Annotated[str, Field(max_length=60)], lang: Literal["en", "fr"], body: PolicyBody, person: Person):
    leave.require_role(person, "hr")
    with transaction() as conn:
        row = conn.execute(
            """UPDATE policies SET title = %s, sections = %s, updated_at = now()
               WHERE workspace_id = %s AND slug = %s AND lang = %s RETURNING slug""",
            (body.title, json.dumps([s.model_dump() for s in body.sections]), person["workspace_id"], slug, lang),
        ).fetchone()
        if not row:
            raise not_found()
        leave.log(conn, person, "policy_changed", f"{body.title} ({lang})")
    return {"ok": True}


@app.get("/api/activity")
def activity(person: Person, limit: Annotated[int, Query(ge=1, le=100)] = 50):
    leave.require_role(person, "hr")
    with transaction() as conn:
        return conn.execute(
            """SELECT a.id, a.action, a.about, a.created_at, e.first_name || ' ' || e.last_name AS actor
               FROM activity a JOIN employees e ON e.workspace_id = a.workspace_id AND e.id = a.actor_id
               WHERE a.workspace_id = %s ORDER BY a.id DESC LIMIT %s""",
            (person["workspace_id"], limit),
        ).fetchall()


# --- Nightly clean-up ------------------------------------------------------


@app.get("/api/cron/cleanup")
def cleanup(authorization: Annotated[str | None, Header()] = None):
    secret = os.environ.get("CRON_SECRET")
    if not secret or not hmac.compare_digest((authorization or "").encode(), f"Bearer {secret}".encode()):
        raise AppError(401, "forbidden", "Not allowed.")
    with transaction() as conn:
        removed = conn.execute("SELECT count(*) AS n FROM workspaces").fetchone()["n"]
        conn.execute("TRUNCATE workspaces, employees, leave_requests, policies, activity")
    return {"removed": removed}
