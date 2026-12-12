"""Wspólne przygotowanie testów (fixture'y pytest)."""

from __future__ import annotations

import os

# Ustawiane PRZED importem aplikacji: app/main.py tworzy aplikację już przy imporcie,
# a testy nie powinny zakładać pliku bazy w katalogu projektu.
os.environ.setdefault("STORAGE", "memory")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.core.singleton import SingletonMeta  # noqa: E402
from app.main import create_app  # noqa: E402

SAMPLE = {
    "brand": "Yamaha",
    "model": "MT-07",
    "year": 2021,
    "engine_cc": 689,
    "mileage_km": 12500,
    "category": "naked",
}


@pytest.fixture(autouse=True)
def reset_singletons(monkeypatch: pytest.MonkeyPatch):
    """Przed i po każdym teście czyści singletony, żeby testy były od siebie niezależne
    (np. dziennik z poprzedniego testu nie wpływał na wynik kolejnego)."""
    monkeypatch.setenv("STORAGE", "memory")
    SingletonMeta.reset()
    yield
    SingletonMeta.reset()


@pytest.fixture
def client() -> TestClient:
    """Klient HTTP do świeżej aplikacji z repozytorium w pamięci."""
    with TestClient(create_app()) as test_client:
        yield test_client
