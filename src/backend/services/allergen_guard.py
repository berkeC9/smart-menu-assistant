"""Rule-based allergen and dietary filtering for menu dishes."""

import re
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


ALLERGEN_PATTERNS: dict[str, tuple[str, ...]] = {
    "peanut": (
        "peanut",
        "peanuts",
        "groundnut",
        "fistik",
        "fıstık",
        "fistiga",
        "fıstığa",
        "yer fistigi",
        "yer fıstığı",
    ),
    "tree_nut": (
        "tree nut",
        "tree nuts",
        "almond",
        "almonds",
        "walnut",
        "walnuts",
        "hazelnut",
        "hazelnuts",
        "cashew",
        "cashews",
        "pistachio",
        "pistachios",
        "pecan",
        "ceviz",
        "cevize",
        "findik",
        "fındık",
        "findiga",
        "fındığa",
        "badem",
        "bademe",
    ),
    "dairy": (
        "dairy",
        "milk",
        "lactose",
        "cheese",
        "butter",
        "cream",
        "yogurt",
        "sut",
        "süt",
        "sute",
        "süte",
        "laktoz",
        "peynir",
    ),
    "gluten": ("gluten", "glutene", "wheat", "barley", "rye", "celiac", "çölyak", "colyak", "bugday", "buğday"),
    "egg": ("egg", "eggs", "mayonnaise", "yumurta", "yumurtaya"),
    "soy": ("soy", "soya", "soyaya", "tofu", "edamame"),
    "seafood": (
        "seafood",
        "shellfish",
        "fish",
        "shrimp",
        "prawn",
        "crab",
        "salmon",
        "tuna",
        "balik",
        "balık",
        "baliga",
        "balığa",
        "karides",
        "deniz urunu",
        "deniz ürünü",
    ),
    "sesame": ("sesame", "tahini", "susam", "susama", "tahin"),
}

AVOIDANCE_CUES: tuple[str, ...] = (
    "allerg",
    "intoleran",
    "avoid",
    "without",
    "free",
    "no ",
    "not ",
    "can't eat",
    "cannot eat",
    "cant eat",
    "exclude",
    "alerji",
    "olmasin",
    "olmasın",
    "icermesin",
    "içermesin",
    "icermeyen",
    "içermeyen",
    "yiyemiyorum",
    "dokunuyor",
    "yasak",
)

DIRECT_FREE_TERMS: dict[str, tuple[str, ...]] = {
    "peanut": ("peanut-free", "peanut free", "fistiksiz", "fıstıksız"),
    "tree_nut": ("nut-free", "nut free", "kuruyemissiz", "kuruyemişsiz"),
    "dairy": ("dairy-free", "dairy free", "lactose-free", "lactose free", "sutsuz", "sütsüz", "laktozsuz"),
    "gluten": ("gluten-free", "gluten free", "glutensiz"),
    "egg": ("egg-free", "egg free", "yumurtasiz", "yumurtasız"),
    "soy": ("soy-free", "soy free", "soyasiz", "soyasız"),
    "seafood": ("seafood-free", "seafood free", "fish-free", "baliksiz", "balıksız"),
    "sesame": ("sesame-free", "sesame free", "susamsiz", "susamsız"),
}

COURSE_KEYWORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("main", ("main course", "main dish", "entree", "ana yemek")),
    ("starter", ("starter", "starters", "appetizer", "appetizers", "baslangic", "başlangıç", "ara sicak", "ara sıcak")),
    ("soup", ("soup", "soups", "corba", "çorba")),
    ("salad", ("salad", "salads", "salata")),
    ("dessert", ("dessert", "desserts", "sweet", "tatli", "tatlı")),
    ("side", ("side dish", "sides", "yan urun", "yan ürün")),
    ("beverage", ("beverage", "beverages", "drink", "drinks", "icecek", "içecek")),
)

CALORIE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"(?:under|below|less than|max|maximum|up to|<=?)\s*(\d{2,4})\s*(?:kcal|cal|calories)?", re.IGNORECASE),
    re.compile(r"(\d{2,4})\s*(?:kcal|cal|calories|kalori)\s*(?:or less|and under|alti|altı|ve alti|ve altı)", re.IGNORECASE),
    re.compile(r"(?:en fazla|maksimum)\s*(\d{2,4})\s*(?:kcal|kalori)", re.IGNORECASE),
)


def _contains_term(text: str, term: str) -> bool:
    """Match whole words or multi-word phrases inside normalized lowercase text."""
    pattern = r"(?<!\w)" + re.escape(term) + r"(?!\w)"
    return re.search(pattern, text) is not None


def extract_constraints_from_text(text: Optional[str]) -> dict[str, Any]:
    """Parse allergen exclusions, diets, calorie cap, spice limit, and course from user text."""
    lowered = (text or "").strip().lower()
    detected_allergens: list[str] = []
    detected_diets: list[str] = []
    max_calories: Optional[int] = None
    max_spice_level: Optional[str] = None
    category: Optional[str] = None

    if not lowered:
        return {
            "exclude_allergens": detected_allergens,
            "diets": detected_diets,
            "max_calories": max_calories,
            "max_spice_level": max_spice_level,
            "category": category,
        }

    for code, free_terms in DIRECT_FREE_TERMS.items():
        if any(_contains_term(lowered, term) for term in free_terms):
            detected_allergens.append(code)

    allergen_scan_text = re.sub(
        r"\b(?:not spicy|no spice|spice-free|spice free|non-spicy)\b",
        " ",
        lowered,
    )
    clauses = re.split(r"[.,;?!]+|\b(?:but|ama|peki)\b", allergen_scan_text)
    for clause in clauses:
        if not any(cue in clause for cue in AVOIDANCE_CUES):
            continue
        for code, terms in ALLERGEN_PATTERNS.items():
            if any(_contains_term(clause, term) for term in terms):
                detected_allergens.append(code)
        if _contains_term(clause, "nut") or _contains_term(clause, "nuts"):
            detected_allergens.extend(["peanut", "tree_nut"])

    if _contains_term(lowered, "vegan"):
        detected_diets.append("vegan")
    if _contains_term(lowered, "vegetarian") or _contains_term(lowered, "vejetaryen"):
        detected_diets.append("vegetarian")
    if any(_contains_term(lowered, term) for term in DIRECT_FREE_TERMS["gluten"]):
        detected_diets.append("gluten_free")

    for pattern in CALORIE_PATTERNS:
        match = pattern.search(lowered)
        if match:
            value = int(match.group(1))
            if 50 <= value <= 5000:
                max_calories = value
                break

    if any(
        phrase in lowered
        for phrase in ("not spicy", "no spice", "spice-free", "spice free", "non-spicy", "acisiz", "acısız")
    ):
        max_spice_level = "none"
    elif any(phrase in lowered for phrase in ("mildly spicy", "lightly spicy", "mild spice", "az aci", "az acı")):
        max_spice_level = "mild"

    for canonical_cat, keywords in COURSE_KEYWORDS:
        if any(_contains_term(lowered, kw) for kw in keywords):
            category = canonical_cat
            break

    return {
        "exclude_allergens": normalize_allergen_codes(detected_allergens),
        "diets": sorted(normalize_diets(detected_diets)),
        "max_calories": max_calories,
        "max_spice_level": max_spice_level,
        "category": category,
    }


def resolve_chat_constraints(
    message: str,
    *,
    exclude_allergens: Optional[Iterable[Any]] = None,
    exclude_traces: bool = True,
    diets: Optional[Iterable[Any]] = None,
    max_calories: Optional[int] = None,
    history: Optional[Iterable[Any]] = None,
) -> dict[str, Any]:
    """Combine UI filter selections with constraints mentioned in the chat session."""
    combined_allergens: list[Any] = list(exclude_allergens or [])
    combined_diets: list[Any] = list(diets or [])

    for turn in history or []:
        role = _read_field(turn, "role", "")
        if role != "user":
            continue
        past_parsed = extract_constraints_from_text(_read_field(turn, "content", ""))
        combined_allergens.extend(past_parsed["exclude_allergens"])
        combined_diets.extend(past_parsed["diets"])

    current_parsed = extract_constraints_from_text(message)
    combined_allergens.extend(current_parsed["exclude_allergens"])
    combined_diets.extend(current_parsed["diets"])

    resolved_calories = max_calories
    if current_parsed["max_calories"] is not None:
        if resolved_calories is None:
            resolved_calories = current_parsed["max_calories"]
        else:
            resolved_calories = min(resolved_calories, current_parsed["max_calories"])

    return {
        "exclude_allergens": normalize_allergen_codes(combined_allergens),
        "exclude_traces": bool(exclude_traces),
        "diets": sorted(normalize_diets(combined_diets)),
        "max_calories": resolved_calories,
        "max_spice_level": current_parsed["max_spice_level"],
        "category": current_parsed["category"],
    }


def filter_dishes_for_chat(
    dishes: Iterable[Any],
    message: str,
    *,
    exclude_allergens: Optional[Iterable[Any]] = None,
    exclude_traces: bool = True,
    diets: Optional[Iterable[Any]] = None,
    max_calories: Optional[int] = None,
    history: Optional[Iterable[Any]] = None,
) -> tuple[list[Any], dict[str, Any]]:
    """Resolve active chat constraints and return matching safe dishes with metadata."""
    constraints = resolve_chat_constraints(
        message,
        exclude_allergens=exclude_allergens,
        exclude_traces=exclude_traces,
        diets=diets,
        max_calories=max_calories,
        history=history,
    )
    safe_dishes = filter_safe_dishes(
        dishes,
        exclude_allergens=constraints["exclude_allergens"],
        exclude_traces=constraints["exclude_traces"],
        diets=constraints["diets"],
        max_calories=constraints["max_calories"],
        max_spice_level=constraints["max_spice_level"],
        category=constraints["category"],
    )
    return safe_dishes, constraints
