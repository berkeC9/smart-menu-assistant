"""FastAPI route handler for the allergen-aware AI chat assistant."""

from fastapi import APIRouter

from src.backend.models import database
from src.backend.models.schemas import Allergen, ChatRequest, ChatResponse
from src.backend.services import ai_service, allergen_guard, menu_service

router = APIRouter(prefix="/api/chat", tags=["chat"])


def _record_chat_turn(
    user_message: str,
    assistant_reply: str,
    excluded_allergens: list[str],
    exclude_traces: bool,
    recommended_ids: list[int],
    safe_dish_count: int,
) -> None:
    """Persist a chat turn to SQLite without interrupting the response on failure."""
    try:
        database.log_chat_turn(
            user_message=user_message,
            assistant_reply=assistant_reply,
            excluded_allergens=excluded_allergens,
            exclude_traces=exclude_traces,
            recommended_dish_ids=recommended_ids,
            safe_dish_count=safe_dish_count,
        )
    except Exception:
        return


@router.post("", response_model=ChatResponse)
async def chat_with_assistant(payload: ChatRequest) -> ChatResponse:
    """Pre-filter menu items for safety and return an AI assistant response."""
    all_dishes = menu_service.get_all_dishes()
    safe_dishes, constraints = allergen_guard.filter_dishes_for_chat(
        all_dishes,
        payload.message,
        exclude_allergens=payload.exclude_allergens,
        exclude_traces=payload.exclude_traces,
        diets=payload.diets,
        max_calories=payload.max_calories,
        history=payload.history,
    )

    reply_text, recommended_dishes = await ai_service.generate_chat_reply(
        payload.message,
        safe_dishes,
        constraints,
        history=payload.history,
    )

    active_allergens = [
        Allergen(code) for code in (constraints.get("exclude_allergens") or [])
    ]

    _record_chat_turn(
        user_message=payload.message,
        assistant_reply=reply_text,
        excluded_allergens=[a.value for a in active_allergens],
        exclude_traces=bool(constraints.get("exclude_traces", True)),
        recommended_ids=[dish.id for dish in recommended_dishes],
        safe_dish_count=len(safe_dishes),
    )

    return ChatResponse(
        reply=reply_text,
        recommended_dishes=recommended_dishes,
        exclude_allergens=active_allergens,
        safe_dish_count=len(safe_dishes),
    )
