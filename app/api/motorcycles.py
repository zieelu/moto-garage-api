"""Endpointy REST dla zasobu ``/api/motorcycles``.

Endpointy są „cienkie”: odbierają żądanie, wołają serwis i zwracają odpowiedź.
Serwis dostają przez ``Depends`` — nie tworzą go same (Dependency Injection).
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

from app.dependencies import get_motorcycle_service
from app.models import Category, GarageStats, Motorcycle, MotorcycleCreate
from app.services.motorcycle_service import MotorcycleNotFoundError, MotorcycleService

router = APIRouter(prefix="/api/motorcycles", tags=["Motocykle"])

# Opis odpowiedzi 404 pokazywany w dokumentacji Swagger.
_NOT_FOUND = {404: {"description": "Motocykl o podanym id nie istnieje"}}


def _not_found(error: MotorcycleNotFoundError) -> HTTPException:
    """Zamienia wyjątek domenowy na odpowiedź HTTP 404."""
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(error))


@router.get("", response_model=list[Motorcycle], summary="Lista motocykli")
def list_motorcycles(
    brand: str | None = Query(None, max_length=50, description="Filtr po marce, np. Yamaha"),
    category: Category | None = Query(None, description="Filtr po kategorii"),
    service: MotorcycleService = Depends(get_motorcycle_service),
) -> list[Motorcycle]:
    """Zwraca wszystkie motocykle, opcjonalnie przefiltrowane po marce i kategorii."""
    return service.list_motorcycles(brand=brand, category=category)


# Uwaga: /stats musi być zadeklarowane PRZED /{motorcycle_id}. FastAPI dopasowuje
# ścieżki w kolejności deklaracji, a "stats" nie jest liczbą, więc trafiłoby
# do /{motorcycle_id} i skończyło się błędem 422.
@router.get("/stats", response_model=GarageStats, summary="Statystyki garażu")
def get_stats(service: MotorcycleService = Depends(get_motorcycle_service)) -> GarageStats:
    """Zwraca liczbę motocykli, średnią pojemność, sumę przebiegów i podział na kategorie."""
    return service.get_stats()


@router.get("/{motorcycle_id}", response_model=Motorcycle, responses=_NOT_FOUND, summary="Szczegóły motocykla")
def get_motorcycle(
    motorcycle_id: int, service: MotorcycleService = Depends(get_motorcycle_service)
) -> Motorcycle:
    """Zwraca jeden motocykl po id."""
    try:
        return service.get_motorcycle(motorcycle_id)
    except MotorcycleNotFoundError as error:
        raise _not_found(error) from error


@router.post(
    "", response_model=Motorcycle, status_code=status.HTTP_201_CREATED, summary="Dodanie motocykla"
)
def create_motorcycle(
    data: MotorcycleCreate,
    response: Response,
    service: MotorcycleService = Depends(get_motorcycle_service),
) -> Motorcycle:
    """Dodaje motocykl. Zwraca 201 Created i nagłówek ``Location`` z adresem nowego zasobu."""
    motorcycle = service.add_motorcycle(data)
    response.headers["Location"] = f"{router.prefix}/{motorcycle.id}"
    return motorcycle


@router.put("/{motorcycle_id}", response_model=Motorcycle, responses=_NOT_FOUND, summary="Edycja motocykla")
def update_motorcycle(
    motorcycle_id: int,
    data: MotorcycleCreate,
    service: MotorcycleService = Depends(get_motorcycle_service),
) -> Motorcycle:
    """Nadpisuje wszystkie pola motocykla (PUT = pełna zamiana zasobu)."""
    try:
        return service.update_motorcycle(motorcycle_id, data)
    except MotorcycleNotFoundError as error:
        raise _not_found(error) from error


@router.delete(
    "/{motorcycle_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=_NOT_FOUND,
    summary="Usunięcie motocykla",
)
def delete_motorcycle(
    motorcycle_id: int, service: MotorcycleService = Depends(get_motorcycle_service)
) -> Response:
    """Usuwa motocykl. Zwraca 204 No Content (pusta odpowiedź)."""
    try:
        service.delete_motorcycle(motorcycle_id)
    except MotorcycleNotFoundError as error:
        raise _not_found(error) from error
    return Response(status_code=status.HTTP_204_NO_CONTENT)
