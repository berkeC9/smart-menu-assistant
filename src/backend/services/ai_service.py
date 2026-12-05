"""AI menu assistant service with external LLM clients and local fallback."""

import json
import re
from typing import Any, Optional, Sequence

import httpx

from src.backend.config import settings
from src.backend.models.schemas import ChatMessage, DishResponse

PLACEHOLDER_KEYS = {"", "your_api_key_here", "changeme", "none"}

TURKISH_MARKERS = (
    "alerji",
    "alerjim",
    "ne yiyebilirim",
    "öner",
    "oner",
    "yemek",
    "tatlı",
    "tatli",
    "çorba",
    "corba",
    "salata",
    "kalori",
    "acısız",
    "acisiz",
    "süt",
    "fıstık",
    "glutensiz",
    "var mı",
    "varmi",
)


def _is_turkish_text(text: str) -> bool:
    """Detect whether the user message is written in Turkish."""
    lowered = text.lower()
    if any(ch in lowered for ch in ("ç", "ğ", "ı", "ö", "ş", "ü")):
        return True
    return any(marker in lowered for marker in TURKISH_MARKERS)


def _format_dish_for_prompt(dish: DishResponse) -> dict[str, Any]:
    """Serialize only the fields needed by the language model."""
    return {
        "id": dish.id,
        "name": dish.name,
        "category": dish.category.value,
        "price": dish.price,
        "calories": dish.nutrition_facts.calories,
        "protein_g": dish.nutrition_facts.protein_g,
        "ingredients": dish.ingredients,
        "allergens": [a.value for a in dish.allergens],
        "may_contain_traces": [t.value for t in dish.may_contain_traces],
        "is_vegan": dish.is_vegan,
        "is_vegetarian": dish.is_vegetarian,
        "is_gluten_free": dish.is_gluten_free,
        "spice_level": dish.spice_level.value,
    }


def build_system_prompt(
    safe_dishes: Sequence[DishResponse],
    constraints: dict[str, Any],
) -> str:
    """Build the system instruction restricting recommendations to pre-filtered dishes."""
    menu_json = json.dumps(
        [_format_dish_for_prompt(d) for d in safe_dishes],
        ensure_ascii=False,
    )
    excluded = ", ".join(constraints.get("exclude_allergens") or []) or "none"
    diets = ", ".join(constraints.get("diets") or []) or "none"
    max_cal = constraints.get("max_calories") or "no limit"

    return (
        "You are Smart Menu Assistant, a helpful restaurant food advisor.\n"
        "Strict safety rules:\n"
        "1. Recommend ONLY dishes from the ALLOWED_SAFE_MENU JSON list below.\n"
        "2. Never invent dishes or ingredients that are not in ALLOWED_SAFE_MENU.\n"
        "3. If ALLOWED_SAFE_MENU is empty, politely explain that no dish matches all active "
        "safety and dietary filters, and suggest relaxing non-allergy filters (such as category or calories).\n"
        "4. Reply in the same language as the user's message (Turkish or English) in 2 to 4 concise sentences.\n"
        "5. Respond strictly as valid JSON with this exact shape:\n"
        '{"reply": "your natural language answer", "recommended_ids": [1, 2]}\n'
        "Pick at most 3 dish IDs in recommended_ids that best fit the user's request.\n\n"
        f"Active excluded allergens: {excluded} (exclude_traces={constraints.get('exclude_traces', True)})\n"
        f"Active dietary preferences: {diets}\n"
        f"Max calories: {max_cal}\n"
        f"ALLOWED_SAFE_MENU:\n{menu_json}"
    )


def select_top_dishes(
    safe_dishes: Sequence[DishResponse],
    message: str,
    limit: int = 3,
) -> list[DishResponse]:
    """Rank pre-filtered safe dishes against keywords in the user's message."""
    if not safe_dishes or limit <= 0:
        return []

    lowered = message.lower()
    tokens = [tok for tok in re.findall(r"[a-zA-ZçğıöşüÇĞİÖŞÜ]{3,}", lowered)]
    wants_light = any(w in lowered for w in ("light", "low calorie", "under", "hafif", "düşük kalori", "az kalori"))
    wants_protein = any(w in lowered for w in ("protein", "filling", "doyurucu", "spor"))
    course_priority = {
        "main": 1.2,
        "salad": 1.0,
        "soup": 0.9,
        "starter": 0.8,
        "dessert": 0.6,
        "side": 0.4,
        "beverage": 0.0,
    }

    def score(dish: DishResponse) -> tuple[float, float]:
        points = course_priority.get(dish.category.value, 0.5)
        haystack = " ".join([dish.name, dish.description, dish.category.value, *dish.ingredients]).lower()
        for tok in tokens:
            if tok in haystack:
                points += 2.0
        if not dish.may_contain_traces:
            points += 0.5
        if wants_light and dish.category.value != "beverage":
            points += max(0.0, (650 - dish.nutrition_facts.calories) / 300.0)
        if wants_protein:
            points += dish.nutrition_facts.protein_g / 15.0
        return (points, -dish.price)

    ranked = sorted(safe_dishes, key=score, reverse=True)
    return ranked[:limit]


def build_fallback_reply(
    message: str,
    safe_dishes: Sequence[DishResponse],
    constraints: dict[str, Any],
) -> tuple[str, list[DishResponse]]:
    """Build a deterministic answer when no external LLM key is configured or reachable."""
    is_tr = _is_turkish_text(message)
    excluded = constraints.get("exclude_allergens") or []
    diets = constraints.get("diets") or []

    if not safe_dishes:
        if is_tr:
            return (
                "Seçtiğiniz alerjen ve filtre kısıtlarının tamamına uyan güvenli bir yemek bulunamadı. "
                "Alerjen seçimlerinizi koruyarak kategori veya kalori sınırını esnetmeyi deneyebilirsiniz.",
                [],
            )
        return (
            "No dishes on our menu match all of your active allergen and filter rules, "
            "including cross-contamination trace checks. You can keep your allergy filters "
            "active and try broadening the category or calorie limit.",
            [],
        )

    picks = select_top_dishes(safe_dishes, message, limit=3)
    dish_summaries = [
        f"{d.name} ({d.nutrition_facts.calories} kcal, ${d.price:.2f})" for d in picks
    ]

    if is_tr:
        guard_note = (
            f" ({', '.join(excluded)} alerjenleri ve eser miktar riskleri elendi)"
            if excluded
            else ""
        )
        diet_note = f" [{', '.join(diets)}]" if diets else ""
        reply = (
            f"Menümüzde kriterlerinize uygun {len(safe_dishes)} güvenli seçenek bulundu{guard_note}{diet_note}. "
            f"Öne çıkan önerilerim: {', '.join(dish_summaries)}. "
            "Detaylı malzeme ve besin değerleri için aşağıdaki kartlara tıklayabilirsiniz."
        )
        return reply, picks

    guard_note = (
        f" after excluding {', '.join(excluded)} (including trace warnings)"
        if excluded
        else ""
    )
    diet_note = f" matching {', '.join(diets)}" if diets else ""
    reply = (
        f"I found {len(safe_dishes)} safe dish{'es' if len(safe_dishes) != 1 else ''} on the menu"
        f"{guard_note}{diet_note}. Top picks for you: {', '.join(dish_summaries)}. "
        "Click any dish card below to view its full ingredient list and nutrition facts."
    )
    return reply, picks
