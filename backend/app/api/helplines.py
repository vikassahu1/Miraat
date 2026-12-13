from functools import lru_cache
from pathlib import Path

import yaml
from fastapi import APIRouter
from pydantic import TypeAdapter

from app.domain.models import Helpline

router = APIRouter(prefix="/api/helplines", tags=["Helplines"])

HELPLINES_PATH = Path(__file__).resolve().parents[1] / "safety" / "helplines.yaml"


@lru_cache
def load_helplines() -> list[Helpline]:
    content = yaml.safe_load(HELPLINES_PATH.read_text(encoding="utf-8"))
    return TypeAdapter(list[Helpline]).validate_python(content)


@router.get("")
def list_helplines() -> list[Helpline]:
    return load_helplines()
