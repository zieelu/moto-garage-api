# MotoGarage API

REST API do ewidencji motocykli napisane w Pythonie (FastAPI). Projekt na zajęcia **„Wykorzystanie wzorców w technologiach internetowych”** — pokazuje dwa wzorce projektowe:

- **Dependency Injection (DI)** — serwis dostaje repozytorium i dziennik zdarzeń z zewnątrz, a FastAPI wstrzykuje zależności do endpointów przez `Depends`.
- **Singleton** — konfiguracja (`AppConfig`) i dziennik zdarzeń (`AuditLog`) istnieją w aplikacji w jednym egzemplarzu (metaklasa `SingletonMeta`, bezpieczna wątkowo).

Autor: Tomasz Zieliński, inż. zaoczne, V sem., gr. 1, specjalność Sieci komputerowe i systemy operacyjne.

Instrukcja do zapoznania się z kodem i do obrony projektu: [docs/INSTRUKCJA.md](docs/INSTRUKCJA.md).

## Funkcje

| Metoda | Ścieżka | Opis | Kody odpowiedzi |
| --- | --- | --- | --- |
| GET | `/api/motorcycles` | Lista motocykli, filtry `?brand=` i `?category=` | 200 |
| GET | `/api/motorcycles/stats` | Statystyki: liczba, średnia pojemność, suma przebiegów, kategorie | 200 |
| GET | `/api/motorcycles/{id}` | Jeden motocykl | 200, 404 |
| POST | `/api/motorcycles` | Dodanie motocykla (nagłówek `Location`) | 201, 422 |
| PUT | `/api/motorcycles/{id}` | Pełna edycja | 200, 404, 422 |
| DELETE | `/api/motorcycles/{id}` | Usunięcie | 204, 404 |
| GET | `/api/info` | Konfiguracja i identyfikatory obiektów singletonów | 200 |
| GET | `/api/audit` | Dziennik ostatnich zmian (`?limit=`) | 200 |
| GET | `/health` | Test życia aplikacji | 200 |

Kategorie: `naked`, `sport`, `touring`, `adventure`, `cruiser`, `enduro`, `scooter`.

Walidacja danych: rok produkcji od 1885 do bieżącego roku + 1, pojemność 50–3000 cm³, przebieg ≥ 0, marka i model niepuste (do 50 znaków). Błędne dane → HTTP 422.

## Uruchomienie

Wymagany Python 3.10 lub nowszy.

```sh
git clone https://github.com/zieelu/moto-garage-api.git
cd moto-garage-api
python -m venv .venv
# Windows (PowerShell): .venv\Scripts\Activate.ps1
# Linux / macOS:        source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Po starcie:

- interaktywna dokumentacja Swagger: <http://127.0.0.1:8000/docs>
- alternatywna dokumentacja ReDoc: <http://127.0.0.1:8000/redoc>

Przykład z wiersza poleceń:

```sh
curl -X POST http://127.0.0.1:8000/api/motorcycles \
  -H "Content-Type: application/json" \
  -d '{"brand":"Yamaha","model":"MT-07","year":2021,"engine_cc":689,"mileage_km":12500,"category":"naked"}'

curl http://127.0.0.1:8000/api/motorcycles?category=naked
```

## Konfiguracja

Ustawienia są czytane raz, przy starcie, ze zmiennych środowiskowych:

| Zmienna | Domyślnie | Znaczenie |
| --- | --- | --- |
| `STORAGE` | `sqlite` | `sqlite` — dane w pliku; `memory` — dane w RAM (znikają po restarcie) |
| `DB_PATH` | `motogarage.db` | Plik bazy SQLite |
| `APP_NAME` | `MotoGarage API` | Nazwa w dokumentacji |
| `AUDIT_LOG_LIMIT` | `200` | Ile ostatnich wpisów trzyma dziennik |

Przykład (PowerShell): `$env:STORAGE="memory"; uvicorn app.main:app`

## Architektura

```
HTTP ──> api/ (endpointy) ──Depends──> services/ (logika) ──> repositories/ (dane)
                                             │                    ├─ InMemory…
                                             └──> AuditLog        └─ Sqlite…
                                                  (Singleton)
AppConfig (Singleton) ──> wybór repozytorium przy starcie (main.py)
```

| Plik | Rola |
| --- | --- |
| `app/main.py` | Punkt startowy (composition root): konfiguracja, repozytorium, routery |
| `app/dependencies.py` | Dostawcy zależności dla `Depends` i fabryka repozytorium |
| `app/core/singleton.py` | Metaklasa `SingletonMeta` — implementacja wzorca Singleton |
| `app/core/config.py` | `AppConfig` — konfiguracja (Singleton) |
| `app/core/audit_log.py` | `AuditLog` — dziennik zdarzeń (Singleton) |
| `app/models.py` | Schematy Pydantic i walidacja |
| `app/repositories/base.py` | Interfejs `MotorcycleRepository` |
| `app/repositories/memory.py` | Repozytorium w pamięci |
| `app/repositories/sqlite.py` | Repozytorium SQLite |
| `app/services/motorcycle_service.py` | `MotorcycleService` — logika biznesowa, zależności przez konstruktor |
| `app/api/motorcycles.py` | Endpointy `/api/motorcycles` |
| `app/api/system.py` | `/health`, `/api/info`, `/api/audit` |
| `tests/` | Testy pytest (jednostkowe, integracyjne, negatywne) |

Każda klasa i funkcja ma opis (docstring) po polsku.

## Testy

```sh
python -m pytest -v
```

40 testów, m.in.:

- Singleton zwraca ten sam obiekt, także przy 50 wątkach jednocześnie;
- regresja zakleszczenia (singleton tworzący inny singleton w konstruktorze);
- te same testy serwisu uruchamiane dla obu repozytoriów (pamięć i SQLite);
- podmiana repozytorium przez `app.dependency_overrides` (DI we FastAPI);
- testy negatywne walidacji (422) i brakujących zasobów (404).

Testy uruchamiają się automatycznie w GitHub Actions przy każdym pushu (`.github/workflows/tests.yml`).

## Ograniczenia

- Brak uwierzytelniania — projekt edukacyjny, nie do wystawiania publicznie.
- Dziennik zdarzeń jest w pamięci: znika po restarcie i jest osobny dla każdego procesu (przy kilku workerach uvicorna każdy ma własny Singleton).
- SQLite wystarcza dla jednej instancji; przy wielu instancjach należałoby dodać repozytorium dla serwera bazodanowego (np. PostgreSQL) — bez zmian w serwisie.
