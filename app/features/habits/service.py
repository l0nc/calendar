from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.habit import Habit, HabitCompletion


def list_habits(db: Session, user_id: int, include_archived: bool = False) -> list[Habit]:
    query = select(Habit).where(Habit.user_id == user_id)
    if not include_archived:
        query = query.where(Habit.archived.is_(False))
    return list(db.scalars(query.order_by(Habit.archived, Habit.title)))


def create_habit(db: Session, user_id: int, title: str, description: str = "") -> Habit:
    title = title.strip()
    if not title or len(title) > 100 or len(description) > 1000:
        raise ValueError("Название привычки должно быть от 1 до 100 символов.")
    habit = Habit(user_id=user_id, title=title, description=description.strip())
    db.add(habit)
    db.commit()
    db.refresh(habit)
    return habit


def update_habit(db: Session, user_id: int, habit_id: int, title: str, description: str = "") -> Habit:
    habit = db.scalar(select(Habit).where(Habit.id == habit_id, Habit.user_id == user_id))
    if habit is None:
        raise LookupError("Привычка не найдена.")
    title = title.strip()
    if not title or len(title) > 100 or len(description) > 1000:
        raise ValueError("Название привычки должно быть от 1 до 100 символов.")
    habit.title, habit.description = title, description.strip()
    db.commit()
    return habit


def archive_habit(db: Session, user_id: int, habit_id: int) -> Habit:
    habit = db.scalar(select(Habit).where(Habit.id == habit_id, Habit.user_id == user_id))
    if habit is None:
        raise LookupError("Привычка не найдена.")
    habit.archived = True
    db.commit()
    return habit


def set_completion(db: Session, user_id: int, habit_id: int, local_date: date, is_done: bool) -> HabitCompletion:
    habit = db.scalar(select(Habit).where(Habit.id == habit_id, Habit.user_id == user_id))
    if habit is None:
        raise LookupError("Привычка не найдена.")
    completion = db.scalar(select(HabitCompletion).where(
        HabitCompletion.user_id == user_id,
        HabitCompletion.habit_id == habit_id,
        HabitCompletion.local_date == local_date,
    ))
    if completion is None:
        completion = HabitCompletion(user_id=user_id, habit_id=habit_id, local_date=local_date)
    completion.is_done = is_done
    db.add(completion)
    db.commit()
    return completion


def completions_for_date(db: Session, user_id: int, local_date: date) -> dict[int, bool]:
    rows = db.scalars(select(HabitCompletion).where(HabitCompletion.user_id == user_id, HabitCompletion.local_date == local_date))
    return {row.habit_id: row.is_done for row in rows}


def habit_history(db: Session, user_id: int) -> list[HabitCompletion]:
    return list(db.scalars(select(HabitCompletion).where(HabitCompletion.user_id == user_id).order_by(HabitCompletion.local_date.desc()).limit(100)))
