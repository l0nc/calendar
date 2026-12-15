from datetime import timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.core.csrf import make_token, verify_token
from app.core.security import get_current_user
from app.core.time import local_today, parse_calendar_date
from app.db.session import get_db
from app.features.dashboard.router import fragment_response
from app.features.entertainment.service import dice_history, draw_tarot, roll_dice
from app.features.entertainment.tarot_catalog import TAROT_CARDS, get_tarot_card
from app.main import templates

router = APIRouter(prefix="/entertainment", tags=["entertainment"])
tarot_catalog_router = APIRouter(prefix="/tarot", tags=["tarot"])
dice_page_router = APIRouter(tags=["entertainment"])

TAROT_SUITS = ("Жезлы", "Кубки", "Мечи", "Пентакли")


def _dice_history_items(history, timezone_name: str) -> list[dict]:
    try:
        local_zone = ZoneInfo(timezone_name)
    except ZoneInfoNotFoundError:
        local_zone = ZoneInfo("Europe/Moscow")

    items = []
    for roll in history:
        rolled_at = roll.rolled_at
        if rolled_at.tzinfo is None:
            rolled_at = rolled_at.replace(tzinfo=timezone.utc)
        items.append({
            "value": roll.value,
            "time": rolled_at.astimezone(local_zone).strftime("%H:%M"),
        })
    return items


@dice_page_router.get("/dice", name="dice_page")
def dice_page(request: Request, day: str | None = None, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if user is None:
        return RedirectResponse("/login", status_code=303)

    timezone_name = user.profile.timezone_name if user.profile else "Europe/Moscow"
    today = local_today(timezone_name)
    selected_date = parse_calendar_date(day) or today
    history = dice_history(db, user.id, selected_date)
    context = {
        "user": user,
        "today": today,
        "selected_date": selected_date,
        "active_page": "dice",
        "csrf_logout": make_token("logout", user.id),
        "csrf_dice": make_token("dice-roll", user.id),
        "dice_history": _dice_history_items(history, timezone_name),
        "latest_dice": history[0] if history else None,
    }
    return templates.TemplateResponse(request, "entertainment/dice.html", context)


def _tarot_page_context(user, day: str | None = None) -> dict:
    timezone_name = user.profile.timezone_name if user.profile else "Europe/Moscow"
    today = local_today(timezone_name)
    return {
        "user": user,
        "today": today,
        "selected_date": parse_calendar_date(day) or today,
        "active_page": "tarot",
        "csrf_logout": make_token("logout", user.id),
    }


@tarot_catalog_router.get("", name="tarot_library")
def tarot_library(
    request: Request,
    q: str = "",
    arcana: str = "",
    suit: str = "",
    day: str | None = None,
    db: Session = Depends(get_db),
):
    user = get_current_user(request, db)
    if user is None:
        return RedirectResponse("/login", status_code=303)

    query = q.strip()[:80]
    selected_arcana = arcana if arcana in {"major", "minor"} else ""
    selected_suit = suit if suit in TAROT_SUITS else ""
    cards = [
        card for card in TAROT_CARDS
        if (not selected_arcana or card["arcana"] == selected_arcana)
        and (not selected_suit or card["suit"] == selected_suit)
        and (
            not query
            or query.casefold() in card["name"].casefold()
            or query.casefold() in card["upright"].casefold()
            or query.casefold() in card["reversed"].casefold()
        )
    ]
    context = _tarot_page_context(user, day)
    context.update({
        "cards": cards,
        "query": query,
        "selected_arcana": selected_arcana,
        "selected_suit": selected_suit,
        "suits": TAROT_SUITS,
        "total_cards": len(TAROT_CARDS),
    })
    return templates.TemplateResponse(request, "tarot/library.html", context)


@tarot_catalog_router.get("/{card_key}", name="tarot_detail")
def tarot_detail(request: Request, card_key: str, day: str | None = None, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if user is None:
        return RedirectResponse("/login", status_code=303)
    card = get_tarot_card(card_key)
    if card is None:
        raise HTTPException(status_code=404, detail="Карта не найдена")
    context = _tarot_page_context(user, day)
    context["card"] = card
    return templates.TemplateResponse(request, "tarot/detail.html", context)


@router.post("/tarot", name="tarot_draw")
async def tarot_draw(request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    if user is None:
        return RedirectResponse("/login", status_code=303)
    form = await request.form()
    requested_date = parse_calendar_date(str(form.get("local_date", "")))
    selected = requested_date or local_today(user.profile.timezone_name)
    if not verify_token(str(form.get("csrf_token", "")), "tarot-draw", user.id):
        return RedirectResponse(f"/calendar?date={selected.isoformat()}&error=csrf#entertainment", status_code=303)
    if requested_date is None:
        return RedirectResponse(f"/calendar?date={selected.isoformat()}&error=date#entertainment", status_code=303)
    draw_tarot(db, user.id, selected)
    response = fragment_response(request, db, user, selected, "entertainment/partials/daily.html", "Карта дня сохранена.")
    if response:
        return response
    return RedirectResponse(f"/calendar?date={selected.isoformat()}#entertainment", status_code=303)


@router.post("/dice", name="dice_roll")
async def dice_roll(request: Request, db: Session = Depends(get_db)):
    wants_json = "application/json" in request.headers.get("accept", "")
    user = get_current_user(request, db)
    if user is None:
        if wants_json:
            raise HTTPException(status_code=401, detail="Войдите в аккаунт, чтобы бросить кубик.")
        return RedirectResponse("/login", status_code=303)
    form = await request.form()
    requested_date = parse_calendar_date(str(form.get("local_date", "")))
    timezone_name = user.profile.timezone_name if user.profile else "Europe/Moscow"
    selected = requested_date or local_today(timezone_name)
    if not verify_token(str(form.get("csrf_token", "")), "dice-roll", user.id):
        if wants_json:
            raise HTTPException(status_code=403, detail="Форма устарела. Обновите страницу и повторите бросок.")
        return RedirectResponse(f"/calendar?date={selected.isoformat()}&error=csrf#entertainment", status_code=303)
    if requested_date is None:
        if wants_json:
            raise HTTPException(status_code=422, detail="Выберите корректную дату броска.")
        return RedirectResponse(f"/calendar?date={selected.isoformat()}&error=date#entertainment", status_code=303)

    roll = roll_dice(db, user.id, selected)
    if wants_json:
        return {
            "value": roll.value,
            "history": _dice_history_items(dice_history(db, user.id, selected), timezone_name),
        }

    if str(form.get("source", "")) == "dice-page":
        return RedirectResponse(f"/dice?day={selected.isoformat()}#dice-result", status_code=303)

    response = fragment_response(request, db, user, selected, "entertainment/partials/daily.html", "Результат кубика сохранён.")
    if response:
        return response
    return RedirectResponse(f"/calendar?date={selected.isoformat()}#entertainment", status_code=303)
