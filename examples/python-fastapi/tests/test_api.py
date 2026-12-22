import pytest
from fastapi.testclient import TestClient

from app.main import app, reset_store


@pytest.fixture
def client() -> TestClient:
    reset_store()
    return TestClient(app)


def test_health(client: TestClient) -> None:
    assert client.get("/health").json() == {"status": "ok"}


def test_create_and_get_campaign(client: TestClient) -> None:
    created = client.post("/api/campaigns", json={"name": "Spring sale", "budget": 1500})
    assert created.status_code == 201
    campaign_id = created.json()["id"]
    fetched = client.get(f"/api/campaigns/{campaign_id}")
    assert fetched.json()["name"] == "Spring sale"
    assert len(client.get("/api/campaigns").json()) == 1


def test_missing_campaign_returns_404(client: TestClient) -> None:
    assert client.get("/api/campaigns/999").status_code == 404


def test_validation_rejects_negative_budget(client: TestClient) -> None:
    assert client.post("/api/campaigns", json={"name": "x", "budget": -1}).status_code == 422
