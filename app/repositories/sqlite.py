"""Repozytorium zapisujące dane w bazie SQLite (moduł ``sqlite3`` z biblioteki standardowej).

Dane przetrwają restart aplikacji — leżą w pliku wskazanym w ``DB_PATH``.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager

from app.models import Category, Motorcycle, MotorcycleCreate
from app.repositories.base import MotorcycleRepository

# Schemat tabeli. Ograniczenia CHECK dublują walidację Pydantic — baza broni się
# sama, nawet gdyby ktoś zapisał dane z pominięciem API.
_SCHEMA = """
CREATE TABLE IF NOT EXISTS motorcycles (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    brand       TEXT    NOT NULL,
    model       TEXT    NOT NULL,
    year        INTEGER NOT NULL CHECK (year >= 1885),
    engine_cc   INTEGER NOT NULL CHECK (engine_cc BETWEEN 50 AND 3000),
    mileage_km  INTEGER NOT NULL DEFAULT 0 CHECK (mileage_km >= 0),
    category    TEXT    NOT NULL
)
"""

_COLUMNS = "id, brand, model, year, engine_cc, mileage_km, category"


class SqliteMotorcycleRepository(MotorcycleRepository):
    """Implementacja ``MotorcycleRepository`` na SQLite.

    Każda operacja otwiera własne, krótkie połączenie. To najprostszy bezpieczny
    sposób przy wielu wątkach: obiekt ``sqlite3.Connection`` domyślnie nie może być
    współdzielony między wątkami, a otwarcie pliku SQLite jest bardzo tanie.
    Wszystkie zapytania są parametryzowane (``?``), co chroni przed SQL injection.
    """

    def __init__(self, db_path: str) -> None:
        """Zapamiętuje ścieżkę bazy i tworzy tabelę, jeśli jeszcze nie istnieje.

        Args:
            db_path: ścieżka pliku bazy danych.
        """
        self._db_path = db_path
        with self._connect() as conn:
            conn.execute(_SCHEMA)

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        """Otwiera połączenie, zatwierdza transakcję przy sukcesie, wycofuje przy błędzie
        i zawsze zamyka połączenie."""
        conn = sqlite3.connect(self._db_path)
        conn.row_factory = sqlite3.Row  # wiersze dostępne po nazwie kolumny
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    @staticmethod
    def _to_model(row: sqlite3.Row) -> Motorcycle:
        """Zamienia wiersz z bazy na model Pydantic."""
        return Motorcycle(**dict(row))

    def find_all(self, brand: str | None = None, category: Category | None = None) -> list[Motorcycle]:
        """Zwraca motocykle posortowane po id; filtry budowane z parametrami, bez sklejania SQL."""
        conditions: list[str] = []
        params: list[str] = []
        if brand:
            conditions.append("LOWER(brand) = LOWER(?)")
            params.append(brand.strip())
        if category:
            conditions.append("category = ?")
            params.append(category.value)
        where = f" WHERE {' AND '.join(conditions)}" if conditions else ""
        with self._connect() as conn:
            rows = conn.execute(
                f"SELECT {_COLUMNS} FROM motorcycles{where} ORDER BY id", params
            ).fetchall()
        return [self._to_model(row) for row in rows]

    def get(self, motorcycle_id: int) -> Motorcycle | None:
        """Zwraca motocykl o podanym id albo ``None``."""
        with self._connect() as conn:
            row = conn.execute(
                f"SELECT {_COLUMNS} FROM motorcycles WHERE id = ?", (motorcycle_id,)
            ).fetchone()
        return self._to_model(row) if row else None

    def add(self, data: MotorcycleCreate) -> Motorcycle:
        """Wstawia wiersz; id nadaje baza (AUTOINCREMENT)."""
        with self._connect() as conn:
            cursor = conn.execute(
                "INSERT INTO motorcycles (brand, model, year, engine_cc, mileage_km, category) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (data.brand, data.model, data.year, data.engine_cc, data.mileage_km, data.category.value),
            )
            new_id = cursor.lastrowid
        return Motorcycle(id=new_id, **data.model_dump())

    def update(self, motorcycle_id: int, data: MotorcycleCreate) -> Motorcycle | None:
        """Nadpisuje wiersz; ``None`` gdy nie było wiersza o tym id."""
        with self._connect() as conn:
            cursor = conn.execute(
                "UPDATE motorcycles SET brand = ?, model = ?, year = ?, engine_cc = ?, "
                "mileage_km = ?, category = ? WHERE id = ?",
                (
                    data.brand,
                    data.model,
                    data.year,
                    data.engine_cc,
                    data.mileage_km,
                    data.category.value,
                    motorcycle_id,
                ),
            )
            if cursor.rowcount == 0:
                return None
        return Motorcycle(id=motorcycle_id, **data.model_dump())

    def delete(self, motorcycle_id: int) -> bool:
        """Usuwa wiersz; ``True`` jeśli został usunięty."""
        with self._connect() as conn:
            cursor = conn.execute("DELETE FROM motorcycles WHERE id = ?", (motorcycle_id,))
            return cursor.rowcount > 0
