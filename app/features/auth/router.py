from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.csrf import make_token, verify_token
from app.core.security import get_current_user
from app.db.session import get_db
from app.features.auth.service import AuthError, authenticate_user, create_guest_user, create_user
from app.main import templates

router = APIRouter()


@router.post("/guest/start", name="guest_start")
async def guest_start(request: Request, db: Session = Depends(get_db)):
    current_user = get_current_user(request, db)
    if current_user is not None:
        return RedirectResponse("/calendar", status_code=303)

    form = await request.form()
    if not verify_token(str(form.get("csrf_token", "")), "guest-start", None, request.session):
        return templates.TemplateResponse(request, "home.html", {
            "guest_csrf_token": make_token("guest-start", None, request.session),
            "guest_error": "Не удалось сохранить демо-сессию. Разрешите cookies и попробуйте ещё раз.",
        }, status_code=400)

    guest = create_guest_user(db)
    request.session.clear()
    request.session["user_id"] = guest.id
    return RedirectResponse("/calendar", status_code=303)


@router.get("/login", name="login")
def login_page(request: Request, db: Session = Depends(get_db)):
    if get_current_user(request, db):
        return RedirectResponse("/calendar", status_code=303)
    return templates.TemplateResponse(request, "auth/login.html", {"csrf_token": make_token("login", None, request.session), "error": None})


@router.post("/login", name="login_submit")
async def login_submit(request: Request, db: Session = Depends(get_db)):
    form = await request.form()
    if not verify_token(str(form.get("csrf_token", "")), "login", None, request.session):
        return templates.TemplateResponse(request, "auth/login.html", {"csrf_token": make_token("login", None, request.session), "error": "Форма устарела. Обновите страницу и попробуйте ещё раз."}, status_code=400)
    user = authenticate_user(db, str(form.get("username", "")), str(form.get("password", "")))
    if user is None:
        return templates.TemplateResponse(request, "auth/login.html", {"csrf_token": make_token("login", None, request.session), "error": "Не удалось войти. Проверьте логин и пароль."}, status_code=400)
    request.session.clear()
    request.session["user_id"] = user.id
    return RedirectResponse("/calendar", status_code=303)


@router.get("/register", name="register")
def register_page(request: Request, db: Session = Depends(get_db)):
    current_user = get_current_user(request, db)
    if current_user and not current_user.is_guest:
        return RedirectResponse("/calendar", status_code=303)
    return templates.TemplateResponse(request, "auth/register.html", {
        "csrf_token": make_token("register", None, request.session), "error": None,
        "is_guest": bool(current_user and current_user.is_guest),
    })


@router.post("/register", name="register_submit")
async def register_submit(request: Request, db: Session = Depends(get_db)):
    current_user = get_current_user(request, db)
    if current_user and not current_user.is_guest:
        return RedirectResponse("/calendar", status_code=303)
    guest_user = current_user if current_user and current_user.is_guest else None
    form = await request.form()
    if not verify_token(str(form.get("csrf_token", "")), "register", None, request.session):
        return templates.TemplateResponse(request, "auth/register.html", {
            "csrf_token": make_token("register", None, request.session),
            "error": "Форма устарела. Обновите страницу и попробуйте ещё раз.",
            "is_guest": guest_user is not None,
        }, status_code=400)
    try:
        user = create_user(db, str(form.get("username", "")), str(form.get("password", "")), guest_user)
    except (AuthError, IntegrityError) as exc:
        db.rollback()
        message = str(exc) if isinstance(exc, AuthError) else "Этот логин уже занят."
        return templates.TemplateResponse(request, "auth/register.html", {
            "csrf_token": make_token("register", None, request.session), "error": message,
            "is_guest": guest_user is not None,
        }, status_code=400)
    request.session.clear()
    request.session["user_id"] = user.id
    return RedirectResponse("/calendar", status_code=303)


@router.post("/logout", name="logout")
async def logout(request: Request, db: Session = Depends(get_db)):
    user = get_current_user(request, db)
    form = await request.form()
    user_id = user.id if user else None
    if not verify_token(str(form.get("csrf_token", "")), "logout", user_id):
        return templates.TemplateResponse(request, "auth/login.html", {"csrf_token": make_token("login", None, request.session), "error": "Не удалось проверить форму выхода."}, status_code=400)
    request.session.clear()
    return RedirectResponse("/", status_code=303)
