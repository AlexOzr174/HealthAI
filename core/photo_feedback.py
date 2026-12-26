"""Локальная память исправлений распознавания фото."""
from __future__ import annotations

import json
import math
import shutil
from pathlib import Path
from typing import Optional

from config.settings import BASE_DIR
from database.operations import add_photo_correction, list_photo_corrections, search_products

CORRECTIONS_DIR = Path(BASE_DIR) / "database" / "photo_corrections"
SIMILARITY_THRESHOLD = 0.86


def cosine_similarity(left: list[float], right: list[float]) -> float:
    if not left or not right or len(left) != len(right):
        return 0.0
    dot = sum(a * b for a, b in zip(left, right))
    norm_l = math.sqrt(sum(a * a for a in left)) or 1.0
    norm_r = math.sqrt(sum(b * b for b in right)) or 1.0
    return dot / (norm_l * norm_r)


def nutrition_for_answer(name: str, grams: float, product=None) -> dict:
    """Посчитать калории и БЖУ по продукту из базы или оставить нули для своего названия."""
    grams = max(1.0, float(grams or 100))
    factor = grams / 100.0
    chosen = product
    if chosen is None and name.strip():
        found = search_products(name.strip(), limit=1)
        chosen = found[0] if found else None
    if chosen is None:
        return {
            "product_id": None,
            "calories": 0.0,
            "protein": 0.0,
            "fat": 0.0,
            "carbs": 0.0,
            "grams": grams,
        }
    return {
        "product_id": chosen.id,
        "calories": round(float(chosen.calories) * factor, 1),
        "protein": round(float(chosen.protein) * factor, 1),
        "fat": round(float(chosen.fat) * factor, 1),
        "carbs": round(float(chosen.carbs) * factor, 1),
        "grams": grams,
    }


def save_correction(
    user_id: int,
    image_path: str,
    embedding: list[float],
    predicted_name: str,
    correct_name: str,
    grams: float,
    product=None,
) -> dict:
    if not embedding:
        raise ValueError("не удалось получить вектор снимка")
    nutrition = nutrition_for_answer(correct_name, grams, product)
    CORRECTIONS_DIR.mkdir(parents=True, exist_ok=True)
    stored = CORRECTIONS_DIR / f"user{user_id}_{Path(image_path).stem}.jpg"
    try:
        shutil.copy2(image_path, stored)
        stored_path = str(stored)
    except OSError:
        stored_path = image_path
    return add_photo_correction(
        user_id,
        {
            "image_path": stored_path,
            "embedding_json": json.dumps(embedding),
            "predicted_name": predicted_name,
            "correct_name": correct_name.strip(),
            "product_id": nutrition["product_id"],
            "grams": nutrition["grams"],
            "calories": nutrition["calories"],
            "protein": nutrition["protein"],
            "fat": nutrition["fat"],
            "carbs": nutrition["carbs"],
        },
    )


def find_similar_correction(user_id: int, embedding: list[float]) -> Optional[dict]:
    if not embedding:
        return None
    best = None
    best_score = 0.0
    for row in list_photo_corrections(user_id):
        try:
            saved = json.loads(row["embedding_json"])
        except (TypeError, json.JSONDecodeError):
            continue
        score = cosine_similarity(embedding, saved)
        if score > best_score:
            best_score = score
            best = row
    if best is None or best_score < SIMILARITY_THRESHOLD:
        return None
    result = dict(best)
    result["similarity"] = best_score
    return result


def correction_to_ui_results(correction: dict) -> dict:
    name = correction["correct_name"]
    calories = int(round(float(correction.get("calories") or 0)))
    protein = float(correction.get("protein") or 0)
    fat = float(correction.get("fat") or 0)
    carbs = float(correction.get("carbs") or 0)
    similarity = float(correction.get("similarity") or 1.0)
    return {
        "products": [
            {
                "name": name,
                "label_en": name,
                "food_class": name,
                "confidence": similarity,
                "calories": calories,
                "macros": {"protein": protein, "fat": fat, "carbs": carbs},
            }
        ],
        "total_calories": calories,
        "total_macros": {"protein": protein, "fat": fat, "carbs": carbs},
        "source": "feedback",
        "feedback_note": "Ответ взят из вашего прошлого исправления похожего фото.",
    }
