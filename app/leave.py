"""The leave rules. The server does every calculation, never the website or an AI."""

from datetime import date, timedelta

from .dates import YEARS, today, working_days
from .errors import AppError, forbidden, not_found

KINDS = ("annual", "sick")
SICK_DAYS_BACK = 14
MAX_AHEAD_DAYS = 400
USED = "('pending', 'approved')"


def log(conn, person, action: str, about: str):
    conn.execute(
        "INSERT INTO activity (workspace_id, actor_id, action, about) VALUES (%s, %s, %s, %s)",
        (person["workspace_id"], person["id"], action, about[:200]),
    )


def allowance(employee, kind: str, year: int) -> int:
    if kind == "sick":
        return employee["sick_days"]
    # Carried-over days count only in the current year.
    return employee["annual_days"] + (employee["carried_days"] if year == today().year else 0)


def balance(conn, employee, kind: str, year: int):
    row = conn.execute(
        """SELECT COALESCE(sum(days) FILTER (WHERE status = 'approved'), 0)::int AS approved,
                  COALESCE(sum(days) FILTER (WHERE status = 'pending'), 0)::int AS pending
           FROM leave_requests
           WHERE workspace_id = %s AND employee_id = %s AND kind = %s AND extract(year FROM start_date) = %s""",
        (employee["workspace_id"], employee["id"], kind, year),
    ).fetchone()
    total = allowance(employee, kind, year)
    return {"kind": kind, "year": year, "total": total, **row, "left": total - row["approved"] - row["pending"]}


def check(conn, employee, kind: str, start: date, end: date):
    """Checks a request against the rules. Returns its days and the balance after it."""
    if kind not in KINDS:
        raise AppError(400, "bad_kind", "Choose a type of leave.")
    if end < start:
        raise AppError(400, "end_before_start", "The last day is before the first day.")
    now = today()
    if kind == "annual" and start <= now:
        raise AppError(400, "annual_future", "Annual leave must start tomorrow or later.")
    if kind == "sick" and start < now - timedelta(SICK_DAYS_BACK):
        raise AppError(400, "sick_too_old", f"Sick leave can start up to {SICK_DAYS_BACK} days ago.", days=SICK_DAYS_BACK)
    if end > now + timedelta(MAX_AHEAD_DAYS):
        raise AppError(400, "too_far", "That date is too far away.")
    if start.year != end.year:
        raise AppError(400, "two_years", "Make one request for each year.")
    if start.year not in YEARS:
        raise AppError(400, "year_not_ready", "The official holidays for that year are not in the app yet.")
    days = working_days(start, end)
    if days == 0:
        raise AppError(400, "no_working_days", "There are no working days in those dates.")
    overlap = conn.execute(
        f"""SELECT start_date, end_date FROM leave_requests
            WHERE workspace_id = %s AND employee_id = %s AND status IN {USED}
              AND start_date <= %s AND end_date >= %s LIMIT 1""",
        (employee["workspace_id"], employee["id"], end, start),
    ).fetchone()
    if overlap:
        raise AppError(409, "overlap", "You already have leave on some of those days.",
                       start=overlap["start_date"].isoformat(), end=overlap["end_date"].isoformat())
    current = balance(conn, employee, kind, start.year)
    if days > current["left"]:
        raise AppError(409, "not_enough", f"You need {days} days but have {current['left']} left.",
                       days=days, left=current["left"])
    return {"days": days, "left_now": current["left"], "left_after": current["left"] - days}


def team_away(conn, person, start: date, end: date):
    """Teammates with approved leave on those dates: names and dates, never the reason."""
    return conn.execute(
        """SELECT e.first_name, e.last_name, l.start_date, l.end_date
           FROM leave_requests l JOIN employees e ON e.workspace_id = l.workspace_id AND e.id = l.employee_id
           WHERE l.workspace_id = %(w)s AND l.status = 'approved' AND l.start_date <= %(end)s AND l.end_date >= %(start)s
             AND e.department = %(dept)s AND e.active AND e.id <> %(me)s
           ORDER BY l.start_date, e.last_name""",
        {"w": person["workspace_id"], "start": start, "end": end, "dept": person["department"], "me": person["id"]},
    ).fetchall()


def lock_employee(conn, workspace_id, employee_id):
    """Makes two requests for the same person wait for each other."""
    row = conn.execute(
        "SELECT * FROM employees WHERE workspace_id = %s AND id = %s FOR UPDATE", (workspace_id, employee_id)
    ).fetchone()
    if not row:
        raise not_found()
    return row


def create(conn, person, kind: str, start: date, end: date, note: str | None):
    employee = lock_employee(conn, person["workspace_id"], person["id"])
    result = check(conn, employee, kind, start, end)
    row = conn.execute(
        """INSERT INTO leave_requests (workspace_id, employee_id, kind, start_date, end_date, days, note)
           VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id""",
        (person["workspace_id"], person["id"], kind, start, end, result["days"], (note or "").strip() or None),
    ).fetchone()
    log(conn, person, "leave_requested", f"{start} – {end}")
    return {"id": row["id"], **result}


def can_decide(person, employee) -> bool:
    """HR may decide for anyone, a manager only for their own team, and nobody for themselves."""
    if person["id"] == employee["id"]:
        return False
    return person["role"] == "hr" or (person["role"] == "manager" and employee["manager_id"] == person["id"])


def find_request(conn, workspace_id, request_id: int):
    """Finds a request, then locks the employee before the request, the same order everywhere."""
    found = conn.execute(
        "SELECT employee_id FROM leave_requests WHERE workspace_id = %s AND id = %s", (workspace_id, request_id)
    ).fetchone()
    if not found:
        raise not_found()
    employee = lock_employee(conn, workspace_id, found["employee_id"])
    request = conn.execute("SELECT * FROM leave_requests WHERE id = %s FOR UPDATE", (request_id,)).fetchone()
    return request, employee


def decide(conn, person, request_id: int, approve: bool, comment: str | None):
    request, employee = find_request(conn, person["workspace_id"], request_id)
    if person["id"] == employee["id"]:
        raise AppError(403, "own_request", "You cannot decide your own request.")
    if not can_decide(person, employee):
        raise not_found()
    if request["status"] != "pending":
        raise AppError(409, "already_decided", "This request was already decided or cancelled.")
    if approve:
        # HR may have lowered the allowance since the request was made.
        left = balance(conn, employee, request["kind"], request["start_date"].year)["left"]
        if left < 0:
            raise AppError(409, "not_enough_now", "There are not enough days left to approve this.")
    status = "approved" if approve else "refused"
    conn.execute(
        "UPDATE leave_requests SET status = %s, decided_by = %s, decided_at = now(), comment = %s WHERE id = %s",
        (status, person["id"], (comment or "").strip() or None, request_id),
    )
    log(conn, person, f"leave_{status}", f"{employee['first_name']} {employee['last_name']}: "
        f"{request['start_date']} – {request['end_date']}")
    return status


def cancel(conn, person, request_id: int):
    request, employee = find_request(conn, person["workspace_id"], request_id)
    if employee["id"] != person["id"]:
        raise not_found()
    future = request["start_date"] > today()
    if not (request["status"] == "pending" or (request["status"] == "approved" and future)):
        raise AppError(409, "cannot_cancel", "This request can no longer be cancelled.")
    conn.execute("UPDATE leave_requests SET status = 'cancelled' WHERE id = %s", (request_id,))
    log(conn, person, "leave_cancelled", f"{request['start_date']} – {request['end_date']}")


def require_role(person, *roles):
    if person["role"] not in roles:
        raise forbidden()
