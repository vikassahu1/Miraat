from fastapi import APIRouter, Request
from fastapi.templating import Jinja2Templates

from app.api.helplines import load_helplines

router = APIRouter()
templates = Jinja2Templates(directory="templates")


@router.get("/")
async def home(request: Request):
    return templates.TemplateResponse("homepage.html", {"request": request})


@router.get("/helplines")
async def get_helplines(request: Request):
    helplines = load_helplines()
    return templates.TemplateResponse(
        "helplines.html", {"request": request, "helplines": helplines}
    )


@router.get("/about")
async def about(request: Request):
    return templates.TemplateResponse("about.html", {"request": request})

