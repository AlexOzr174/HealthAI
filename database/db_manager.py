# Database Manager - совместимый интерфейс для HealthAI
import logging
from datetime import datetime, date

from sqlalchemy import func
from sqlalchemy.orm import sessionmaker

from core.calculator import calculate_bmr, calculate_target_calories, calculate_tdee
from .init_db import get_engine, init_database, populate_initial_data
from .models import Achievement, Meal, Product, Recipe, User, UserAchievement

_log = logging.getLogger(__name__)

_GOAL_ALIASES = {
    "weight_loss": "lose",
    "lose": "lose",
    "maintain": "maintain",
    "gain": "gain",
    "weight_gain": "gain",
}

_ACTIVITY_FROM_NUMBER = {
    1.2: "sedentary",
    1.375: "light",
    1.55: "moderate",
    1.725: "active",
    1.9: "very_active",
}


def _normalize_goal(goal) -> str:
    return _GOAL_ALIASES.get(str(goal or "maintain"), "maintain")


def _normalize_activity(activity) -> str:
    if isinstance(activity, (int, float)):
        return _ACTIVITY_FROM_NUMBER.get(float(activity), "moderate")
    value = str(activity or "moderate")
    if value in ("sedentary", "light", "moderate", "active", "very_active"):
        return value
    try:
        return _ACTIVITY_FROM_NUMBER.get(float(value), "moderate")
    except (TypeError, ValueError):
        return "moderate"


def _user_to_dict(user: User) -> dict:
    return {
        "id": user.id,
        "name": user.name,
        "username": user.name,
        "age": user.age,
        "gender": user.gender,
        "height": user.height,
        "weight": user.weight,
        "activity_level": user.activity_level,
        "goal": user.goal,
        "diet_type": user.diet_type,
        "bmr": user.bmr,
        "tdee": user.tdee,
        "target_calories": user.target_calories,
        "xp": user.xp,
        "level": user.level,
        "created_at": user.created_at.isoformat() if user.created_at else None,
    }


def _meal_to_dict(meal: Meal) -> dict:
    return {
        "id": meal.id,
        "user_id": meal.user_id,
        "product_id": meal.product_id,
        "recipe_id": meal.recipe_id,
        "meal_type": meal.meal_type,
        "name": meal.name,
        "amount": meal.amount,
        "quantity": meal.amount,
        "calories": meal.calories,
        "protein": meal.protein,
        "carbs": meal.carbs,
        "fat": meal.fat,
        "meal_date": meal.meal_date.isoformat() if meal.meal_date else None,
        "meal_time": meal.meal_time.isoformat() if meal.meal_time else None,
        "timestamp": meal.meal_time.isoformat() if meal.meal_time else None,
    }


class DatabaseManager:
    """Универсальный менеджер базы данных"""

    def __init__(self, db_path=None):
        """Инициализация менеджера БД"""
        self.db_path = db_path
        self.engine = get_engine()

    def create_tables(self):
        """Создание таблиц и начальных данных"""
        init_database()
        populate_initial_data()

    def get_session(self):
        """Получение сессии"""
        Session = sessionmaker(bind=self.engine)
        return Session()

    def add_user(self, user_data):
        """Добавление/обновление пользователя по актуальной схеме User."""
        session = self.get_session()
        try:
            payload = dict(user_data or {})
            name = payload.get("name") or payload.get("username") or "Пользователь"
            gender = payload.get("gender") or "male"
            age = int(payload.get("age") or 30)
            height = float(payload.get("height") or 170)
            weight = float(payload.get("weight") or 70)
            activity_level = _normalize_activity(payload.get("activity_level"))
            goal = _normalize_goal(payload.get("goal"))
            bmr = payload.get("bmr")
            tdee = payload.get("tdee")
            target_calories = payload.get("target_calories")
            if bmr is None:
                bmr = calculate_bmr(gender, age, height, weight)
            if tdee is None:
                tdee = calculate_tdee(bmr, activity_level)
            if target_calories is None:
                target_calories = calculate_target_calories(tdee, goal)

            user = None
            user_id = payload.get("id")
            if user_id:
                user = session.query(User).filter(User.id == user_id).first()
            if user is None:
                user = session.query(User).first()

            fields = {
                "name": name,
                "gender": gender,
                "age": age,
                "height": height,
                "weight": weight,
                "activity_level": activity_level,
                "goal": goal,
                "diet_type": payload.get("diet_type"),
                "bmr": float(bmr),
                "tdee": float(tdee),
                "target_calories": float(target_calories),
            }

            if user:
                for key, value in fields.items():
                    setattr(user, key, value)
                user.updated_at = datetime.now()
            else:
                user = User(**fields)
                session.add(user)

            session.commit()
            session.refresh(user)
            return _user_to_dict(user)
        finally:
            session.close()

    def get_user(self, user_id=None):
        """Получение пользователя"""
        session = self.get_session()
        try:
            if user_id:
                user = session.query(User).filter(User.id == user_id).first()
            else:
                user = session.query(User).first()
            return _user_to_dict(user) if user else None
        finally:
            session.close()

    def add_meal(self, meal_data):
        """Добавление приёма пищи"""
        session = self.get_session()
        try:
            payload = dict(meal_data or {})
            product = None
            product_id = payload.get("product_id")
            if product_id:
                product = session.query(Product).filter(Product.id == product_id).first()

            amount = payload.get("amount", payload.get("quantity", 100))
            name = payload.get("name") or (product.name if product else "Приём пищи")
            now = datetime.now()
            meal = Meal(
                user_id=payload["user_id"],
                product_id=product_id,
                recipe_id=payload.get("recipe_id"),
                meal_type=payload.get("meal_type") or "lunch",
                name=name,
                amount=float(amount),
                calories=float(payload.get("calories") or 0),
                protein=float(payload.get("protein") or 0),
                fat=float(payload.get("fat") or 0),
                carbs=float(payload.get("carbs") or 0),
                meal_date=payload.get("meal_date") or now,
                meal_time=payload.get("meal_time") or payload.get("timestamp") or now,
                notes=payload.get("notes"),
            )
            session.add(meal)

            user = session.query(User).filter(User.id == meal.user_id).first()
            if user is None:
                user = session.query(User).first()
            if user:
                user.xp = (user.xp or 0) + 10
                user.level = user.xp // 100 + 1

            session.commit()
            session.refresh(meal)
            return _meal_to_dict(meal)
        finally:
            session.close()

    def get_meals(self, user_id, date_filter=None):
        """Получение приёмов пищи"""
        session = self.get_session()
        try:
            query = session.query(Meal).filter(Meal.user_id == user_id)
            if date_filter:
                if isinstance(date_filter, str):
                    date_filter = date.fromisoformat(date_filter)
                query = query.filter(func.date(Meal.meal_date) == date_filter)
            meals = query.all()
            return [_meal_to_dict(m) for m in meals]
        finally:
            session.close()

    def get_products(self, limit=100):
        """Получение списка продуктов"""
        session = self.get_session()
        try:
            products = session.query(Product).limit(limit).all()
            return [{
                "id": p.id,
                "name": p.name,
                "category": p.category,
                "calories": p.calories,
                "protein": p.protein,
                "carbs": p.carbs,
                "fat": p.fat,
                "fiber": p.fiber,
                "sugar": p.sugar,
                "glycemic_index": p.glycemic_index,
            } for p in products]
        finally:
            session.close()

    def get_recipes(self, limit=50):
        """Получение списка рецептов"""
        session = self.get_session()
        try:
            recipes = session.query(Recipe).limit(limit).all()
            return [{
                "id": r.id,
                "name": r.name,
                "category": r.category,
                "prep_time": r.prep_time,
                "servings": r.servings,
                "calories": r.calories,
                "protein": r.protein,
                "carbs": r.carbs,
                "fat": r.fat,
                "ingredients": r.ingredients,
                "instructions": r.instructions,
                "suitable_diets": r.suitable_diets,
            } for r in recipes]
        finally:
            session.close()

    def get_achievements(self):
        """Получение всех достижений"""
        session = self.get_session()
        try:
            achievements = session.query(Achievement).all()
            return [{
                "id": a.id,
                "name": a.name,
                "title": a.title,
                "description": a.description,
                "xp_reward": a.xp_reward,
                "icon": a.icon,
            } for a in achievements]
        finally:
            session.close()

    def add_achievement(self, user_id, achievement_id):
        """Добавление достижения пользователю"""
        session = self.get_session()
        try:
            existing = session.query(UserAchievement).filter_by(
                user_id=user_id, achievement_id=achievement_id
            ).first()
            if existing:
                return True

            user_achievement = UserAchievement(user_id=user_id, achievement_id=achievement_id)
            session.add(user_achievement)

            achievement = session.get(Achievement, achievement_id)
            user = session.get(User, user_id)
            if user and achievement:
                user.xp = (user.xp or 0) + achievement.xp_reward
                user.level = user.xp // 100 + 1

            session.commit()
            return True
        except Exception as e:
            session.rollback()
            _log.warning("add_achievement: не удалось сохранить: %s", e, exc_info=True)
            return False
        finally:
            session.close()
