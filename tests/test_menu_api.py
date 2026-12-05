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
