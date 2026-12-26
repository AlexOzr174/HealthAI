"""Проверки локальной памяти исправлений фото."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.photo_feedback import (
    cosine_similarity,
    correction_to_ui_results,
    find_similar_correction,
    nutrition_for_answer,
    save_correction,
)
from database.init_db import init_database
from database.models import PhotoCorrection
from database.operations import get_session, get_user, search_products


def test_cosine_identical_and_orthogonal():
    assert cosine_similarity([1.0, 0.0], [1.0, 0.0]) == 1.0
    assert cosine_similarity([1.0, 0.0], [0.0, 1.0]) == 0.0


def test_correction_is_reused_for_similar_photo(tmp_path):
    init_database()
    user = get_user(1)
    assert user is not None
    image = tmp_path / "meal.jpg"
    image.write_bytes(b"fake-image")
    products = search_products("Банан", limit=1)
    product = products[0] if products else None
    saved = save_correction(
        user.id,
        str(image),
        [1.0, 0.0, 0.0],
        "Яблоко",
        "Банан",
        118,
        product,
    )
    assert saved["correct_name"] == "Банан"
    match = find_similar_correction(user.id, [0.99, 0.01, 0.0])
    assert match is not None
    assert match["correct_name"] == "Банан"
    miss = find_similar_correction(user.id, [0.0, 1.0, 0.0])
    assert miss is None
    ui = correction_to_ui_results(match)
    assert ui["source"] == "feedback"
    assert ui["products"][0]["name"] == "Банан"

    session = get_session()
    try:
        row = session.query(PhotoCorrection).filter(PhotoCorrection.id == saved["id"]).first()
        if row:
            session.delete(row)
            session.commit()
    finally:
        session.close()


def test_nutrition_scales_with_grams():
    init_database()
    products = search_products("Банан", limit=1)
    if not products:
        return
    nutrition = nutrition_for_answer("Банан", 200, products[0])
    assert nutrition["calories"] == round(float(products[0].calories) * 2, 1)
