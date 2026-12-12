"""Testy serwisu i repozytoriów — pokazują, co daje Dependency Injection.

Serwis testujemy bez serwera HTTP i bez bazy: wstrzykujemy mu repozytorium
w pamięci. Te same testy kontraktu repozytorium uruchamiamy dla obu implementacji.
"""

from __future__ import annotations

import pytest

from app.core.audit_log import AuditLog
from app.models import Category, MotorcycleCreate
from app.repositories.base import MotorcycleRepository
from app.repositories.memory import InMemoryMotorcycleRepository
from app.repositories.sqlite import SqliteMotorcycleRepository
from app.services.motorcycle_service import MotorcycleNotFoundError, MotorcycleService
from tests.conftest import SAMPLE


@pytest.fixture(params=["memory", "sqlite"])
def repository(request: pytest.FixtureRequest, tmp_path) -> MotorcycleRepository:
    """Każdy test korzystający z tego fixture'a uruchomi się dwa razy:
    raz z repozytorium w pamięci, raz z SQLite w pliku tymczasowym."""
    if request.param == "memory":
        return InMemoryMotorcycleRepository()
    return SqliteMotorcycleRepository(str(tmp_path / "test.db"))


@pytest.fixture
def service(repository: MotorcycleRepository) -> MotorcycleService:
    """Serwis złożony ręcznie — dokładnie to robi kontener DI we FastAPI."""
    return MotorcycleService(repository=repository, audit_log=AuditLog())


def _data(**changes) -> MotorcycleCreate:
    """Przykładowe dane motocykla z możliwością nadpisania pól."""
    return MotorcycleCreate(**{**SAMPLE, **changes})


def test_add_and_get(service: MotorcycleService):
    created = service.add_motorcycle(_data())
    assert created.id == 1
    assert service.get_motorcycle(created.id) == created


def test_ids_are_not_reused_after_delete(service: MotorcycleService):
    """Po usunięciu id nie jest nadawane ponownie (ważne dla linków i dziennika)."""
    first = service.add_motorcycle(_data())
    service.delete_motorcycle(first.id)
    second = service.add_motorcycle(_data())
    assert second.id != first.id


def test_get_missing_raises(service: MotorcycleService):
    with pytest.raises(MotorcycleNotFoundError):
        service.get_motorcycle(999)


def test_update(service: MotorcycleService):
    created = service.add_motorcycle(_data())
    updated = service.update_motorcycle(created.id, _data(mileage_km=20000))
    assert updated.mileage_km == 20000
    assert service.get_motorcycle(created.id).mileage_km == 20000


def test_update_missing_raises(service: MotorcycleService):
    with pytest.raises(MotorcycleNotFoundError):
        service.update_motorcycle(999, _data())


def test_delete_missing_raises(service: MotorcycleService):
    with pytest.raises(MotorcycleNotFoundError):
        service.delete_motorcycle(999)


def test_filters(service: MotorcycleService):
    service.add_motorcycle(_data())
    service.add_motorcycle(_data(brand="Honda", model="Africa Twin", category="adventure", engine_cc=1084))
    assert [m.brand for m in service.list_motorcycles(brand="honda")] == ["Honda"]
    assert [m.model for m in service.list_motorcycles(category=Category.NAKED)] == ["MT-07"]
    assert service.list_motorcycles(brand="Honda", category=Category.NAKED) == []


def test_stats(service: MotorcycleService):
    empty = service.get_stats()
    assert empty.total == 0 and empty.average_engine_cc is None

    service.add_motorcycle(_data(engine_cc=600, mileage_km=1000))
    service.add_motorcycle(_data(engine_cc=1000, mileage_km=500, category="sport"))
    stats = service.get_stats()
    assert stats.total == 2
    assert stats.average_engine_cc == 800.0
    assert stats.total_mileage_km == 1500
    assert stats.by_category == {"naked": 1, "sport": 1}


def test_operations_are_recorded_in_audit_log(service: MotorcycleService):
    created = service.add_motorcycle(_data())
    service.update_motorcycle(created.id, _data())
    service.delete_motorcycle(created.id)
    actions = [entry["action"] for entry in AuditLog().entries()]
    assert actions == ["DELETE", "UPDATE", "CREATE"]


def test_failed_operation_is_not_recorded(service: MotorcycleService):
    """Nieudana operacja (brak id) nie zostawia wpisu w dzienniku."""
    with pytest.raises(MotorcycleNotFoundError):
        service.delete_motorcycle(999)
    assert len(AuditLog()) == 0


def test_service_works_with_fake_repository():
    """Do serwisu można wstrzyknąć dowolny obiekt spełniający kontrakt — tu atrapę,
    która zawsze zwraca brak danych. Bez DI taki test wymagałby prawdziwej bazy."""

    class EmptyRepository(InMemoryMotorcycleRepository):
        def get(self, motorcycle_id: int):
            return None

    service = MotorcycleService(repository=EmptyRepository(), audit_log=AuditLog())
    with pytest.raises(MotorcycleNotFoundError):
        service.get_motorcycle(1)


def test_sqlite_data_survives_new_repository_object(tmp_path):
    """SQLite zachowuje dane między obiektami repozytorium (jak między restartami)."""
    path = str(tmp_path / "persist.db")
    SqliteMotorcycleRepository(path).add(_data())
    assert len(SqliteMotorcycleRepository(path).find_all()) == 1
