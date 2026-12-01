"""Rule-based allergen and dietary filtering for menu dishes."""

from typing import Any, Iterable, Optional

try:
    from src.backend.api.allergen_routes import SUPPORTED_ALLERGENS
except ImportError:
    SUPPORTED_ALLERGENS = []

DEFAULT_ALLERGEN_CODES: tuple[str, ...] = (
    "peanut",
    "tree_nut",
    "dairy",
    "gluten",
    "egg",
    "soy",
    "seafood",
    "sesame",
)

CATEGORY_ALIASES: dict[str, str] = {
    "starter": "starter",
    "starters": "starter",
    "appetizer": "starter",
    "appetizers": "starter",
    "soup": "soup",
    "soups": "soup",
    "salad": "salad",
    "salads": "salad",
    "main": "main",
    "mains": "main",
    "main_course": "main",
    "main_courses": "main",
    "side": "side",
    "sides": "side",
    "dessert": "dessert",
    "desserts": "dessert",
    "beverage": "beverage",
    "beverages": "beverage",
    "drink": "beverage",
    "drinks": "beverage",
}

SPICE_RANKS: dict[str, int] = {
    "0": 0,
    "none": 0,
    "1": 1,
    "mild": 1,
    "2": 2,
    "medium": 2,
    "3": 3,
    "hot": 3,
}


def _read_field(dish: Any, field: str, default: Any = None) -> Any:
    """Read a field from either a dict or a Pydantic model instance."""
    if isinstance(dish, dict):
        return dish.get(field, default)
    return getattr(dish, field, default)


def _to_code(value: Any) -> str:
    """Convert an enum value or string into a lowercase code."""
    raw = getattr(value, "value", value)
    return str(raw).strip().lower()


def _supported_codes() -> set[str]:
    """Return the set of valid allergen codes."""
    if SUPPORTED_ALLERGENS:
        return {str(item["code"]) for item in SUPPORTED_ALLERGENS}
    return set(DEFAULT_ALLERGEN_CODES)


def normalize_allergen_codes(values: Optional[Iterable[Any]]) -> list[str]:
    """Keep valid, unique allergen codes in their original order."""
    if not values:
        return []
    supported = _supported_codes()
    result: list[str] = []
    seen: set[str] = set()
    for item in values:
        code = _to_code(item).replace("-", "_").replace(" ", "_")
        if code in supported and code not in seen:
            seen.add(code)
            result.append(code)
    return result


def normalize_category(category: Optional[Any]) -> Optional[str]:
    """Map singular or plural category names to canonical menu categories."""
    if category is None:
        return None
    cleaned = _to_code(category).replace("-", "_").replace(" ", "_")
    if not cleaned or cleaned == "all":
        return None
    return CATEGORY_ALIASES.get(cleaned, cleaned)


def normalize_diets(diets: Optional[Iterable[Any]]) -> set[str]:
    """Normalize dietary filter tags such as vegan, vegetarian, and gluten_free."""
    if not diets:
        return set()
    normalized: set[str] = set()
    for item in diets:
        tag = _to_code(item).replace("-", "_").replace(" ", "_")
        if tag in {"vegan", "vegetarian", "gluten_free"}:
            normalized.add(tag)
    return normalized


def parse_spice_rank(spice_value: Optional[Any]) -> Optional[int]:
    """Convert numeric (0-3) or named spice levels to an integer rank."""
    if spice_value is None:
        return None
    cleaned = _to_code(spice_value)
    if not cleaned or cleaned == "all":
        return None
    return SPICE_RANKS.get(cleaned)


def get_dish_calories(dish: Any) -> Optional[int]:
    """Read calories from nutrition_facts or top-level dish fields."""
    nutrition = _read_field(dish, "nutrition_facts")
    if nutrition is not None:
        calories = _read_field(nutrition, "calories")
        if calories is not None:
            return int(calories)
    direct_calories = _read_field(dish, "calories")
    return int(direct_calories) if direct_calories is not None else None


def is_dish_safe(
    dish: Any,
    exclude_allergens: Optional[Iterable[Any]] = None,
    exclude_traces: bool = True,
    exclude_ingredients: Optional[Iterable[str]] = None,
) -> bool:
    """Return True only when the dish contains none of the excluded allergens or ingredients."""
    if not bool(_read_field(dish, "is_available", True)):
        return False

    blocked_allergens = set(normalize_allergen_codes(exclude_allergens))
    if blocked_allergens:
        direct = {_to_code(a) for a in (_read_field(dish, "allergens") or [])}
        if direct & blocked_allergens:
            return False

        if exclude_traces:
            traces = {_to_code(a) for a in (_read_field(dish, "may_contain_traces") or [])}
            if traces & blocked_allergens:
                return False

    if exclude_ingredients:
        dish_ingredients = [
            str(ing).strip().lower() for ing in (_read_field(dish, "ingredients") or [])
        ]
        for forbidden in exclude_ingredients:
            needle = str(forbidden).strip().lower()
            if needle and any(needle in ing for ing in dish_ingredients):
                return False

    return True


def filter_safe_dishes(
    dishes: Iterable[Any],
    *,
    exclude_allergens: Optional[Iterable[Any]] = None,
    exclude_traces: bool = True,
    diets: Optional[Iterable[Any]] = None,
    max_calories: Optional[int] = None,
    max_spice_level: Optional[Any] = None,
    category: Optional[Any] = None,
    search: Optional[str] = None,
    exclude_ingredients: Optional[Iterable[str]] = None,
    include_ingredients: Optional[Iterable[str]] = None,
) -> list[Any]:
    """Filter dishes deterministically by allergen rules, dietary flags, and limits."""
    target_category = normalize_category(category)
    required_diets = normalize_diets(diets)
    max_spice_rank = parse_spice_rank(max_spice_level)
    query = search.strip().lower() if search else ""
    required_ingredients = [
        str(item).strip().lower()
        for item in (include_ingredients or [])
        if str(item).strip()
    ]

    results: list[Any] = []
    for dish in dishes:
        if not is_dish_safe(
            dish,
            exclude_allergens=exclude_allergens,
            exclude_traces=exclude_traces,
            exclude_ingredients=exclude_ingredients,
        ):
            continue

        if target_category is not None:
            dish_category = normalize_category(_read_field(dish, "category"))
            if dish_category != target_category:
                continue

        if "vegan" in required_diets and not bool(_read_field(dish, "is_vegan", False)):
            continue
        if "vegetarian" in required_diets and not bool(_read_field(dish, "is_vegetarian", False)):
            continue
        if "gluten_free" in required_diets and not bool(_read_field(dish, "is_gluten_free", False)):
            continue

        if max_calories is not None:
            calories = get_dish_calories(dish)
            if calories is not None and calories > max_calories:
                continue

        if max_spice_rank is not None:
            dish_spice_rank = parse_spice_rank(_read_field(dish, "spice_level", "none"))
            if dish_spice_rank is not None and dish_spice_rank > max_spice_rank:
                continue

        if required_ingredients:
            dish_ings = [
                str(ing).strip().lower() for ing in (_read_field(dish, "ingredients") or [])
            ]
            if not all(any(req in ing for ing in dish_ings) for req in required_ingredients):
                continue

        if query:
            name_text = str(_read_field(dish, "name", "")).lower()
            desc_text = str(_read_field(dish, "description", "")).lower()
            ing_text = " ".join(
                str(ing).lower() for ing in (_read_field(dish, "ingredients") or [])
            )
            if query not in name_text and query not in desc_text and query not in ing_text:
                continue

        results.append(dish)

    return results
