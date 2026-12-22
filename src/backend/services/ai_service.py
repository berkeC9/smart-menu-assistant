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

    wants_drink = any(
        w in lowered for w in ("drink", "beverage", "lemonade", "juice", "smoothie", "içecek", "icecek")
    )
    candidates = [
        d for d in safe_dishes if wants_drink or d.category.value != "beverage"
    ] or list(safe_dishes)

    ranked = sorted(candidates, key=score, reverse=True)
    return ranked[:limit]


def build_fallback_reply(
    message: str,
    safe_dishes: Sequence[DishResponse],
    constraints: dict[str, Any],
) -> tuple[str, list[DishResponse]]:
    """Build a deterministic answer when no external LLM key is configured or reachable."""
    is_tr = _is_turkish_text(message)
    excluded = constraints.get("exclude_allergens") or []
    exclude_traces = bool(constraints.get("exclude_traces", True))
    diets = constraints.get("diets") or []

    if not safe_dishes:
        if is_tr:
            return (
                "Seçtiğiniz alerjen ve filtre kısıtlarının tamamına uyan güvenli bir yemek bulunamadı. "
                "Alerjen seçimlerinizi koruyarak kategori veya kalori sınırını esnetmeyi deneyebilirsiniz.",
                [],
            )
        trace_clause = ", including cross-contamination trace checks" if exclude_traces else ""
        return (
            f"No dishes on our menu match all of your active allergen and filter rules{trace_clause}. "
            "You can keep your allergy filters active and try broadening the category or calorie limit.",
            [],
        )

    picks = select_top_dishes(safe_dishes, message, limit=3)
    dish_summaries = [
        f"{d.name} ({d.nutrition_facts.calories} kcal, ${d.price:.2f})" for d in picks
    ]

    if is_tr:
        tr_trace = " ve eser miktar riskleri" if exclude_traces else ""
        guard_note = (
            f" ({', '.join(excluded)} alerjenleri{tr_trace} elendi)"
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

    en_trace = " (including trace warnings)" if exclude_traces else ""
    guard_note = (
        f" after excluding {', '.join(excluded)}{en_trace}"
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


def _parse_llm_json(raw_text: str) -> Optional[dict[str, Any]]:
    """Extract a JSON object from plain text or markdown code fences."""
    cleaned = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, re.DOTALL)
    if fence_match:
        cleaned = fence_match.group(1)
    else:
        brace_start = cleaned.find("{")
        brace_end = cleaned.rfind("}")
        if brace_start != -1 and brace_end > brace_start:
            cleaned = cleaned[brace_start : brace_end + 1]

    try:
        parsed = json.loads(cleaned)
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        return None


async def _call_gemini(
    system_prompt: str,
    message: str,
    history: Sequence[ChatMessage],
) -> str:
    """Send a chat completion request to the Google Gemini REST API."""
    model = settings.llm_model or "gemini-3.1-flash-lite"
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

    contents: list[dict[str, Any]] = []
    for turn in history[-8:]:
        role = "user" if turn.role == "user" else "model"
        contents.append({"role": role, "parts": [{"text": turn.content}]})
    contents.append({"role": "user", "parts": [{"text": message}]})

    payload = {
        "system_instruction": {"parts": [{"text": system_prompt}]},
        "contents": contents,
        "generationConfig": {
            "temperature": 0.3,
            "responseMimeType": "application/json",
        },
    }

    async with httpx.AsyncClient(timeout=20.0) as client:
        response = await client.post(
            url,
            params={"key": settings.llm_api_key},
            json=payload,
        )
        response.raise_for_status()
        data = response.json()

    candidates = data.get("candidates") or []
    parts = candidates[0].get("content", {}).get("parts", []) if candidates else []
    text_parts = [
        str(part.get("text", "")).strip()
        for part in parts
        if not part.get("thought") and part.get("text")
    ]
    return text_parts[-1] if text_parts else ""


async def _call_openai_compatible(
    system_prompt: str,
    message: str,
    history: Sequence[ChatMessage],
) -> str:
    """Send a chat completion request to OpenAI or Groq compatible endpoints."""
    provider = settings.llm_provider.strip().lower()
    if provider == "groq":
        url = "https://api.groq.com/openai/v1/chat/completions"
        default_model = "llama-3.3-70b-versatile"
    else:
        url = "https://api.openai.com/v1/chat/completions"
        default_model = "gpt-4o-mini"

    messages: list[dict[str, str]] = [{"role": "system", "content": system_prompt}]
    for turn in history[-8:]:
        messages.append({"role": turn.role, "content": turn.content})
    messages.append({"role": "user", "content": message})

    payload = {
        "model": settings.llm_model or default_model,
        "messages": messages,
        "temperature": 0.3,
        "response_format": {"type": "json_object"},
    }

    headers = {
        "Authorization": f"Bearer {settings.llm_api_key}",
        "Content-Type": "application/json",
    }

    async with httpx.AsyncClient(timeout=20.0) as client:
        response = await client.post(url, headers=headers, json=payload)
        response.raise_for_status()
        data = response.json()

    choices = data.get("choices") or []
    return str(choices[0].get("message", {}).get("content", "")).strip() if choices else ""


async def generate_chat_reply(
    message: str,
    safe_dishes: Sequence[DishResponse],
    constraints: dict[str, Any],
    history: Optional[Sequence[ChatMessage]] = None,
) -> tuple[str, list[DishResponse]]:
    """Generate a safe assistant reply and verified dish recommendations."""
    api_key = (settings.llm_api_key or "").strip()
    if api_key.lower() in PLACEHOLDER_KEYS:
        return build_fallback_reply(message, safe_dishes, constraints)

    if not safe_dishes:
        return build_fallback_reply(message, safe_dishes, constraints)

    system_prompt = build_system_prompt(safe_dishes, constraints)
    chat_history = list(history or [])
    provider = (settings.llm_provider or "gemini").strip().lower()

    try:
        if provider == "gemini":
            raw_output = await _call_gemini(system_prompt, message, chat_history)
        else:
            raw_output = await _call_openai_compatible(system_prompt, message, chat_history)
    except (httpx.HTTPError, KeyError, IndexError, ValueError):
        return build_fallback_reply(message, safe_dishes, constraints)

    safe_by_id = {dish.id: dish for dish in safe_dishes}
    parsed = _parse_llm_json(raw_output)
    if parsed and isinstance(parsed.get("reply"), str) and parsed["reply"].strip():
        reply_text = parsed["reply"].strip()
        raw_ids = parsed.get("recommended_ids") or []
        picked: list[DishResponse] = []
        if isinstance(raw_ids, list):
            for item in raw_ids:
                try:
                    dish_id = int(item)
                except (TypeError, ValueError):
                    continue
                if dish_id in safe_by_id and safe_by_id[dish_id] not in picked:
                    picked.append(safe_by_id[dish_id])
        if not picked:
            picked = select_top_dishes(safe_dishes, message, limit=3)
        return reply_text, picked[:4]

    if raw_output:
        return raw_output, select_top_dishes(safe_dishes, message, limit=3)

    return build_fallback_reply(message, safe_dishes, constraints)
