"""Testy wzorca Singleton."""

from __future__ import annotations

import threading

import pytest

from app.core.audit_log import AuditLog
from app.core.config import AppConfig
from app.core.singleton import SingletonMeta


def test_config_returns_same_instance():
    """Dwa wywołania AppConfig() zwracają ten sam obiekt."""
    assert AppConfig() is AppConfig()


def test_audit_log_is_shared():
    """Wpis dodany przez jedno „AuditLog()” jest widoczny przez drugie."""
    AuditLog().record("TEST", "wpis")
    assert len(AuditLog()) == 1


def test_different_classes_have_separate_instances():
    """Każda klasa ma własny jedyny obiekt — singletony różnych klas się nie mieszają."""
    assert AppConfig() is not AuditLog()


def test_singleton_is_thread_safe():
    """50 wątków tworzy obiekt jednocześnie — wszystkie dostają ten sam."""

    class Counter(metaclass=SingletonMeta):
        pass

    results: list[int] = []
    barrier = threading.Barrier(50)

    def worker() -> None:
        barrier.wait()  # start wszystkich wątków w tej samej chwili
        results.append(id(Counter()))

    threads = [threading.Thread(target=worker) for _ in range(50)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert len(set(results)) == 1


def test_singleton_can_create_other_singleton_in_init():
    """Regresja: AuditLog w __init__ tworzy AppConfig. Przy zwykłym Lock był deadlock;
    test uruchomiony w osobnym wątku z limitem czasu wykrywa zawieszenie."""
    SingletonMeta.reset()
    done = threading.Event()
    thread = threading.Thread(target=lambda: (AuditLog(), done.set()), daemon=True)
    thread.start()
    assert done.wait(timeout=5), "tworzenie AuditLog zawiesiło się (deadlock)"


def test_config_reads_environment_once(monkeypatch: pytest.MonkeyPatch):
    """Zmiana zmiennej środowiskowej po utworzeniu konfiguracji nie zmienia jej —
    konfiguracja jest odczytywana raz."""
    monkeypatch.setenv("APP_NAME", "Pierwsza")
    first = AppConfig()
    monkeypatch.setenv("APP_NAME", "Druga")
    assert AppConfig().app_name == "Pierwsza"
    assert first is AppConfig()


def test_invalid_storage_is_rejected(monkeypatch: pytest.MonkeyPatch):
    """Błędna wartość STORAGE zatrzymuje start z czytelnym komunikatem."""
    monkeypatch.setenv("STORAGE", "mongodb")
    with pytest.raises(ValueError, match="STORAGE"):
        AppConfig()


def test_audit_log_respects_limit(monkeypatch: pytest.MonkeyPatch):
    """Dziennik trzyma tylko AUDIT_LOG_LIMIT ostatnich wpisów, od najnowszego."""
    monkeypatch.setenv("AUDIT_LOG_LIMIT", "3")
    log = AuditLog()
    for number in range(5):
        log.record("TEST", str(number))
    assert [entry["details"] for entry in log.entries()] == ["4", "3", "2"]
