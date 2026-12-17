from fastapi import Depends, FastAPI, Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware

from app.core.csrf import make_token
from app.core.config import get_settings
from app.core.security import get_current_user
from app.db.session import get_db
from sqlalchemy.orm import Session


settings = get_settings()
app = FastAPI(title="Личный календарь", debug=False)
app.add_middleware(
    SessionMiddleware,
    secret_key=settings.secret_key,
    session_cookie="personal_calendar_session",
    same_site="lax",
    https_only=not settings.debug,
    max_age=60 * 60 * 24 * 14,
)
app.mount("/static", StaticFiles(directory="app/static"), name="static")
templates = Jinja2Templates(directory="app/templates")


@app.exception_handler(Exception)
async def unexpected_error(request: Request, _exception: Exception):
    return templates.TemplateResponse(request, "errors/500.html", {}, status_code=500)


@app.get("/", name="home")
def home(request: Request, db: Session = Depends(get_db)):
    if get_current_user(request, db):
        return RedirectResponse("/calendar", status_code=303)
    return templates.TemplateResponse(request, "home.html", {
        "guest_csrf_token": make_token("guest-start", None, request.session),
        "guest_error": None,
    })


from app.features.auth.router import router as auth_router
from app.features.calendar.router import router as calendar_router
from app.features.dashboard.router import router as dashboard_router
from app.features.entertainment.router import dice_page_router, router as entertainment_router, tarot_catalog_router
from app.features.habits.router import router as habits_router
from app.features.news.router import router as news_router
from app.features.profile.router import router as profile_router

app.include_router(auth_router)
app.include_router(dashboard_router)
app.include_router(calendar_router)
app.include_router(habits_router)
app.include_router(entertainment_router)
app.include_router(dice_page_router)
app.include_router(tarot_catalog_router)
app.include_router(news_router)
app.include_router(profile_router)
