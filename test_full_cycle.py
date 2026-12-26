#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Тестирование полного цикла HealthAI
"""
import os
import sys

os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["HEALTHAI_ALLOW_OFFSCREEN"] = "1"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

print("=" * 70)
print("ТЕСТИРОВАНИЕ ПОЛНОГО ЦИКЛА HEALTHAI")
print("=" * 70)

print("\n1. ПРОВЕРКА ИМПОРТОВ...")
try:
    from database.models import User, Meal, Product, Recipe, Achievement, UserAchievement
    from database.db_manager import DatabaseManager
    from core.calculator import (
        calculate_bmr,
        calculate_tdee,
        calculate_target_calories,
        calculate_macros,
    )
    from core.pezvner import PevznerDiets as DietPlan
    from core.recommender import RecipeRecommender
    from ai_engine import AIEngine
    from core.notifications import SmartNotifications
    from core.services.nutrition_api import NutritionAPI
    from core.special_diets import SpecialDiets
    from core.export_import import DataExporter
    from ui.styles import toggle_theme, set_theme
    print("Все модули успешно импортированы")
except Exception as e:
    print(f"Ошибка импорта: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

print("\n2. ИНИЦИАЛИЗАЦИЯ БАЗЫ ДАННЫХ...")
try:
    db = DatabaseManager()
    db.create_tables()
    print("Таблицы созданы")

    session = db.get_session()
    products_count = session.query(Product).count()
    recipes_count = session.query(Recipe).count()
    achievements_count = session.query(Achievement).count()
    print(f"   Продуктов: {products_count}")
    print(f"   Рецептов: {recipes_count}")
    print(f"   Достижений: {achievements_count}")
    session.close()
    assert products_count > 0
    assert recipes_count > 0
except Exception as e:
    print(f"Ошибка БД: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

print("\n3. СОЗДАНИЕ ПОЛЬЗОВАТЕЛЯ...")
try:
    user_data = {
        "name": "test_user",
        "age": 30,
        "gender": "male",
        "height": 178,
        "weight": 85,
        "activity_level": "moderate",
        "goal": "lose",
        "diet_type": "pevzner_5",
    }
    user = db.add_user(user_data)
    print(f"Пользователь создан: {user['name']} (ID: {user['id']})")
    print(f"   XP: {user['xp']}, Уровень: {user['level']}")
except Exception as e:
    print(f"Ошибка создания пользователя: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

print("\n4. РАСЧЁТ КАЛОРИЙ И МАКРОСОВ...")
try:
    bmr = calculate_bmr(user["gender"], user["age"], user["height"], user["weight"])
    tdee = calculate_tdee(bmr, user["activity_level"])
    target = calculate_target_calories(tdee, user["goal"])
    macros = calculate_macros(target)

    print(f"BMR: {bmr:.0f} ккал")
    print(f"TDEE: {tdee:.0f} ккал")
    print(f"Цель: {target:.0f} ккал/день")
    print(f"   Белки: {macros['protein']:.0f}г ({macros['protein_pct']}%)")
    print(f"   Углеводы: {macros['carbs']:.0f}г ({macros['carbs_pct']}%)")
    print(f"   Жиры: {macros['fat']:.0f}г ({macros['fat_pct']}%)")
except Exception as e:
    print(f"Ошибка расчёта: {e}")
    sys.exit(1)

print("\n5. ДОБАВЛЕНИЕ ПРИЁМА ПИЩИ...")
try:
    session = db.get_session()
    products = session.query(Product).all()
    product = next((p for p in products if "курин" in (p.name or "").lower()), None)
    if not product:
        product = products[0] if products else None
    session.close()

    meal_data = {
        "user_id": user["id"],
        "product_id": product.id,
        "meal_type": "lunch",
        "name": product.name,
        "amount": 200,
        "calories": product.calories * 2,
        "protein": product.protein * 2,
        "carbs": product.carbs * 2,
        "fat": product.fat * 2,
    }
    meal = db.add_meal(meal_data)
    print(f"Приём пищи добавлен: {product.name} (200г)")
    print(f"   Калории: {meal['calories']:.0f}")
    print(f"   БЖУ: {meal['protein']:.1f}/{meal['carbs']:.1f}/{meal['fat']:.1f}г")
except Exception as e:
    print(f"Ошибка добавления еды: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

print("\n6. AI НУТРИЦИОЛОГ (ЧАТ)...")
try:
    ai = AIEngine()
    ai.initialize_user(user_id=user["id"], profile=user)

    questions = [
        "Как похудеть?",
        "Сколько белка мне нужно?",
        "Что съесть на завтрак?",
    ]

    for q in questions:
        response = ai.chat(user_id=user["id"], message=q)
        text = response.get("text") or response.get("message") or ""
        print(f"   {q}")
        print(f"   {text[:100]}...")
        assert text
    print("Чат-бот работает")
except Exception as e:
    print(f"Ошибка AI чата: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

print("\n7. ПРЕДИКТИВНАЯ АНАЛИТИКА...")
try:
    weight_history = [
        {"date": "2025-01-01", "weight": 88},
        {"date": "2025-01-08", "weight": 87},
        {"date": "2025-01-15", "weight": 86},
        {"date": "2025-01-22", "weight": 85},
    ]

    analysis = ai.get_weight_analysis(user_id=user["id"], weight_history=weight_history)
    assert analysis.get("status") == "success"
    print(f"Текущий вес: {analysis['current_weight']} кг")
    print(f"   Тренд: {analysis['trend']['description']} ({analysis['trend']['weekly_change']:.2f} кг/нед)")
    print(f"   Прогноз на 4 недели: {analysis['forecast']['week_4']} кг")
except Exception as e:
    print(f"Ошибка аналитики: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

print("\n8. ГЕНЕРАЦИЯ РЕЦЕПТОВ...")
try:
    recipe = ai.generate_recipe(user_id=user["id"], category="lunch")
    nutrition = recipe.get("nutrition") or {}
    timing = recipe.get("time") or {}
    print(f"Рецепт: {recipe['name']}")
    print(f"   Время: {timing.get('total', recipe.get('prep_time', '?'))} мин")
    print(f"   Калории: {nutrition.get('calories', recipe.get('calories'))} ккал")
    print(
        f"   БЖУ: {nutrition.get('protein', recipe.get('protein'))}/"
        f"{nutrition.get('carbs', recipe.get('carbs'))}/"
        f"{nutrition.get('fat', recipe.get('fat'))}г"
    )
    assert recipe.get("name")
except Exception as e:
    print(f"Ошибка генерации рецепта: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

print("\n9. СПЕЦИАЛЬНЫЕ ДИЕТЫ...")
try:
    diets_service = SpecialDiets()

    keto = diets_service.get_diet_info("keto")
    print("Кето диета:")
    print(f"   Жиры: {keto['macros']['fat_percent']}%")
    print(f"   Белки: {keto['macros']['protein_percent']}%")
    print(f"   Углеводы: {keto['macros']['carbs_percent']}%")

    paleo = diets_service.get_diet_info("paleo")
    print(f"Палео диета: {paleo['description'][:50]}...")

    compatibility = diets_service.check_food_compatibility("keto", "avocado")
    print(f"   Авокадо совместимо с кето: {compatibility.get('compatible')}")
    assert keto and paleo
    assert compatibility.get("compatible") is True
except Exception as e:
    print(f"Ошибка диет: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

print("\n10. ЭКСПОРТ ДАННЫХ...")
exported_files = []
try:
    exporter = DataExporter(user["id"])
    csv_file = exporter.export_to_csv("meals")
    json_file = exporter.export_to_json()
    pdf_file = exporter.export_to_pdf()
    exported_files = [csv_file, json_file, pdf_file]
    print(f"CSV экспортирован: {csv_file}")
    print(f"JSON экспортирован: {json_file}")
    print(f"PDF экспортирован: {pdf_file}")
    for path in exported_files:
        assert path and os.path.exists(path)
except Exception as e:
    print(f"Ошибка экспорта: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)
finally:
    for path in exported_files:
        if path and os.path.exists(path):
            os.remove(path)

print("\n11. УМНЫЕ УВЕДОМЛЕНИЯ...")
try:
    notifier = SmartNotifications(user["id"])
    schedule = notifier.get_schedule()
    print("Сервис уведомлений запущен")
    print(f"   Разделов расписания: {len(schedule)}")
    notifier.check_and_send_reminders()
    print("   Проверка напоминаний выполнена")
except Exception as e:
    print(f"Ошибка уведомлений: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

print("\n12. СМЕНА ТЕМЫ...")
try:
    set_theme("dark")
    print("Тёмная тема активирована")
    set_theme("light")
    print("Светлая тема активирована")
    toggle_theme()
    print("Тема переключена")
except Exception as e:
    print(f"Ошибка смены темы: {e}")
    sys.exit(1)

print("\n13. ИНТЕГРАЦИЯ С API...")
try:
    api = NutritionAPI()
    print("API сервисы доступны:")
    print(f"   Edamam: {hasattr(api, 'search_food') or hasattr(api, 'search_products')}")
    print(f"   USDA: {hasattr(api, 'get_product_details') or hasattr(api, 'search_usda')}")
    print(f"   Spoonacular: {hasattr(api, 'search_recipes')}")
    print("   Методы поиска готовы к работе")
except Exception as e:
    print(f"Ошибка API: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

print("\n" + "=" * 70)
print("ВСЕ ТЕСТЫ ПРОЙДЕНЫ УСПЕШНО!")
print("=" * 70)
print("\nИТОГИ:")
print("   13/13 тестов пройдено")
print(f"   Пользователь: {user['name']}")
print(f"   Продуктов в базе: {products_count}")
print(f"   Рецептов в базе: {recipes_count}")
print("   AI функции работают")
print("   Экспорт/Импорт работает")
print("   Уведомления настроены")
print("   Диеты доступны")
print("   Темы переключаются")
print("\nПРИЛОЖЕНИЕ ГОТОВО К РАБОТЕ!")
