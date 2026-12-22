"""Integration and unit tests for POST /api/chat, AI service fallback, and SQLite logs."""

import httpx
import pytest
from fastapi.testclient import TestClient

from src.backend.main import app
from src.backend.models import database
from src.backend.services import ai_service


@pytest.fixture()
def isolated_env(tmp_path, monkeypatch):
    """Point SQLite logging to a temporary file and force deterministic fallback by default."""
    temp_db = tmp_path / "test_chat.db"
    monkeypatch.setattr(database.settings, "database_url", f"sqlite:///{temp_db}")
    monkeypatch.setattr(ai_service.settings, "llm_api_key", "")
    monkeypatch.setattr(ai_service.settings, "llm_provider", "gemini")
    return temp_db


@pytest.fixture()
def client(isolated_env):
    with TestClient(app) as test_client:
        yield test_client


def test_chat_endpoint_returns_expected_schema(client):
    response = client.post(
        "/api/chat",
        json={"message": "Suggest a healthy main course"},
    )
    assert response.status_code == 200
    body = response.json()
    assert set(body.keys()) == {
        "reply",
        "recommended_dishes",
        "exclude_allergens",
        "safe_dish_count",
    }
    assert isinstance(body["reply"], str) and body["reply"].strip()
    assert isinstance(body["recommended_dishes"], list) and len(body["recommended_dishes"]) > 0
    assert body["safe_dish_count"] >= len(body["recommended_dishes"])


def test_chat_excludes_peanut_and_trace_dishes_from_natural_language(client):
    response = client.post(
        "/api/chat",
        json={
            "message": "I have a peanut allergy, what can I eat?",
            "exclude_allergens": [],
            "exclude_traces": True,
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert "peanut" in body["exclude_allergens"]
    assert body["recommended_dishes"]
    for dish in body["recommended_dishes"]:
        assert "peanut" not in dish["allergens"]
        assert "peanut" not in dish["may_contain_traces"]


def test_chat_turkish_prompt_excludes_multiple_allergens_and_respects_calories(client):
    response = client.post(
        "/api/chat",
        json={
            "message": "Benim fıstığa ve süte alerjim var, 500 kalori altı ne önerirsin?",
            "exclude_traces": True,
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert {"peanut", "dairy"} <= set(body["exclude_allergens"])
    assert "güvenli" in body["reply"].lower()
    assert body["recommended_dishes"]
    for dish in body["recommended_dishes"]:
        blocked = set(dish["allergens"]) | set(dish["may_contain_traces"])
        assert not (blocked & {"peanut", "dairy"})
        assert dish["nutrition_facts"]["calories"] <= 500


def test_chat_retains_allergies_from_conversation_history(client):
    response = client.post(
        "/api/chat",
        json={
            "message": "What about desserts?",
            "history": [
                {"role": "user", "content": "I am allergic to peanuts"},
                {"role": "assistant", "content": "I will filter out peanut dishes for you."},
            ],
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert "peanut" in body["exclude_allergens"]
    # The only dessert has a peanut trace warning, so zero safe desserts exist.
    assert body["safe_dish_count"] == 0
    assert body["recommended_dishes"] == []


def test_chat_combines_ui_filters_with_message_constraints(client):
    response = client.post(
        "/api/chat",
        json={
            "message": "Suggest a gluten-free dish",
            "exclude_allergens": ["sesame"],
            "diets": ["vegan"],
            "max_calories": 450,
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert {"sesame", "gluten"} <= set(body["exclude_allergens"])
    for dish in body["recommended_dishes"]:
        assert dish["is_vegan"] is True
        assert dish["is_gluten_free"] is True
        assert dish["nutrition_facts"]["calories"] <= 450
        blocked = set(dish["allergens"]) | set(dish["may_contain_traces"])
        assert not (blocked & {"sesame", "gluten"})


def test_chat_allows_trace_dishes_when_exclude_traces_is_false(client):
    response = client.post(
        "/api/chat",
        json={
            "message": "Any dessert options?",
            "exclude_allergens": ["peanut"],
            "exclude_traces": False,
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["safe_dish_count"] == 1
    assert [d["id"] for d in body["recommended_dishes"]] == [17]
    assert "including trace warnings" not in body["reply"].lower()


@pytest.mark.parametrize(
    "invalid_payload",
    [
        {"message": ""},
        {},
        {"message": "Hello", "max_calories": 0},
        {"message": "Hello", "exclude_allergens": ["unknown_allergen"]},
    ],
)
def test_chat_rejects_invalid_payloads_with_422(client, invalid_payload):
    response = client.post("/api/chat", json=invalid_payload)
    assert response.status_code == 422


def test_chat_strips_unsafe_dish_ids_returned_by_mocked_llm(client, monkeypatch):
    monkeypatch.setattr(ai_service.settings, "llm_api_key", "test-live-api-key")

    async def fake_gemini(system_prompt, message, history):
        # Dish 8 and 13 contain peanuts; dish 1 is peanut-free tomato soup.
        return '{"reply": "Here is a safe soup option.", "recommended_ids": [8, 13, 1]}'

    monkeypatch.setattr(ai_service, "_call_gemini", fake_gemini)

    response = client.post(
        "/api/chat",
        json={
            "message": "I have a peanut allergy, recommend something",
            "exclude_traces": True,
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["reply"] == "Here is a safe soup option."
    assert [dish["id"] for dish in body["recommended_dishes"]] == [1]


def test_chat_falls_back_cleanly_when_external_llm_raises_http_error(client, monkeypatch):
    monkeypatch.setattr(ai_service.settings, "llm_api_key", "test-live-api-key")

    async def failing_gemini(system_prompt, message, history):
        raise httpx.ConnectError("Simulated upstream outage")

    monkeypatch.setattr(ai_service, "_call_gemini", failing_gemini)

    response = client.post(
        "/api/chat",
        json={"message": "I have a dairy allergy, what can I eat?"},
    )
    assert response.status_code == 200
    body = response.json()
    assert "dairy" in body["exclude_allergens"]
    assert len(body["recommended_dishes"]) > 0


def test_chat_persists_interaction_log_to_sqlite(client, isolated_env):
    response = client.post(
        "/api/chat",
        json={
            "message": "Suggest a vegan drink without tree nuts",
            "exclude_allergens": ["peanut"],
            "exclude_traces": True,
        },
    )
    assert response.status_code == 200
    body = response.json()

    logs = database.get_recent_logs(limit=5, db_path=isolated_env)
    assert len(logs) == 1
    entry = logs[0]
    assert entry["user_message"] == "Suggest a vegan drink without tree nuts"
    assert entry["assistant_reply"] == body["reply"]
    assert {"peanut", "tree_nut"} <= set(entry["excluded_allergens"])
    assert entry["exclude_traces"] is True
    assert entry["recommended_dish_ids"] == [d["id"] for d in body["recommended_dishes"]]
    assert entry["safe_dish_count"] == body["safe_dish_count"]


def test_database_get_recent_logs_handles_non_positive_limit(isolated_env):
    database.log_chat_turn(
        user_message="Hello",
        assistant_reply="Hi there",
        excluded_allergens=["gluten"],
        recommended_dish_ids=[1],
        safe_dish_count=10,
        db_path=isolated_env,
    )
    assert database.get_recent_logs(limit=0, db_path=isolated_env) == []
    recent = database.get_recent_logs(limit=10, db_path=isolated_env)
    assert len(recent) == 1
    assert recent[0]["excluded_allergens"] == ["gluten"]
