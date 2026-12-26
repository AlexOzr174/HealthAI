"""Проверки расчётов и сравнения версий для релиза HealthAI."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from datetime import date, datetime, timedelta

from core.calculator import (
    calculate_bmr,
    calculate_macros,
    calculate_target_calories,
    calculate_tdee,
    parse_decimal,
    validate_anthropometrics,
)
from core.update_check import check_for_updates, is_newer, normalize_version
from database.init_db import init_database
from database.models import User
from database.operations import add_meal, get_session, get_today_meals, get_user, sync_water_glasses, update_water_glasses


def test_mifflin_male_and_female():
    male = calculate_bmr("male", 30, 178, 85)
    female = calculate_bmr("female", 25, 165, 55)
    assert male == 1817.5
    assert female == 1295.2


def test_tdee_and_goal_targets():
    bmr = calculate_bmr("male", 30, 178, 85)
    tdee = calculate_tdee(bmr, "moderate")
    assert tdee == 2817.1
    assert calculate_target_calories(tdee, "lose") == 2395
    assert calculate_target_calories(tdee, "maintain") == 2817
    assert calculate_target_calories(tdee, "gain") == 3240
    assert calculate_target_calories(tdee, "healthy") == 2817
    try:
        calculate_tdee(bmr, "unknown")
        raise AssertionError("ожидалась ошибка активности")
    except ValueError:
        pass
    try:
        calculate_target_calories(tdee, "unknown")
        raise AssertionError("ожидалась ошибка цели")
    except ValueError:
        pass


def test_parse_and_validate_inputs():
    assert parse_decimal("85,5") == 85.5
    try:
        parse_decimal("abc")
        raise AssertionError("ожидалась ошибка числа")
    except ValueError:
        pass
    validate_anthropometrics(30, 178, 85)
    try:
        validate_anthropometrics(8, 178, 85)
        raise AssertionError("ожидалась ошибка возраста")
    except ValueError:
        pass


def test_version_compare():
    assert normalize_version("v1.2.0") == (1, 2, 0)
    assert is_newer("1.0.1", "1.0.0")
    assert not is_newer("1.0.0", "1.0.0")
    assert not is_newer("1.0.0", "1.1.0")


def test_macro_targets_follow_calorie_goal():
    macros = calculate_macros(2395)
    assert macros["protein"] == 149.7
    assert macros["fat"] == 66.5
    assert macros["carbs"] == 299.4


def test_water_resets_on_new_day():
    init_database()
    user = get_user(1)
    assert user is not None
    update_water_glasses(user.id, 5)
    assert sync_water_glasses(user.id) == 5

    session = get_session()
    try:
        db_user = session.query(User).filter(User.id == user.id).first()
        db_user.water_date = date.today() - timedelta(days=1)
        db_user.water_glasses = 5
        session.commit()
    finally:
        session.close()

    assert sync_water_glasses(user.id) == 0
    update_water_glasses(user.id, 0)


def test_meal_keeps_selected_calendar_day():
    init_database()
    user = get_user(1)
    yesterday = date.today() - timedelta(days=1)
    meal_dt = datetime.combine(yesterday, datetime.now().time())
    meal = add_meal(
        user.id,
        {
            "meal_type": "snack",
            "name": "Тест даты дневника",
            "amount": 100,
            "calories": 10,
            "protein": 1,
            "fat": 0,
            "carbs": 1,
            "meal_date": meal_dt,
            "meal_time": meal_dt,
        },
    )
    meals = get_today_meals(user.id, yesterday)
    assert any(item.id == meal["id"] for item in meals)
    today_meals = get_today_meals(user.id, date.today())
    assert all(item.id != meal["id"] for item in today_meals)

    session = get_session()
    try:
        from database.models import Meal
        row = session.query(Meal).filter(Meal.id == meal["id"]).first()
        if row:
            session.delete(row)
            session.commit()
    finally:
        session.close()


def test_update_check_reports_current_or_newer_version():
    result = check_for_updates(timeout=8.0)
    assert result.current_version == "1.0.0"
    assert result.message
    if result.update_available:
        assert result.latest_version
        assert is_newer(result.latest_version, result.current_version)
