import json
from pathlib import Path

from fastapi import APIRouter

router = APIRouter(prefix="/api/helplines", tags=["Helplines"])

HELPLINES_PATH = (
    Path(__file__).resolve().parents[2] / "core_logic" / "Accessories" / "helplines.json"
)


def load_helplines() -> dict[str, dict[str, str]]:
    return json.loads(HELPLINES_PATH.read_text(encoding="utf-8"))["helplines"]


@router.get("")
def list_helplines() -> dict[str, dict[str, str]]:
    return load_helplines()
