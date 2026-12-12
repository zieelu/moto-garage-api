"""Dziennik zdarzeń (audit log) jako Singleton.

Każda zmiana danych (dodanie, edycja, usunięcie motocykla) jest zapisywana
w dzienniku. Dziennik musi być jeden na całą aplikację — inaczej każde żądanie
zapisywałoby do własnej, pustej listy i nic byśmy nie zobaczyli.
"""

from __future__ import annotations

import logging
import threading
from collections import deque
from dataclasses import asdict, dataclass
from datetime import datetime, timezone

from app.core.config import AppConfig
from app.core.singleton import SingletonMeta

logger = logging.getLogger("motogarage.audit")


@dataclass(frozen=True)
class AuditEntry:
    """Pojedynczy wpis dziennika.

    Attributes:
        timestamp: moment zdarzenia w UTC, format ISO 8601.
        action: rodzaj operacji, np. ``CREATE``, ``UPDATE``, ``DELETE``.
        details: krótki opis czytelny dla człowieka.
    """

    timestamp: str
    action: str
    details: str


class AuditLog(metaclass=SingletonMeta):
    """Wspólny dla całej aplikacji dziennik ostatnich operacji.

    Przechowuje maksymalnie ``AppConfig().audit_log_limit`` wpisów — najstarsze
    są automatycznie usuwane (``deque`` z parametrem ``maxlen``), więc pamięć nie rośnie
    w nieskończoność. Wpisy trafiają też do standardowego loggera Pythona.
    """

    def __init__(self) -> None:
        """Tworzy pusty dziennik. Wywoływane tylko raz dzięki SingletonMeta."""
        self._entries: deque[AuditEntry] = deque(maxlen=AppConfig().audit_log_limit)
        # Osobna blokada chroni listę przed równoczesnym zapisem z wielu wątków.
        self._lock = threading.Lock()

    def record(self, action: str, details: str) -> AuditEntry:
        """Dodaje wpis do dziennika i zwraca go.

        Args:
            action: rodzaj operacji (wielkie litery, np. ``CREATE``).
            details: opis operacji.
        """
        entry = AuditEntry(
            timestamp=datetime.now(timezone.utc).isoformat(timespec="seconds"),
            action=action,
            details=details,
        )
        with self._lock:
            self._entries.append(entry)
        logger.info("%s %s", action, details)
        return entry

    def entries(self, limit: int | None = None) -> list[dict[str, str]]:
        """Zwraca wpisy od najnowszego, jako słowniki gotowe do JSON.

        Args:
            limit: maksymalna liczba wpisów; ``None`` zwraca wszystkie.
        """
        with self._lock:
            items = list(reversed(self._entries))
        if limit is not None:
            items = items[:limit]
        return [asdict(item) for item in items]

    def __len__(self) -> int:
        """Liczba wpisów w dzienniku."""
        with self._lock:
            return len(self._entries)
