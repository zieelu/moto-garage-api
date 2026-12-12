"""Punkt startowy aplikacji (tzw. composition root).

Tutaj — i tylko tutaj — składamy aplikację z elementów: wczytujemy konfigurację,
tworzymy repozytorium i rejestrujemy routery. Reszta kodu dostaje gotowe obiekty
przez Dependency Injection.

Uruchomienie:  uvicorn app.main:app --reload
"""

from __future__ import annotations

import logging

from fastapi import FastAPI

from app import __version__
from app.api import motorcycles, system
from app.core.config import AppConfig
from app.dependencies import build_repository


def create_app() -> FastAPI:
    """Tworzy i konfiguruje obiekt aplikacji FastAPI.

    Funkcja-fabryka (zamiast obiektu tworzonego przy imporcie) ułatwia testy:
    każdy test może zbudować świeżą aplikację z inną konfiguracją.
    """
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    config = AppConfig()  # Singleton — ten sam obiekt zobaczy cała aplikacja

    app = FastAPI(
        title=config.app_name,
        version=__version__,
        description=(
            "Ewidencja motocykli — projekt demonstrujący wzorce **Dependency Injection** "
            "i **Singleton**. Dokumentacja interaktywna: `/docs`."
        ),
    )

    # Jedno repozytorium na całą aplikację, tworzone przy starcie.
    # Endpointy dostają je przez dostawcę get_repository (app/dependencies.py).
    app.state.repository = build_repository(config)

    app.include_router(system.router)
    app.include_router(motorcycles.router)
    return app


# Obiekt, którego szuka uvicorn: `uvicorn app.main:app`.
app = create_app()
