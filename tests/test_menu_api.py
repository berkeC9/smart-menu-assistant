"""Integration tests for the FastAPI menu, allergen, category, and health endpoints."""

import pytest
from fastapi.testclient import TestClient

from src.backend.main import app
from src.backend.services import menu_service

EXPECTED_ALLERGENS = {"peanut", "tree_nut", "dairy", "gluten", "egg", "soy", "seafood", "sesame"}
EXPECTED_CATEGORIES = ["starter", "soup", "salad", "main", "side", "dessert", "beverage"]


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(scope="module")
def seed_count():
    return len(menu_service.get_all_dishes())


def _ids(response):
    return [dish["id"] for dish in response.json()]


# ---------------------------------------------------------------------------
# /api/health
# ---------------------------------------------------------------------------


def test_health_check(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "Smart Menu Assistant API"
    assert {"version", "environment"} <= body.keys()


# ---------------------------------------------------------------------------
# /api/allergens
# ---------------------------------------------------------------------------


def test_list_allergens(client):
    response = client.get("/api/allergens")
    assert response.status_code == 200
    body = response.json()
    assert body["count"] == len(EXPECTED_ALLERGENS)
    assert {item["code"] for item in body["items"]} == EXPECTED_ALLERGENS
    for item in body["items"]:
        assert {"code", "name", "description", "keywords"} <= item.keys()


@pytest.mark.parametrize("code", ["peanut", "PEANUT", "tree_nut"])
def test_get_allergen_detail(client, code):
    response = client.get(f"/api/allergens/{code}")
    assert response.status_code == 200
    assert response.json()["code"] == code.lower()


def test_unknown_allergen_returns_404(client):
    response = client.get("/api/allergens/chocolate")
    assert response.status_code == 404
    assert "chocolate" in response.json()["detail"]


# ---------------------------------------------------------------------------
# /api/categories
# ---------------------------------------------------------------------------


def test_list_categories(client):
    response = client.get("/api/categories")
    assert response.status_code == 200
    assert response.json() == EXPECTED_CATEGORIES


# ---------------------------------------------------------------------------
# /api/menu
# ---------------------------------------------------------------------------


def test_menu_returns_all_available_dishes(client, seed_count):
    response = client.get("/api/menu")
    assert response.status_code == 200
    body = response.json()
    assert len(body) == seed_count
    required_fields = {
        "id", "name", "category", "price", "ingredients", "allergens",
        "may_contain_traces", "spice_level", "nutrition_facts", "is_available",
    }
    for dish in body:
        assert required_fields <= dish.keys()
        assert dish["is_available"] is True


def test_menu_excludes_allergen_and_traces_by_default(client):
    response = client.get("/api/menu", params={"exclude_allergens": "peanut"})
    assert response.status_code == 200
    for dish in response.json():
        assert "peanut" not in dish["allergens"]
        assert "peanut" not in dish["may_contain_traces"]
    assert not {4, 8, 11, 12, 13, 17} & set(_ids(response))


def test_menu_keeps_trace_dishes_when_traces_allowed(client):
    response = client.get("/api/menu", params={"exclude_allergens": "peanut", "exclude_traces": "false"})
    assert response.status_code == 200
    ids = set(_ids(response))
    assert {4, 11, 12, 17} <= ids
    assert not {8, 13} & ids


@pytest.mark.parametrize(
    "params",
    [
        {"exclude_allergens": "dairy,gluten"},
        [("exclude_allergens", "dairy"), ("exclude_allergens", "gluten")],
    ],
    ids=["comma-separated", "repeated-params"],
)
def test_menu_accepts_multiple_allergens(client, params):
    response = client.get("/api/menu", params=params)
    assert response.status_code == 200
    body = response.json()
    assert body
    for dish in body:
        blocked = set(dish["allergens"]) | set(dish["may_contain_traces"])
        assert not blocked & {"dairy", "gluten"}


def test_menu_diet_filter(client):
    response = client.get("/api/menu", params={"diets": "vegan,gluten_free"})
    assert response.status_code == 200
    body = response.json()
    assert body
    for dish in body:
        assert dish["is_vegan"] and dish["is_gluten_free"]


def test_menu_max_calories(client):
    response = client.get("/api/menu", params={"max_calories": 300})
    assert response.status_code == 200
    body = response.json()
    assert body
    assert all(dish["nutrition_facts"]["calories"] <= 300 for dish in body)


@pytest.mark.parametrize("bad_value", [0, -100, "abc"])
def test_menu_rejects_invalid_max_calories(client, bad_value):
    response = client.get("/api/menu", params={"max_calories": bad_value})
    assert response.status_code == 422


@pytest.mark.parametrize("level", ["mild", "1"])
def test_menu_max_spice_level(client, level):
    response = client.get("/api/menu", params={"max_spice_level": level})
    assert response.status_code == 200
    body = response.json()
    assert body
    assert all(dish["spice_level"] in {"none", "mild"} for dish in body)


@pytest.mark.parametrize("category", ["main", "mains", "MAINS"])
def test_menu_category_filter_accepts_aliases(client, category):
    response = client.get("/api/menu", params={"category": category})
    assert response.status_code == 200
    body = response.json()
    assert body
    assert all(dish["category"] == "main" for dish in body)


def test_menu_category_all_returns_everything(client, seed_count):
    response = client.get("/api/menu", params={"category": "all"})
    assert len(response.json()) == seed_count


def test_menu_search(client):
    response = client.get("/api/menu", params={"search": "SALMON"})
    assert response.status_code == 200
    assert _ids(response) == [9]


@pytest.mark.parametrize(
    ("sort", "key", "reverse"),
    [
        ("price-asc", lambda d: d["price"], False),
        ("price-desc", lambda d: d["price"], True),
        ("calorie-asc", lambda d: d["nutrition_facts"]["calories"], False),
        ("calorie-desc", lambda d: d["nutrition_facts"]["calories"], True),
        ("protein-desc", lambda d: d["nutrition_facts"]["protein_g"], True),
        ("carbs-asc", lambda d: d["nutrition_facts"]["carbs_g"], False),
        ("fat-asc", lambda d: d["nutrition_facts"]["fat_g"], False),
        ("spice-desc", lambda d: {"none": 0, "mild": 1, "medium": 2, "hot": 3}[d["spice_level"]], True),
        ("name-asc", lambda d: d["name"].lower(), False),
        ("name-desc", lambda d: d["name"].lower(), True),
    ],
)
def test_menu_sorting(client, sort, key, reverse):
    response = client.get("/api/menu", params={"sort": sort})
    assert response.status_code == 200
    values = [key(dish) for dish in response.json()]
    assert values == sorted(values, reverse=reverse)


def test_menu_combined_filters(client):
    response = client.get(
        "/api/menu",
        params={
            "category": "main",
            "exclude_allergens": "peanut",
            "max_spice_level": "mild",
            "sort": "calorie-asc",
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body
    for dish in body:
        assert dish["category"] == "main"
        assert "peanut" not in dish["allergens"] + dish["may_contain_traces"]
        assert dish["spice_level"] in {"none", "mild"}
    calories = [dish["nutrition_facts"]["calories"] for dish in body]
    assert calories == sorted(calories)


def test_menu_unknown_filters_return_empty_list(client):
    response = client.get("/api/menu", params={"search": "pizza-that-does-not-exist"})
    assert response.status_code == 200
    assert response.json() == []


# ---------------------------------------------------------------------------
# /api/menu/{id}
# ---------------------------------------------------------------------------


def test_get_dish_by_id(client):
    response = client.get("/api/menu/9")
    assert response.status_code == 200
    dish = response.json()
    assert dish["id"] == 9
    assert dish["name"] == "Herb-Crusted Grilled Salmon"
    assert dish["allergens"] == ["seafood"]


def test_get_missing_dish_returns_404(client):
    response = client.get("/api/menu/9999")
    assert response.status_code == 404
    assert "9999" in response.json()["detail"]


def test_get_dish_with_invalid_id_returns_422(client):
    response = client.get("/api/menu/not-a-number")
    assert response.status_code == 422
