"""Modele danych (schematy Pydantic).

Pydantic sprawdza dane przychodzące w żądaniach. Jeżeli klient wyśle np. rok 1700
albo ujemny przebieg, FastAPI automatycznie odpowie kodem 422 z opisem błędu,
zanim dane dotrą do serwisu.
"""

from __future__ import annotations

from datetime import date
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, field_validator

# Pierwszy motocykl (Daimler Reitwagen) powstał w 1885 roku.
MIN_YEAR = 1885


class Category(str, Enum):
    """Kategoria motocykla. Dziedziczenie po ``str`` sprawia, że w JSON jest zwykły napis."""

    NAKED = "naked"
    SPORT = "sport"
    TOURING = "touring"
    ADVENTURE = "adventure"
    CRUISER = "cruiser"
    ENDURO = "enduro"
    SCOOTER = "scooter"


class MotorcycleBase(BaseModel):
    """Pola wspólne dla tworzenia, edycji i odczytu motocykla."""

    brand: str = Field(..., min_length=1, max_length=50, examples=["Yamaha"], description="Marka")
    model: str = Field(..., min_length=1, max_length=50, examples=["MT-07"], description="Model")
    year: int = Field(..., ge=MIN_YEAR, examples=[2021], description="Rok produkcji")
    engine_cc: int = Field(
        ..., ge=50, le=3000, examples=[689], description="Pojemność silnika w cm³"
    )
    mileage_km: int = Field(0, ge=0, examples=[12500], description="Przebieg w km")
    category: Category = Field(..., examples=[Category.NAKED], description="Kategoria")

    @field_validator("brand", "model")
    @classmethod
    def strip_text(cls, value: str) -> str:
        """Usuwa spacje z początku i końca; odrzuca napis złożony z samych spacji."""
        value = value.strip()
        if not value:
            raise ValueError("pole nie może być puste")
        return value

    @field_validator("year")
    @classmethod
    def year_not_in_future(cls, value: int) -> int:
        """Rok produkcji nie może być późniejszy niż przyszły rok (nowe modele
        wchodzą do sprzedaży z rocznikiem „na zapas”)."""
        max_year = date.today().year + 1
        if value > max_year:
            raise ValueError(f"rok produkcji nie może być większy niż {max_year}")
        return value


class MotorcycleCreate(MotorcycleBase):
    """Dane wysyłane przy dodawaniu motocykla (POST) i pełnej edycji (PUT)."""


class Motorcycle(MotorcycleBase):
    """Motocykl zapisany w systemie — ma już nadany identyfikator."""

    id: int = Field(..., ge=1, description="Identyfikator nadany przez system")

    # Pozwala tworzyć model z obiektów z atrybutami, nie tylko ze słowników.
    model_config = ConfigDict(from_attributes=True)


class GarageStats(BaseModel):
    """Statystyki garażu zwracane przez ``GET /api/motorcycles/stats``."""

    total: int = Field(..., description="Liczba motocykli")
    average_engine_cc: float | None = Field(None, description="Średnia pojemność, brak dla pustego garażu")
    total_mileage_km: int = Field(..., description="Suma przebiegów")
    by_category: dict[str, int] = Field(..., description="Liczba motocykli w każdej kategorii")
