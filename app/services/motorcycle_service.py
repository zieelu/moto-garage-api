"""Warstwa logiki biznesowej.

Serwis NIE tworzy sam swoich zależności (repozytorium, dziennika) — dostaje je
w konstruktorze. To jest Dependency Injection w najczystszej postaci, tzw.
wstrzykiwanie przez konstruktor (constructor injection).
"""

from __future__ import annotations

from collections import Counter

from app.core.audit_log import AuditLog
from app.models import Category, GarageStats, Motorcycle, MotorcycleCreate
from app.repositories.base import MotorcycleRepository


class MotorcycleNotFoundError(Exception):
    """Brak motocykla o podanym id. Warstwa API zamienia ten wyjątek na HTTP 404."""

    def __init__(self, motorcycle_id: int) -> None:
        """Zapamiętuje id, którego nie znaleziono."""
        super().__init__(f"Motocykl o id={motorcycle_id} nie istnieje")
        self.motorcycle_id = motorcycle_id


class MotorcycleService:
    """Operacje na motocyklach: odczyt, dodawanie, edycja, usuwanie, statystyki.

    Zależności przychodzą z zewnątrz:
        repository: dowolna implementacja ``MotorcycleRepository``
            (SQLite w aplikacji, pamięć RAM w testach),
        audit_log: dziennik zdarzeń (w aplikacji — Singleton ``AuditLog``).

    Serwis zależy od abstrakcji, nie od konkretnej klasy — to zasada odwrócenia
    zależności (Dependency Inversion, litera „D” w SOLID).
    """

    def __init__(self, repository: MotorcycleRepository, audit_log: AuditLog) -> None:
        """Przyjmuje zależności i tylko je zapamiętuje — bez tworzenia czegokolwiek."""
        self._repository = repository
        self._audit_log = audit_log

    def list_motorcycles(
        self, brand: str | None = None, category: Category | None = None
    ) -> list[Motorcycle]:
        """Zwraca listę motocykli z opcjonalnym filtrem marki i kategorii."""
        return self._repository.find_all(brand=brand, category=category)

    def get_motorcycle(self, motorcycle_id: int) -> Motorcycle:
        """Zwraca motocykl albo zgłasza ``MotorcycleNotFoundError``."""
        motorcycle = self._repository.get(motorcycle_id)
        if motorcycle is None:
            raise MotorcycleNotFoundError(motorcycle_id)
        return motorcycle

    def add_motorcycle(self, data: MotorcycleCreate) -> Motorcycle:
        """Dodaje motocykl i zapisuje zdarzenie ``CREATE`` w dzienniku."""
        motorcycle = self._repository.add(data)
        self._audit_log.record("CREATE", f"id={motorcycle.id} {motorcycle.brand} {motorcycle.model}")
        return motorcycle

    def update_motorcycle(self, motorcycle_id: int, data: MotorcycleCreate) -> Motorcycle:
        """Nadpisuje dane motocykla; zapisuje ``UPDATE``. Brak id → ``MotorcycleNotFoundError``."""
        motorcycle = self._repository.update(motorcycle_id, data)
        if motorcycle is None:
            raise MotorcycleNotFoundError(motorcycle_id)
        self._audit_log.record("UPDATE", f"id={motorcycle.id} {motorcycle.brand} {motorcycle.model}")
        return motorcycle

    def delete_motorcycle(self, motorcycle_id: int) -> None:
        """Usuwa motocykl; zapisuje ``DELETE``. Brak id → ``MotorcycleNotFoundError``."""
        if not self._repository.delete(motorcycle_id):
            raise MotorcycleNotFoundError(motorcycle_id)
        self._audit_log.record("DELETE", f"id={motorcycle_id}")

    def get_stats(self) -> GarageStats:
        """Liczy statystyki garażu. Dla pustego garażu średnia pojemność to ``None``,
        żeby nie dzielić przez zero."""
        motorcycles = self._repository.find_all()
        total = len(motorcycles)
        average = round(sum(m.engine_cc for m in motorcycles) / total, 1) if total else None
        by_category = Counter(m.category.value for m in motorcycles)
        return GarageStats(
            total=total,
            average_engine_cc=average,
            total_mileage_km=sum(m.mileage_km for m in motorcycles),
            by_category=dict(sorted(by_category.items())),
        )
