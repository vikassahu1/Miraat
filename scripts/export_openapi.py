"""Writes backend/openapi.json. CI fails when the committed file differs."""

import json
import os
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"

# Creating the app reads the settings; none of these values reach the schema.
os.environ.setdefault("DATABASE_URL", "postgresql://unused@localhost/unused")
os.environ.setdefault("GOOGLE_API_KEY", "unused")
os.environ.setdefault("ENCRYPTION_KEY", "unused")
os.chdir(BACKEND_DIR)
sys.path.insert(0, str(BACKEND_DIR))

from app.main import create_app  # noqa: E402

if __name__ == "__main__":
    schema = json.dumps(create_app().openapi(), indent=2, sort_keys=True)
    (BACKEND_DIR / "openapi.json").write_text(schema + "\n", encoding="utf-8")
