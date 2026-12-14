from datetime import date

from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.core.csrf import make_token, verify_token
from app.core.security import get_current_user
from app.db.session import get_db
from app.features.profile.service import INTEREST_CATEGORIES, list_interests, save_profile
from app.core.time import local_today
from app.main import templates

router = APIRouter(prefix="/profile", tags=["profile"])
TIMEZONE_OPTIONS = sorted({
    "Europe/Kaliningrad", "Europe/Moscow", "Europe/Kirov", "Europe/Samara", "Europe/Saratov",
    "Asia/Yekaterinburg", "Asia/Omsk", "Asia/Novosibirsk", "Asia/Krasnoyarsk", "Asia/Irkutsk",
    "Asia/Yakutsk", "Asia/Vladivostok", "Asia/Magadan", "Asia/Kamchatka", "UTC",
})


def _current(request: Request, db: Session):
    return get_current_user(request, db)


@router.get("", name="profile_edit")
def edit_profile(request: Request, db: Session = Depends(get_db)):
    user = _current(request, db)
    if user is None:
        return RedirectResponse("/login", status_code=303)
    profile = user.profile
    interests = list_interests(db, user.id)
    return templates.TemplateResponse(request, "profile/edit.html", {
        "user": user, "profile": profile, "interests": interests,
        "categories": INTEREST_CATEGORIES, "csrf_token": make_token("profile", user.id), "error": None,
        "today": local_today(profile.timezone_name if profile else "Europe/Moscow").isoformat(),
        "timezone_options": TIMEZONE_OPTIONS,
        "custom_interests": ", ".join(item for item in interests if item not in INTEREST_CATEGORIES),
    })


@router.post("", name="profile_save")
async def save_profile_route(request: Request, db: Session = Depends(get_db)):
    user = _current(request, db)
    if user is None:
        return RedirectResponse("/login", status_code=303)
    form = await request.form()
    if not verify_token(str(form.get("csrf_token", "")), "profile", user.id):
        return RedirectResponse("/profile?error=csrf", status_code=303)
    raw_birth_date = str(form.get("birth_date", "")).strip()
    try:
        birth_date = date.fromisoformat(raw_birth_date) if raw_birth_date else None
        interests = form.getlist("categories") + str(form.get("custom_interests", "")).split(",")
        save_profile(
            db, user.id, str(form.get("display_name", "")), birth_date,
            str(form.get("timezone_name", "Europe/Moscow")), interests,
        )
    except ValueError as exc:
        profile = user.profile
        return templates.TemplateResponse(request, "profile/edit.html", {
            "user": user, "profile": profile, "interests": list_interests(db, user.id),
            "categories": INTEREST_CATEGORIES, "csrf_token": make_token("profile", user.id), "error": str(exc),
            "today": local_today(profile.timezone_name if profile else "Europe/Moscow").isoformat(),
            "timezone_options": TIMEZONE_OPTIONS,
            "custom_interests": str(form.get("custom_interests", "")),
        }, status_code=400)
    return RedirectResponse("/calendar?notice=profile", status_code=303)
