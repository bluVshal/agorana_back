import os
from contextlib import contextmanager
from pathlib import Path

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

SCHEMA = Path(__file__).with_name("schema.sql")
_pool = None


def pool() -> ConnectionPool:
    """Opened on first use. Small, because each Vercel function has its own."""
    global _pool
    if _pool is None:
        url = os.environ.get("DATABASE_URL")
        if not url:
            raise RuntimeError("DATABASE_URL is not set.")
        _pool = ConnectionPool(
            url,
            min_size=0,
            max_size=5,
            open=True,
            check=ConnectionPool.check_connection,
            # Prepared statements don't work through Neon's pooled connections.
            kwargs={"row_factory": dict_row, "prepare_threshold": None},
        )
    return _pool


@contextmanager
def transaction():
    """A connection that commits at the end, or undoes everything on an error."""
    with pool().connection() as conn:
        yield conn
