from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def create_test_app():
    return create_app(
        Settings(
            mongodb_uri=None,
            mongodb_database="fidger_test",
        )
    )


def test_health_endpoint():
    with TestClient(create_test_app()) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_readiness_without_database():
    with TestClient(create_test_app()) as client:
        response = client.get("/health/ready")

    assert response.status_code == 503
    assert response.json()["detail"] == "Database is not configured"
