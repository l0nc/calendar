from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.core.csrf import verify_token
from app.core.security import get_current_user
from app.core.time import local_today, parse_calendar_date
from app.db.session import get_db
from app.features.dashboard.router import fragment_response
from app.features.entertainment.service import draw_tarot, roll_dice

router = APIRouter(prefix="/entertainment", tags=["entertainment"])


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
    user = get_current_user(request, db)
    if user is None:
        return RedirectResponse("/login", status_code=303)
    form = await request.form()
    requested_date = parse_calendar_date(str(form.get("local_date", "")))
    selected = requested_date or local_today(user.profile.timezone_name)
    if not verify_token(str(form.get("csrf_token", "")), "dice-roll", user.id):
        return RedirectResponse(f"/calendar?date={selected.isoformat()}&error=csrf#entertainment", status_code=303)
    if requested_date is None:
        return RedirectResponse(f"/calendar?date={selected.isoformat()}&error=date#entertainment", status_code=303)
    roll_dice(db, user.id, selected)
    response = fragment_response(request, db, user, selected, "entertainment/partials/daily.html", "Результат кубика сохранён.")
    if response:
        return response
    return RedirectResponse(f"/calendar?date={selected.isoformat()}#entertainment", status_code=303)
