"""Unit tests for the rule-based allergen guard and natural language constraint parser."""

import pytest

from src.backend.services import menu_service
from src.backend.services.allergen_guard import (
    extract_constraints_from_text,
    filter_dishes_for_chat,
    filter_safe_dishes,
    is_dish_safe,
    normalize_allergen_codes,
    normalize_category,
    parse_spice_rank,
    resolve_chat_constraints,
)

ALL_ALLERGENS = ["peanut", "tree_nut", "dairy", "gluten", "egg", "soy", "seafood", "sesame"]


def make_dish(**overrides):
    """Build a minimal dish dict with safe defaults for unit tests."""
    dish = {
        "id": 1,
        "name": "Test Dish",
        "description": "A dish used in unit tests.",
        "category": "main",
        "ingredients": ["rice", "olive oil"],
        "allergens": [],
        "may_contain_traces": [],
        "is_vegan": True,
        "is_vegetarian": True,
        "is_gluten_free": True,
        "spice_level": "none",
        "nutrition_facts": {"calories": 300},
        "is_available": True,
    }
    dish.update(overrides)
    return dish


@pytest.fixture(scope="module")
def seed_dishes():
    """Return every dish from the seed menu as validated Pydantic models."""
    return list(menu_service.load_menu_data())


def _codes(values):
    return {getattr(v, "value", v) for v in values}


# ---------------------------------------------------------------------------
# is_dish_safe
# ---------------------------------------------------------------------------


def test_dish_with_direct_allergen_is_rejected():
    dish = make_dish(allergens=["peanut"])
    assert is_dish_safe(dish, exclude_allergens=["peanut"]) is False


def test_dish_with_trace_allergen_is_rejected_by_default():
    dish = make_dish(may_contain_traces=["peanut"])
    assert is_dish_safe(dish, exclude_allergens=["peanut"]) is False


def test_trace_allergen_is_allowed_when_trace_exclusion_disabled():
    dish = make_dish(may_contain_traces=["peanut"])
    assert is_dish_safe(dish, exclude_allergens=["peanut"], exclude_traces=False) is True


def test_direct_allergen_is_rejected_even_when_trace_exclusion_disabled():
    dish = make_dish(allergens=["dairy"])
    assert is_dish_safe(dish, exclude_allergens=["dairy"], exclude_traces=False) is False


def test_dish_without_excluded_allergens_is_safe():
    dish = make_dish(allergens=["soy"], may_contain_traces=["sesame"])
    assert is_dish_safe(dish, exclude_allergens=["peanut", "gluten"]) is True


def test_unavailable_dish_is_never_safe():
    dish = make_dish(is_available=False)
    assert is_dish_safe(dish) is False


def test_excluded_ingredient_is_rejected_by_substring():
    dish = make_dish(ingredients=["Roasted Garlic", "chickpeas"])
    assert is_dish_safe(dish, exclude_ingredients=["garlic"]) is False
    assert is_dish_safe(dish, exclude_ingredients=["onion"]) is True
