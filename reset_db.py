"""Deletes everything and creates empty tables. Usage: python reset_db.py .env"""
import os, sys
from pathlib import Path

for line in Path(sys.argv[1]).read_text(encoding="utf-8").splitlines():
    if "=" in line and not line.lstrip().startswith("#"):
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip("\"'"))

from app.db import SCHEMA, pool, transaction  # noqa: E402

with transaction() as conn:
    conn.execute(SCHEMA.read_text(encoding="utf-8"))
pool().close()
print("Tables created.")
