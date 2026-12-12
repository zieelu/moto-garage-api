"""Testy endpointów HTTP (testy integracyjne przez TestClient)."""

from __future__ import annotations

from datetime import date

from fastapi.testclient import TestClient

from app.dependencies import get_repository
from app.main import create_app
from app.repositories.memory import InMemoryMotorcycleRepository
from tests.conftest import SAMPLE


def test_health(client: TestClient):
    assert client.get("/health").json() == {"status": "ok"}


def test_crud_flow(client: TestClient):
    """Pełny cykl: dodanie → odczyt → edycja → usunięcie → 404."""
    response = client.post("/api/motorcycles", json=SAMPLE)
    assert response.status_code == 201
    created = response.json()
    assert response.headers["Location"] == f"/api/motorcycles/{created['id']}"

    assert client.get(f"/api/motorcycles/{created['id']}").json() == created

    response = client.put(f"/api/motorcycles/{created['id']}", json={**SAMPLE, "mileage_km": 15000})
    assert response.status_code == 200
    assert response.json()["mileage_km"] == 15000

    assert client.delete(f"/api/motorcycles/{created['id']}").status_code == 204
    assert client.get(f"/api/motorcycles/{created['id']}").status_code == 404


def test_list_with_filters(client: TestClient):
    client.post("/api/motorcycles", json=SAMPLE)
    client.post("/api/motorcycles", json={**SAMPLE, "brand": "BMW", "model": "R 1250 GS", "category": "adventure"})
    assert len(client.get("/api/motorcycles").json()) == 2
    assert [m["brand"] for m in client.get("/api/motorcycles", params={"brand": "bmw"}).json()] == ["BMW"]
    assert client.get("/api/motorcycles", params={"category": "sport"}).json() == []


def test_stats_endpoint_is_not_treated_as_id(client: TestClient):
    """/stats nie może trafić do /{motorcycle_id} (kolejność deklaracji tras)."""
    response = client.get("/api/motorcycles/stats")
    assert response.status_code == 200
    assert response.json()["total"] == 0


def test_not_found_responses(client: TestClient):
    assert client.get("/api/motorcycles/999").status_code == 404
    assert client.put("/api/motorcycles/999", json=SAMPLE).status_code == 404
    assert client.delete("/api/motorcycles/999").status_code == 404


def test_validation_errors(client: TestClient):
    """Testy negatywne: niepoprawne dane kończą się 422 i niczego nie zapisują."""
    invalid_payloads = [
        {**SAMPLE, "year": 1800},
        {**SAMPLE, "year": date.today().year + 2},
        {**SAMPLE, "engine_cc": 10},
        {**SAMPLE, "mileage_km": -1},
        {**SAMPLE, "category": "traktor"},
        {**SAMPLE, "brand": "   "},
        {key: value for key, value in SAMPLE.items() if key != "model"},
    ]
    for payload in invalid_payloads:
        assert client.post("/api/motorcycles", json=payload).status_code == 422, payload
    assert client.get("/api/motorcycles").json() == []


def test_non_numeric_id_returns_422(client: TestClient):
    assert client.get("/api/motorcycles/abc").status_code == 422


def test_info_shows_same_singletons(client: TestClient):
    """Dwa żądania /api/info pokazują te same identyfikatory obiektów singletonów."""
    first = client.get("/api/info").json()
    second = client.get("/api/info").json()
    assert first["singletons"] == second["singletons"]
    assert first["singletons"]["AuditLog"]["same_as_new_call"] is True
    assert first["storage"] == "memory"


def test_audit_endpoint(client: TestClient):
    client.post("/api/motorcycles", json=SAMPLE)
    entries = client.get("/api/audit").json()
    assert entries[0]["action"] == "CREATE"


def test_dependency_override():
    """DI we FastAPI: podmieniamy repozytorium bez zmiany kodu aplikacji.
    Wstrzyknięte repozytorium ma już jeden motocykl, więc API go zwraca."""
    from app.models import MotorcycleCreate

    prepared = InMemoryMotorcycleRepository()
    prepared.add(MotorcycleCreate(**SAMPLE))

    app = create_app()
    app.dependency_overrides[get_repository] = lambda: prepared
    with TestClient(app) as client:
        assert [m["model"] for m in client.get("/api/motorcycles").json()] == ["MT-07"]
