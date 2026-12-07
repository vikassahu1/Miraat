import json
from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.templating import Jinja2Templates

router = APIRouter()
templates = Jinja2Templates(directory="templates")

HELPLINES_PATH = Path("core_logic") / "Accessories" / "helplines.json"


@router.get("/")
async def home(request: Request):
    return templates.TemplateResponse("homepage.html", {"request": request})


@router.get("/helplines")
async def get_helplines(request: Request):
    helplines = json.loads(HELPLINES_PATH.read_text(encoding="utf-8")).get("helplines", {})
    return templates.TemplateResponse(
        "helplines.html", {"request": request, "helplines": helplines}
    )


@router.get("/about")
async def about(request: Request):
    return templates.TemplateResponse("about.html", {"request": request})


@router.get("/login")
async def login_page(request: Request):
    return templates.TemplateResponse("login.html", {"request": request})


@router.get("/history")
async def history_page(request: Request):
    return templates.TemplateResponse("history.html", {"request": request})
