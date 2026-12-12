"""Repozytorium trzymające dane w pamięci RAM.

Przydatne w testach i do szybkiej prezentacji: nie wymaga pliku bazy,
ale dane znikają po zatrzymaniu aplikacji.
"""

from __future__ import annotations

import threading

from app.models import Category, Motorcycle, MotorcycleCreate
from app.repositories.base import MotorcycleRepository


class InMemoryMotorcycleRepository(MotorcycleRepository):
    """Implementacja ``MotorcycleRepository`` oparta na słowniku ``id -> Motorcycle``."""

    def __init__(self) -> None:
        """Tworzy puste repozytorium; numeracja id zaczyna się od 1."""
        self._items: dict[int, Motorcycle] = {}
        self._next_id = 1
        # Żądania HTTP są obsługiwane w wielu wątkach — blokada chroni słownik
        # i licznik id przed jednoczesną modyfikacją.
        self._lock = threading.Lock()

    def find_all(self, brand: str | None = None, category: Category | None = None) -> list[Motorcycle]:
        """Zwraca motocykle posortowane po id, z opcjonalnym filtrem marki i kategorii."""
        with self._lock:
            items = sorted(self._items.values(), key=lambda m: m.id)
        if brand:
            items = [m for m in items if m.brand.lower() == brand.strip().lower()]
        if category:
            items = [m for m in items if m.category == category]
        return items

    def get(self, motorcycle_id: int) -> Motorcycle | None:
        """Zwraca motocykl o podanym id albo ``None``."""
        with self._lock:
            return self._items.get(motorcycle_id)

    def add(self, data: MotorcycleCreate) -> Motorcycle:
        """Nadaje kolejne id, zapisuje motocykl i zwraca go."""
        with self._lock:
            motorcycle = Motorcycle(id=self._next_id, **data.model_dump())
            self._items[motorcycle.id] = motorcycle
            self._next_id += 1
        return motorcycle

    def update(self, motorcycle_id: int, data: MotorcycleCreate) -> Motorcycle | None:
        """Nadpisuje wszystkie pola motocykla, zachowując jego id."""
        with self._lock:
            if motorcycle_id not in self._items:
                return None
            motorcycle = Motorcycle(id=motorcycle_id, **data.model_dump())
            self._items[motorcycle_id] = motorcycle
        return motorcycle

    def delete(self, motorcycle_id: int) -> bool:
        """Usuwa motocykl; ``True`` jeśli istniał."""
        with self._lock:
            return self._items.pop(motorcycle_id, None) is not None
