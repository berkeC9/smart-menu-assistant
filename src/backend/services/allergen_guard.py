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
