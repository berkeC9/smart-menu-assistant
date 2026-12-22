"""FastAPI route handlers for menu browsing, dish details, and categories."""

from typing import Optional

from fastapi import APIRouter, HTTPException, Query

from src.backend.models.schemas import DishResponse
from src.backend.services import menu_service

router = APIRouter(prefix="/api", tags=["menu"])


@router.get("/menu", response_model=list[DishResponse])
def list_menu(
    search: Optional[str] = Query(default=None, description="Search by name, description, or ingredient."),
    category: Optional[str] = Query(default=None, description="Filter by category (singular or plural)."),
    exclude_allergens: Optional[list[str]] = Query(
        default=None,
        description="Allergens to exclude (comma-separated or repeated params).",
    ),
    exclude_traces: bool = Query(
        default=True,
        description="Also exclude dishes with matching may_contain_traces warnings.",
    ),
    diets: Optional[list[str]] = Query(
        default=None,
        description="Dietary filters: vegan, vegetarian, gluten_free.",
    ),
    max_calories: Optional[int] = Query(default=None, gt=0, description="Maximum calories per serving."),
    max_spice_level: Optional[str] = Query(
        default=None,
        description="Maximum spice level (0-3 or none/mild/medium/hot).",
    ),
    sort: Optional[str] = Query(
        default=None,
        description=(
            "Sort order: price-asc, price-desc, calorie-asc, calorie-desc, "
            "protein-asc, protein-desc, carbs-asc, carbs-desc, fat-asc, fat-desc, "
            "spice-asc, spice-desc, name-asc, name-desc."
        ),
    ),
) -> list[DishResponse]:
    """Return menu dishes matching the requested safety and dietary filters."""
    return menu_service.filter_menu(
        search=search,
        category=category,
        exclude_allergens=exclude_allergens,
        exclude_traces=exclude_traces,
        diets=diets,
        max_calories=max_calories,
        max_spice_level=max_spice_level,
        sort=sort,
    )


@router.get("/menu/{dish_id}", response_model=DishResponse)
def get_dish(dish_id: int) -> DishResponse:
    """Return full details for a single dish by ID."""
    dish = menu_service.get_dish_by_id(dish_id)
    if dish is None:
        raise HTTPException(status_code=404, detail=f"Dish with id {dish_id} was not found.")
    return dish


@router.get("/categories", response_model=list[str])
def list_categories() -> list[str]:
    """Return all supported menu categories."""
    return menu_service.get_categories()
