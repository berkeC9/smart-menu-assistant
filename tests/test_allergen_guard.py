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


# ---------------------------------------------------------------------------
# normalization helpers
# ---------------------------------------------------------------------------


def test_normalize_allergen_codes_dedupes_and_drops_unknown_codes():
    result = normalize_allergen_codes(["Peanut", "tree-nut", "peanut", "chocolate", "tree nut"])
    assert result == ["peanut", "tree_nut"]


def test_normalize_allergen_codes_handles_empty_input():
    assert normalize_allergen_codes(None) == []
    assert normalize_allergen_codes([]) == []


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("mains", "main"), ("Desserts", "dessert"), ("drinks", "beverage"), ("all", None), (None, None)],
)
def test_normalize_category(raw, expected):
    assert normalize_category(raw) == expected


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("0", 0), ("none", 0), ("mild", 1), ("2", 2), ("HOT", 3), ("all", None), (None, None), ("extreme", None)],
)
def test_parse_spice_rank(raw, expected):
    assert parse_spice_rank(raw) == expected


# ---------------------------------------------------------------------------
# filter_safe_dishes against the seed menu
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("allergen", ALL_ALLERGENS)
def test_filter_removes_every_dish_with_allergen_or_trace(seed_dishes, allergen):
    safe = filter_safe_dishes(seed_dishes, exclude_allergens=[allergen])

    for dish in safe:
        assert allergen not in _codes(dish.allergens), f"{dish.name} contains {allergen}"
        assert allergen not in _codes(dish.may_contain_traces), f"{dish.name} may contain {allergen}"

    unsafe = [
        d for d in seed_dishes
        if allergen in _codes(d.allergens) or allergen in _codes(d.may_contain_traces)
    ]
    assert len(safe) == len(seed_dishes) - len(unsafe)


def test_peanut_exclusion_removes_known_peanut_and_trace_dishes(seed_dishes):
    safe_ids = {d.id for d in filter_safe_dishes(seed_dishes, exclude_allergens=["peanut"])}
    # 8 and 13 contain peanut; 4, 11, 12 and 17 carry peanut trace warnings.
    for dish_id in (4, 8, 11, 12, 13, 17):
        assert dish_id not in safe_ids


def test_peanut_trace_dishes_return_when_traces_allowed(seed_dishes):
    safe_ids = {
        d.id for d in filter_safe_dishes(seed_dishes, exclude_allergens=["peanut"], exclude_traces=False)
    }
    assert {4, 11, 12, 17} <= safe_ids
    assert 8 not in safe_ids and 13 not in safe_ids


def test_multiple_allergens_are_all_excluded(seed_dishes):
    blocked = {"peanut", "dairy", "gluten"}
    safe = filter_safe_dishes(seed_dishes, exclude_allergens=sorted(blocked))
    assert safe, "expected at least one dish to remain"
    for dish in safe:
        assert not (_codes(dish.allergens) | _codes(dish.may_contain_traces)) & blocked


def test_filter_combines_diet_calorie_spice_and_category(seed_dishes):
    safe = filter_safe_dishes(
        seed_dishes,
        diets=["vegan"],
        max_calories=400,
        max_spice_level="mild",
        category="mains",
    )
    assert [d.id for d in safe] == []  # vegan mains under 400 kcal are all too spicy or too heavy

    safe = filter_safe_dishes(seed_dishes, diets=["vegan"], max_calories=420, category="main")
    assert [d.id for d in safe] == [11, 14]
    for dish in safe:
        assert dish.is_vegan
        assert dish.nutrition_facts.calories <= 420


def test_filter_search_matches_ingredients(seed_dishes):
    results = filter_safe_dishes(seed_dishes, search="salmon")
    assert [d.id for d in results] == [9]
