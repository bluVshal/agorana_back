import os
from datetime import datetime, timedelta, timezone
from typing import Annotated

import jwt
from fastapi import Depends, Header

from .db import transaction
from .errors import AppError

# The nightly clean-up removes every workspace, so a sign-in never needs to last longer.
HOURS = 24


def _secret() -> str:
    value = os.environ.get("JWT_SECRET", "")
    if len(value) < 32:
        raise RuntimeError("JWT_SECRET must be a random text of at least 32 characters.")
    return value


def make_token(employee_id: int) -> str:
    expires = datetime.now(timezone.utc) + timedelta(hours=HOURS)
    return jwt.encode({"sub": str(employee_id), "exp": expires}, _secret(), algorithm="HS256")


def current_person(authorization: Annotated[str | None, Header()] = None):
    """The signed-in person, read fresh from the database on every request."""
    ended = AppError(401, "session_ended", "Your demo has ended. Please start again.")
    if not authorization or not authorization.startswith("Bearer "):
        raise ended
    try:
        employee_id = int(jwt.decode(authorization[7:], _secret(), algorithms=["HS256"])["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise ended from None
    with transaction() as conn:
        person = conn.execute("SELECT * FROM employees WHERE id = %s AND active", (employee_id,)).fetchone()
    if not person:
        raise ended
    return person


Person = Annotated[dict, Depends(current_person)]
