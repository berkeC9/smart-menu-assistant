"""Menu loading, filtering, and sorting service backed by seed_menu.json."""

from functools import lru_cache
import json
from pathlib import Path
from typing import Callable, Optional, Sequence

from src.backend.models.schemas import DishCategory, DishResponse, SpiceLevel

DATA_FILE = Path(__file__).resolve().parent.parent / "data" / "seed_menu.json"

_CATEGORY_ALIASES: dict[str, str] = {
    "starter": DishCategory.STARTER.value,
    "starters": DishCategory.STARTER.value,
    "soup": DishCategory.SOUP.value,
    "soups": DishCategory.SOUP.value,
    "salad": DishCategory.SALAD.value,
    "salads": DishCategory.SALAD.value,
    "main": DishCategory.MAIN.value,
    "mains": DishCategory.MAIN.value,
    "side": DishCategory.SIDE.value,
    "sides": DishCategory.SIDE.value,
    "dessert": DishCategory.DESSERT.value,
    "desserts": DishCategory.DESSERT.value,
    "beverage": DishCategory.BEVERAGE.value,
    "beverages": DishCategory.BEVERAGE.value,
}

_SPICE_RANK: dict[str, int] = {
    SpiceLevel.NONE.value: 0,
    SpiceLevel.MILD.value: 1,
    SpiceLevel.MEDIUM.value: 2,
    SpiceLevel.HOT.value: 3,
}

_SPICE_INPUT_MAP: dict[str, int] = {
    "0": 0,
    "none": 0,
    "1": 1,
    "mild": 1,
    "2": 2,
    "medium": 2,
    "3": 3,
    "hot": 3,
}

_SORT_KEYS: dict[str, tuple[Callable[[DishResponse], object], bool]] = {
    "calorie-asc": (lambda d: d.nutrition_facts.calories, False),
    "calorie_asc": (lambda d: d.nutrition_facts.calories, False),
    "calorie-desc": (lambda d: d.nutrition_facts.calories, True),
    "calorie_desc": (lambda d: d.nutrition_facts.calories, True),
    "protein-asc": (lambda d: d.nutrition_facts.protein_g, False),
    "protein_asc": (lambda d: d.nutrition_facts.protein_g, False),
    "protein-desc": (lambda d: d.nutrition_facts.protein_g, True),
    "protein_desc": (lambda d: d.nutrition_facts.protein_g, True),
    "carbs-asc": (lambda d: d.nutrition_facts.carbs_g, False),
    "carbs_asc": (lambda d: d.nutrition_facts.carbs_g, False),
    "carbs-desc": (lambda d: d.nutrition_facts.carbs_g, True),
    "carbs_desc": (lambda d: d.nutrition_facts.carbs_g, True),
    "fat-asc": (lambda d: d.nutrition_facts.fat_g, False),
    "fat_asc": (lambda d: d.nutrition_facts.fat_g, False),
    "fat-desc": (lambda d: d.nutrition_facts.fat_g, True),
    "fat_desc": (lambda d: d.nutrition_facts.fat_g, True),
    "spice-asc": (lambda d: _SPICE_RANK.get(d.spice_level.value, 0), False),
    "spice_asc": (lambda d: _SPICE_RANK.get(d.spice_level.value, 0), False),
    "spice-desc": (lambda d: _SPICE_RANK.get(d.spice_level.value, 0), True),
    "spice_desc": (lambda d: _SPICE_RANK.get(d.spice_level.value, 0), True),
    "name-asc": (lambda d: d.name.lower(), False),
    "name_asc": (lambda d: d.name.lower(), False),
    "name-desc": (lambda d: d.name.lower(), True),
    "name_desc": (lambda d: d.name.lower(), True),
    "price-asc": (lambda d: d.price, False),
    "price_asc": (lambda d: d.price, False),
    "price-desc": (lambda d: d.price, True),
    "price_desc": (lambda d: d.price, True),
}


def _parse_csv_values(values: Optional[Sequence[str]]) -> list[str]:
    """Split comma-separated query values and normalize to lowercase."""
    if not values:
        return []
    parsed: list[str] = []
    for entry in values:
        for part in str(entry).split(","):
            cleaned = part.strip().lower()
            if cleaned:
                parsed.append(cleaned)
    return parsed


def _normalize_category(raw_category: Optional[str]) -> Optional[str]:
    """Normalize singular or plural category names; return None for 'all'."""
    if not raw_category:
        return None
    cleaned = raw_category.strip().lower()
    if not cleaned or cleaned == "all":
        return None
    return _CATEGORY_ALIASES.get(cleaned, cleaned)


def _resolve_spice_limit(max_spice_level: Optional[str | int]) -> Optional[int]:
    """Convert numeric ('0'..'3') or named spice levels to an integer rank."""
    if max_spice_level is None:
        return None
    key = str(max_spice_level).strip().lower()
    if not key or key == "all":
        return None
    return _SPICE_INPUT_MAP.get(key)


def _matches_diets(dish: DishResponse, diets: list[str]) -> bool:
    """Return True if the dish satisfies every requested dietary label."""
    for diet in diets:
        normalized = diet.replace("-", "_")
        if normalized == "vegan" and not dish.is_vegan:
            return False
        if normalized == "vegetarian" and not dish.is_vegetarian:
            return False
        if normalized == "gluten_free" and not dish.is_gluten_free:
            return False
    return True


def _matches_search(dish: DishResponse, term: str) -> bool:
    """Case-insensitive match against dish name, description, and ingredients."""
    haystack = " ".join([dish.name, dish.description, *dish.ingredients]).lower()
    return term in haystack


@lru_cache(maxsize=1)
def load_menu_data(data_path: Path = DATA_FILE) -> tuple[DishResponse, ...]:
    """Load and validate all dishes from the JSON seed file."""
    with data_path.open("r", encoding="utf-8") as handle:
        raw_items = json.load(handle)
    return tuple(DishResponse.model_validate(item) for item in raw_items)


def get_all_dishes() -> list[DishResponse]:
    """Return all available dishes in default menu order."""
    return [dish for dish in load_menu_data() if dish.is_available]


def get_dish_by_id(dish_id: int) -> Optional[DishResponse]:
    """Return a single dish by its ID, or None if not found."""
    for dish in load_menu_data():
        if dish.id == dish_id:
            return dish
    return None


def get_categories() -> list[str]:
    """Return all supported menu categories in display order."""
    return [category.value for category in DishCategory]


def filter_menu(
    *,
    search: Optional[str] = None,
    category: Optional[str] = None,
    exclude_allergens: Optional[Sequence[str]] = None,
    exclude_traces: bool = True,
    diets: Optional[Sequence[str]] = None,
    max_calories: Optional[int] = None,
    max_spice_level: Optional[str | int] = None,
    sort: Optional[str] = None,
    dishes: Optional[Sequence[DishResponse]] = None,
) -> list[DishResponse]:
    """Filter and sort dishes according to safety and dietary criteria."""
    results = list(dishes) if dishes is not None else get_all_dishes()

    normalized_category = _normalize_category(category)
    if normalized_category is not None:
        results = [d for d in results if d.category.value == normalized_category]

    search_term = (search or "").strip().lower()
    if search_term:
        results = [d for d in results if _matches_search(d, search_term)]

    excluded = set(_parse_csv_values(exclude_allergens))
    if excluded:
        filtered: list[DishResponse] = []
        for dish in results:
            dish_allergens = {a.value for a in dish.allergens}
            if dish_allergens & excluded:
                continue
            if exclude_traces:
                trace_allergens = {t.value for t in dish.may_contain_traces}
                if trace_allergens & excluded:
                    continue
            filtered.append(dish)
        results = filtered

    parsed_diets = _parse_csv_values(diets)
    if parsed_diets:
        results = [d for d in results if _matches_diets(d, parsed_diets)]

    if max_calories is not None:
        results = [d for d in results if d.nutrition_facts.calories <= max_calories]

    spice_limit = _resolve_spice_limit(max_spice_level)
    if spice_limit is not None:
        results = [
            d for d in results if _SPICE_RANK.get(d.spice_level.value, 0) <= spice_limit
        ]

    if sort:
        sort_spec = _SORT_KEYS.get(sort.strip().lower())
        if sort_spec is not None:
            key_fn, reverse = sort_spec
            results.sort(key=key_fn, reverse=reverse)

    return results
