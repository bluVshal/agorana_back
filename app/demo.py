"""Creates a visitor's private copy of the fictional company."""

import json
from datetime import date, timedelta

from .dates import add_working_days, today, working_days
from .errors import AppError
from .policies_data import POLICIES

# Protects the free database. Copies older than this are removed every night.
MAX_WORKSPACES = 400

# number, first, last, job, department, role, manager number
PEOPLE = [
    (1, "Nadia", "Verlaine", "Managing Director", "Management", "manager", None),
    (2, "Kiran", "Solanki", "HR Manager", "Human Resources", "hr", 1),
    (3, "Élise", "Morvan", "HR Officer", "Human Resources", "hr", 2),
    (4, "Dev", "Rajcoomar", "Head of Engineering", "Engineering", "manager", 1),
    (5, "Maya", "Lindor", "Front-End Developer", "Engineering", "employee", 4),
    (6, "Arnaud", "Petit", "Back-End Developer", "Engineering", "employee", 4),
    (7, "Sana", "Hosen", "Mobile Developer", "Engineering", "employee", 4),
    (8, "Luc", "Fanchette", "Test Engineer", "Engineering", "employee", 4),
    (9, "Priya", "Nundlall", "Junior Developer", "Engineering", "employee", 4),
    (10, "Omar", "Jaulim", "Systems Engineer", "Engineering", "employee", 4),
    (11, "Chloé", "Garnier", "Head of Design", "Design", "manager", 1),
    (12, "Yann", "Leclair", "Product Designer", "Design", "employee", 11),
    (13, "Anushka", "Beeharry", "Graphic Designer", "Design", "employee", 11),
    (14, "Theo", "Marchal", "Researcher", "Design", "employee", 11),
    (15, "Rachel", "Wong", "Head of Sales", "Sales", "manager", 1),
    (16, "Jérôme", "Dalais", "Account Manager", "Sales", "employee", 15),
    (17, "Fatima", "Sookun", "Account Manager", "Sales", "employee", 15),
    (18, "Vikram", "Toolsy", "Sales Assistant", "Sales", "employee", 15),
    (19, "Inès", "Robert", "Marketing Officer", "Sales", "employee", 15),
    (20, "Samuel", "Ah-Kee", "Head of Finance", "Finance", "manager", 1),
    (21, "Leena", "Purmessur", "Accountant", "Finance", "employee", 20),
    (22, "Hugo", "Bérenger", "Accounts Assistant", "Finance", "employee", 20),
    (23, "Zara", "Mungur", "Support Lead", "Support", "manager", 1),
    (24, "Alan", "Coret", "Support Agent", "Support", "employee", 23),
]

# The person a visitor plays for each role.
PLAYABLE = {"employee": 5, "manager": 4, "hr": 2}

# person, kind, days from today, working days, status, note
LEAVE = [
    (5, "annual", -60, 3, "approved", None),
    (5, "sick", -35, 1, "approved", "Flu"),
    (6, "annual", 6, 3, "pending", "Family visit"),
    (7, "annual", 12, 5, "approved", None),
    (8, "sick", -2, 2, "pending", "Back pain"),
    (9, "annual", 20, 2, "pending", None),
    (10, "annual", -20, 4, "approved", None),
    (4, "annual", 25, 4, "pending", "Trip to Rodrigues"),
    (12, "annual", 3, 4, "approved", None),
    (13, "annual", 9, 2, "pending", "Moving house"),
    (16, "annual", 5, 3, "approved", None),
    (17, "sick", -10, 2, "approved", "Dentist"),
    (19, "annual", 14, 3, "pending", None),
    (21, "annual", 8, 5, "approved", None),
    (22, "annual", 16, 2, "pending", "Wedding"),
    (24, "annual", 4, 2, "approved", None),
    (2, "annual", 18, 3, "pending", None),
    (3, "annual", 10, 2, "approved", None),
]


def plain(text: str) -> str:
    return (text.lower().translate(str.maketrans("éèêëïîôçà", "eeeeiioca")).replace(" ", ""))


def sample_leave(now: date):
    """The sample requests as real dates, leaving out any that would cross into another year."""
    for person, kind, offset, days, status, note in LEAVE:
        start = add_working_days(now + timedelta(offset), 1)
        end = add_working_days(start, days)
        if start.year == end.year:
            yield person, kind, start, end, working_days(start, end), status, note


def create_workspace(conn):
    # One at a time, so the limit holds when many visitors arrive together.
    conn.execute("SELECT pg_advisory_xact_lock(7403)")
    if conn.execute("SELECT count(*) AS n FROM workspaces").fetchone()["n"] >= MAX_WORKSPACES:
        raise AppError(503, "demo_full", "The demo is full today. Please come back tomorrow.")
    workspace = conn.execute("INSERT INTO workspaces DEFAULT VALUES RETURNING id").fetchone()["id"]
    now = today()

    rows = conn.execute(
        """INSERT INTO employees (workspace_id, seed_no, first_name, last_name, email, job, department, role, start_date, carried_days)
           SELECT %s, * FROM unnest(%s::int[], %s::text[], %s::text[], %s::text[], %s::text[], %s::text[], %s::text[], %s::date[], %s::int[])
           RETURNING id, seed_no""",
        (
            workspace,
            [p[0] for p in PEOPLE], [p[1] for p in PEOPLE], [p[2] for p in PEOPLE],
            [f"{plain(p[1])}.{plain(p[2])}@example.com" for p in PEOPLE],
            [p[3] for p in PEOPLE], [p[4] for p in PEOPLE], [p[5] for p in PEOPLE],
            [date(2016 + p[0] % 9, 1 + p[0] % 12, 3 + p[0]) for p in PEOPLE],
            [p[0] % 4 for p in PEOPLE],
        ),
    ).fetchall()
    ids = {r["seed_no"]: r["id"] for r in rows}

    managed = [p for p in PEOPLE if p[6]]
    conn.execute(
        """UPDATE employees e SET manager_id = m.manager
           FROM unnest(%s::bigint[], %s::bigint[]) AS m(person, manager) WHERE e.id = m.person""",
        ([ids[p[0]] for p in managed], [ids[p[6]] for p in managed]),
    )

    manager_of = {p[0]: p[6] for p in PEOPLE}
    leave = list(sample_leave(now))
    conn.execute(
        """INSERT INTO leave_requests (workspace_id, employee_id, kind, start_date, end_date, days, status, note, decided_by, decided_at)
           SELECT %s, p, k, s, e, d, st, n, b, CASE WHEN b IS NULL THEN NULL ELSE now() END
           FROM unnest(%s::bigint[], %s::text[], %s::date[], %s::date[], %s::int[], %s::text[], %s::text[], %s::bigint[])
                AS t(p, k, s, e, d, st, n, b)""",
        (
            workspace,
            [ids[r[0]] for r in leave], [r[1] for r in leave], [r[2] for r in leave], [r[3] for r in leave],
            [r[4] for r in leave], [r[5] for r in leave], [r[6] for r in leave],
            [ids[manager_of[r[0]]] if r[5] == "approved" else None for r in leave],
        ),
    )

    pages = [
        (slug, lang, position, title, json.dumps([{"heading": h, "text": t} for h, t in sections]))
        for position, (slug, texts) in enumerate(POLICIES)
        for lang, (title, sections) in texts.items()
    ]
    conn.execute(
        """INSERT INTO policies (workspace_id, slug, lang, position, title, sections)
           SELECT %s, * FROM unnest(%s::text[], %s::text[], %s::int[], %s::text[], %s::jsonb[])""",
        (workspace, *[list(column) for column in zip(*pages)]),
    )
    return workspace


def play(conn, workspace, role: str):
    """The person a visitor plays for a role in their own workspace."""
    number = PLAYABLE.get(role)
    if not number:
        raise AppError(400, "bad_role", "Choose a role.")
    row = conn.execute(
        "SELECT id FROM employees WHERE workspace_id = %s AND seed_no = %s", (workspace, number)
    ).fetchone()
    if not row:
        raise AppError(401, "session_ended", "Your demo has ended. Please start again.")
    return row["id"]
