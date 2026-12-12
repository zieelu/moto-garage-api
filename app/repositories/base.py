"""Abstrakcja repozytorium — kontrakt, na którym opiera się Dependency Injection.

Repozytorium to warstwa odpowiedzialna wyłącznie za zapis i odczyt danych.
Serwis nie wie, czy dane leżą w pamięci, w SQLite czy w PostgreSQL — zna tylko
ten interfejs. Dzięki temu konkretną implementację można wstrzyknąć z zewnątrz
i podmienić bez zmiany kodu serwisu (np. w testach).
"""

from __future__ import annotations

from abc import ABC, abstractmethod

from app.models import Category, Motorcycle, MotorcycleCreate


class MotorcycleRepository(ABC):
    """Interfejs (klasa abstrakcyjna) repozytorium motocykli.

    Każda implementacja musi dostarczyć wszystkie metody oznaczone
    ``@abstractmethod`` — inaczej Python nie pozwoli utworzyć jej obiektu.
    """

    @abstractmethod
    def find_all(self, brand: str | None = None, category: Category | None = None) -> list[Motorcycle]:
        """Zwraca motocykle posortowane po id, opcjonalnie przefiltrowane.

        Args:
            brand: marka (porównanie bez rozróżniania wielkości liter).
            category: kategoria.
        """

    @abstractmethod
    def get(self, motorcycle_id: int) -> Motorcycle | None:
        """Zwraca motocykl o podanym id albo ``None``, gdy go nie ma."""

    @abstractmethod
    def add(self, data: MotorcycleCreate) -> Motorcycle:
        """Zapisuje nowy motocykl, nadaje mu id i zwraca zapisany obiekt."""

    @abstractmethod
    def update(self, motorcycle_id: int, data: MotorcycleCreate) -> Motorcycle | None:
        """Nadpisuje dane motocykla; zwraca nowy stan albo ``None``, gdy go nie ma."""

    @abstractmethod
    def delete(self, motorcycle_id: int) -> bool:
        """Usuwa motocykl; zwraca ``True``, jeśli coś usunięto."""
