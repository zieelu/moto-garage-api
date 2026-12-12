"""Endpointy techniczne: stan aplikacji, informacje o wzorcach, dziennik zdarzeń."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from app import __version__
from app.core.audit_log import AuditLog
from app.core.config import AppConfig
from app.dependencies import get_audit_log, get_config

router = APIRouter(tags=["System"])


@router.get("/health", summary="Czy aplikacja działa")
def health() -> dict[str, str]:
    """Prosty test życia (health check) — używany np. przez Dockera lub load balancer."""
    return {"status": "ok"}


@router.get("/api/info", summary="Informacje o aplikacji i singletonach")
def info(
    config: AppConfig = Depends(get_config),
    audit_log: AuditLog = Depends(get_audit_log),
) -> dict[str, object]:
    """Zwraca konfigurację oraz identyfikatory obiektów singletonów.

    ``id()`` w Pythonie zwraca unikalny identyfikator obiektu w pamięci. Kilkukrotne
    wywołanie tego endpointu zwraca te same wartości — to dowód, że ``AppConfig``
    i ``AuditLog`` istnieją w jednym egzemplarzu przez cały czas działania aplikacji.
    """
    return {
        "app_name": config.app_name,
        "version": __version__,
        "storage": config.storage,
        "singletons": {
            "AppConfig": {"object_id": id(config), "same_as_new_call": config is AppConfig()},
            "AuditLog": {"object_id": id(audit_log), "same_as_new_call": audit_log is AuditLog()},
        },
    }


@router.get("/api/audit", summary="Dziennik zdarzeń")
def audit(
    limit: int = Query(50, ge=1, le=500, description="Ile ostatnich wpisów zwrócić"),
    audit_log: AuditLog = Depends(get_audit_log),
) -> list[dict[str, str]]:
    """Zwraca ostatnie operacje zmieniające dane, od najnowszej."""
    return audit_log.entries(limit=limit)
