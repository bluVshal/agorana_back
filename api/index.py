import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
from app.main import app  # noqa: E402, F401  (Vercel runs this file)
