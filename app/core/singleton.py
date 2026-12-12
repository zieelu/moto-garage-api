"""Wzorzec projektowy Singleton.

Singleton gwarantuje, że dana klasa ma w całej aplikacji tylko JEDEN obiekt
i daje do niego globalny punkt dostępu. Każde wywołanie ``Klasa()`` zwraca
ten sam obiekt zamiast tworzyć nowy.

Implementacja opiera się na metaklasie. Metaklasa to „klasa klasy” — steruje
tym, co się dzieje, gdy wywołujemy ``Klasa()``. Dzięki temu logika Singletona
jest w jednym miejscu, a klasy, które mają być singletonami, deklarują tylko
``metaclass=SingletonMeta``.
"""

from __future__ import annotations

import threading
from typing import Any, ClassVar


class SingletonMeta(type):
    """Metaklasa tworząca singletony, bezpieczna wątkowo.

    Przechowuje słownik ``klasa -> jedyny obiekt``. Przy pierwszym wywołaniu
    ``Klasa()`` tworzy obiekt i zapamiętuje go, przy kolejnych zwraca zapamiętany.

    Blokada jest potrzebna, bo serwer (uvicorn + FastAPI) obsługuje żądania
    w wielu wątkach. Bez niej dwa wątki mogłyby jednocześnie sprawdzić, że obiektu
    jeszcze nie ma, i utworzyć dwa różne obiekty.

    Użyto ``RLock`` (blokady wielokrotnego wejścia), a nie zwykłego ``Lock``:
    konstruktor jednego singletonu może tworzyć inny singleton (``AuditLog``
    w ``__init__`` czyta ``AppConfig()``). Ten sam wątek wchodzi wtedy do blokady
    drugi raz — zwykły ``Lock`` zablokowałby się sam na sobie (deadlock).
    """

    # Wspólny słownik dla wszystkich klas używających tej metaklasy.
    _instances: ClassVar[dict[type, Any]] = {}
    _lock: ClassVar[threading.RLock] = threading.RLock()

    def __call__(cls, *args: Any, **kwargs: Any) -> Any:
        """Zwraca jedyny obiekt klasy ``cls``; tworzy go tylko za pierwszym razem.

        Zastosowano tzw. double-checked locking: pierwsze sprawdzenie bez blokady
        (szybka ścieżka, gdy obiekt już istnieje), drugie wewnątrz blokady
        (pewność, że inny wątek nie utworzył obiektu w międzyczasie).
        """
        if cls not in cls._instances:
            with cls._lock:
                if cls not in cls._instances:
                    cls._instances[cls] = super().__call__(*args, **kwargs)
        return cls._instances[cls]

    @classmethod
    def reset(mcs, target: type | None = None) -> None:
        """Usuwa zapamiętane obiekty — WYŁĄCZNIE na potrzeby testów.

        Args:
            target: klasa, której obiekt należy zapomnieć; ``None`` czyści wszystkie.

        W działającej aplikacji nie wywołujemy tej metody — inaczej Singleton
        przestałby gwarantować jeden obiekt.
        """
        with mcs._lock:
            if target is None:
                mcs._instances.clear()
            else:
                mcs._instances.pop(target, None)
