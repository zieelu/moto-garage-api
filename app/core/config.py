"""Konfiguracja aplikacji jako Singleton.

Konfiguracja jest dobrym kandydatem na Singleton: odczytujemy ją raz przy starcie
(ze zmiennych środowiskowych), a wszystkie części aplikacji muszą widzieć te same
ustawienia.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field

from app.core.singleton import SingletonMeta

# Dozwolone rodzaje magazynu danych.
STORAGE_MEMORY = "memory"
STORAGE_SQLITE = "sqlite"
ALLOWED_STORAGE = (STORAGE_MEMORY, STORAGE_SQLITE)


@dataclass
class AppConfig(metaclass=SingletonMeta):
    """Ustawienia aplikacji, wczytywane ze zmiennych środowiskowych.

    Zmienne środowiskowe:
        APP_NAME: nazwa aplikacji widoczna w dokumentacji (domyślnie "MotoGarage API").
        STORAGE: ``sqlite`` (domyślnie, dane w pliku) albo ``memory`` (dane w RAM,
            znikają po restarcie).
        DB_PATH: ścieżka pliku bazy SQLite (domyślnie ``motogarage.db``).
        AUDIT_LOG_LIMIT: ile ostatnich zdarzeń trzyma dziennik (domyślnie 200).

    Dzięki ``metaclass=SingletonMeta`` każde ``AppConfig()`` zwraca ten sam obiekt,
    więc zmienne środowiskowe są czytane tylko raz.
    """

    app_name: str = field(default_factory=lambda: os.getenv("APP_NAME", "MotoGarage API"))
    storage: str = field(default_factory=lambda: os.getenv("STORAGE", STORAGE_SQLITE).lower())
    db_path: str = field(default_factory=lambda: os.getenv("DB_PATH", "motogarage.db"))
    audit_log_limit: int = field(
        default_factory=lambda: int(os.getenv("AUDIT_LOG_LIMIT", "200"))
    )

    def __post_init__(self) -> None:
        """Waliduje ustawienia od razu przy starcie, żeby błąd konfiguracji był widoczny
        natychmiast, a nie dopiero przy pierwszym żądaniu."""
        if self.storage not in ALLOWED_STORAGE:
            raise ValueError(
                f"Nieznana wartość STORAGE={self.storage!r}. Dozwolone: {', '.join(ALLOWED_STORAGE)}"
            )
        if self.audit_log_limit < 1:
            raise ValueError("AUDIT_LOG_LIMIT musi być liczbą większą od zera")
