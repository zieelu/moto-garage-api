"""Dostawcy zależności (providers) dla mechanizmu Dependency Injection we FastAPI.

FastAPI ma wbudowany kontener DI: funkcja endpointu deklaruje parametr
``service: MotorcycleService = Depends(get_motorcycle_service)``, a framework
przy każdym żądaniu sam wywołuje ``get_motorcycle_service`` i przekazuje wynik.
Endpoint nie wie, skąd bierze się serwis ani z czego się składa.

Łańcuch zależności przy każdym żądaniu:

    endpoint ──Depends──> get_motorcycle_service
                              ├──Depends──> get_repository  (jeden obiekt z app.state)
                              └──Depends──> get_audit_log   (Singleton AuditLog)

W testach dowolny dostawca może zostać podmieniony przez
``app.dependency_overrides[get_repository] = ...`` — bez zmiany kodu aplikacji.
"""

from __future__ import annotations

from fastapi import Depends, Request

from app.core.audit_log import AuditLog
from app.core.config import STORAGE_MEMORY, AppConfig
from app.repositories.base import MotorcycleRepository
from app.repositories.memory import InMemoryMotorcycleRepository
from app.repositories.sqlite import SqliteMotorcycleRepository
from app.services.motorcycle_service import MotorcycleService


def build_repository(config: AppConfig) -> MotorcycleRepository:
    """Fabryka repozytorium: wybiera implementację na podstawie konfiguracji.

    To jedyne miejsce w kodzie, które wie o istnieniu konkretnych klas repozytoriów.
    Wywoływana raz, przy starcie aplikacji (w ``create_app``).
    """
    if config.storage == STORAGE_MEMORY:
        return InMemoryMotorcycleRepository()
    return SqliteMotorcycleRepository(config.db_path)


def get_repository(request: Request) -> MotorcycleRepository:
    """Zwraca repozytorium utworzone przy starcie i zapisane w ``app.state``.

    Repozytorium musi być wspólne dla wszystkich żądań (inaczej repozytorium
    w pamięci byłoby puste przy każdym żądaniu), dlatego nie tworzymy go tutaj.
    """
    return request.app.state.repository


def get_audit_log() -> AuditLog:
    """Zwraca dziennik zdarzeń. ``AuditLog()`` to Singleton — zawsze ten sam obiekt."""
    return AuditLog()


def get_config() -> AppConfig:
    """Zwraca konfigurację. ``AppConfig()`` to Singleton — zawsze ten sam obiekt."""
    return AppConfig()


def get_motorcycle_service(
    repository: MotorcycleRepository = Depends(get_repository),
    audit_log: AuditLog = Depends(get_audit_log),
) -> MotorcycleService:
    """Składa serwis z zależności. Serwis jest lekki, więc powstaje na każde żądanie,
    a współdzielone są tylko jego składniki (repozytorium i dziennik)."""
    return MotorcycleService(repository=repository, audit_log=audit_log)
