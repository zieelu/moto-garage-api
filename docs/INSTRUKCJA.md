# Instrukcja: jak działa MotoGarage API i jak o nim opowiedzieć

Ten dokument jest dla Ciebie: żeby zrozumieć kod, uruchomić go, pokazać działanie i odpowiedzieć na pytania prowadzącego.

## 1. Do czego jest to API

MotoGarage API to backend ewidencji motocykli — np. dla małego warsztatu, wypożyczalni albo klubu motocyklowego. Pozwala:

- dodawać, przeglądać, edytować i usuwać motocykle (CRUD),
- filtrować po marce i kategorii,
- liczyć statystyki garażu (liczba, średnia pojemność, suma przebiegów, podział na kategorie),
- przeglądać dziennik zmian (kto/co zmienił — tutaj: jaka operacja i kiedy).

Nie ma interfejsu graficznego. Klientem może być aplikacja webowa, mobilna, Postman, curl albo wbudowany Swagger (`/docs`).

Temat jest celowo prosty. Ocenie podlegają **wzorce DI i Singleton**, a nie złożoność dziedziny.

## 2. Technologie (co i po co)

| Technologia | Do czego |
| --- | --- |
| Python 3.10+ | Język |
| FastAPI | Framework webowy do API; ma **wbudowany mechanizm DI** (`Depends`) i sam generuje dokumentację OpenAPI/Swagger |
| Pydantic | Opis i walidacja danych (np. rok ≥ 1885); błędne dane → automatycznie 422 |
| Uvicorn | Serwer ASGI, który uruchamia aplikację |
| SQLite (`sqlite3`) | Baza w pliku, z biblioteki standardowej — bez instalowania serwera bazy |
| pytest + TestClient | Testy |
| GitHub Actions | Automatyczne testy po każdym pushu |

## 3. Uruchomienie krok po kroku (Windows, PowerShell)

```powershell
git clone https://github.com/zieelu/moto-garage-api.git
cd moto-garage-api
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m pytest -v          # wszystkie testy powinny przejść
uvicorn app.main:app --reload
```

Otwórz <http://127.0.0.1:8000/docs>. Jeżeli PowerShell blokuje aktywację środowiska, jednorazowo: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

`--reload` restartuje serwer po zmianie kodu — wygodne przy pokazie. Plik bazy `motogarage.db` powstanie w katalogu projektu (jest w `.gitignore`).

## 4. Struktura projektu — warstwy

```
app/
├── main.py                  ← start: składa aplikację (composition root)
├── dependencies.py          ← „przepisy” DI: skąd brać repozytorium, serwis, singletony
├── models.py                ← schematy danych i walidacja (Pydantic)
├── core/
│   ├── singleton.py         ← implementacja wzorca Singleton (metaklasa)
│   ├── config.py            ← AppConfig  – Singleton nr 1
│   └── audit_log.py         ← AuditLog   – Singleton nr 2
├── repositories/
│   ├── base.py              ← interfejs (kontrakt) repozytorium
│   ├── memory.py            ← implementacja w RAM
│   └── sqlite.py            ← implementacja w SQLite
├── services/
│   └── motorcycle_service.py ← logika biznesowa; zależności przez konstruktor
└── api/
    ├── motorcycles.py       ← endpointy /api/motorcycles
    └── system.py            ← /health, /api/info, /api/audit
```

Podział na warstwy (każda ma jedną odpowiedzialność):

1. **API (`api/`)** — tylko HTTP: odbiera żądanie, woła serwis, zamienia wyjątki na kody (np. 404).
2. **Serwis (`services/`)** — reguły biznesowe: co się dzieje przy dodaniu, kiedy jest „nie znaleziono”, jak liczyć statystyki, co zapisać w dzienniku.
3. **Repozytorium (`repositories/`)** — tylko zapis i odczyt danych.

## 5. Wzorzec Singleton

### Definicja (do powiedzenia)

> Singleton to wzorzec kreacyjny, który gwarantuje, że klasa ma tylko jeden obiekt, i daje globalny punkt dostępu do niego.

### Gdzie w projekcie

| Klasa | Dlaczego jest singletonem |
| --- | --- |
| `AppConfig` (`app/core/config.py`) | Konfigurację czytamy raz przy starcie; cała aplikacja musi widzieć te same ustawienia |
| `AuditLog` (`app/core/audit_log.py`) | Dziennik musi być wspólny — inaczej każde żądanie pisałoby do własnej, pustej listy |

### Jak to działa (`app/core/singleton.py`)

```python
class SingletonMeta(type):
    _instances = {}
    _lock = threading.RLock()

    def __call__(cls, *args, **kwargs):
        if cls not in cls._instances:            # 1. szybkie sprawdzenie bez blokady
            with cls._lock:                      # 2. blokada – jeden wątek naraz
                if cls not in cls._instances:    # 3. ponowne sprawdzenie
                    cls._instances[cls] = super().__call__(*args, **kwargs)
        return cls._instances[cls]

class AuditLog(metaclass=SingletonMeta):
    ...
```

Wyjaśnienie:

- **Metaklasa** to „klasa klasy”. Gdy piszesz `AuditLog()`, Python woła `SingletonMeta.__call__`. Tam decydujemy: utworzyć nowy obiekt czy oddać istniejący.
- **Słownik `_instances`** pamięta po jednym obiekcie dla każdej klasy-singletona.
- **Blokada** — serwer obsługuje żądania w wielu wątkach. Bez niej dwa wątki mogłyby naraz stwierdzić „obiektu nie ma” i utworzyć dwa obiekty.
- **Double-checked locking** — pierwsze sprawdzenie bez blokady (szybko, gdy obiekt już jest), drugie w blokadzie (pewność).
- **Dlaczego `RLock`, a nie `Lock`** — `AuditLog.__init__` tworzy `AppConfig()`. Ten sam wątek wchodzi do blokady drugi raz. Zwykły `Lock` zakleszczyłby się (deadlock) — to był prawdziwy błąd wykryty podczas pisania, jest na niego test regresji.

### Jak pokazać, że działa

1. Wywołaj kilka razy `GET /api/info` — `object_id` obu singletonów się nie zmienia, a `same_as_new_call` = `true`.
2. Dodaj motocykl, potem `GET /api/audit` — wpis jest widoczny, choć zapisał go inny obiekt serwisu w innym żądaniu. Dziennik jest wspólny.
3. Testy: `tests/test_singleton.py` (m.in. 50 wątków naraz → jeden obiekt).

### Wady Singletona (warto znać — częste pytanie)

- To stan globalny: utrudnia testy (dlatego jest `SingletonMeta.reset()` używane tylko w testach).
- Ukrywa zależności, jeśli klasa sama woła `AuditLog()` w środku.
- Jeden obiekt na **proces** — przy kilku workerach uvicorna każdy ma własny singleton.

**Jak projekt łagodzi te wady:** serwis nie woła `AuditLog()` sam — dostaje go przez DI. Singleton jest tylko w jednym miejscu (`dependencies.py`), a w testach można przekazać dowolny obiekt. To połączenie obu wzorców.

## 6. Wzorzec Dependency Injection

### Definicja (do powiedzenia)

> Dependency Injection polega na tym, że obiekt nie tworzy sam swoich zależności, tylko dostaje je z zewnątrz — najczęściej w konstruktorze. Dzięki temu klasy są luźno powiązane, łatwo je testować i podmieniać implementacje.

Powiązana zasada: **Dependency Inversion** (litera D w SOLID) — zależ od abstrakcji, nie od konkretnej klasy.

### Bez DI vs z DI

```python
# BEZ DI – serwis sam tworzy repozytorium. Na sztywno SQLite, test wymaga bazy.
class MotorcycleService:
    def __init__(self):
        self._repository = SqliteMotorcycleRepository("motogarage.db")

# Z DI (tak jest w projekcie) – serwis dostaje zależności.
class MotorcycleService:
    def __init__(self, repository: MotorcycleRepository, audit_log: AuditLog):
        self._repository = repository
        self._audit_log = audit_log
```

`MotorcycleRepository` to klasa abstrakcyjna (`app/repositories/base.py`). Serwis nie wie, czy dostał wersję SQLite, czy RAM.

### DI występuje w projekcie na trzech poziomach

1. **Wstrzykiwanie przez konstruktor** — `MotorcycleService(repository, audit_log)`.
2. **Kontener DI FastAPI (`Depends`)** — endpoint deklaruje, czego potrzebuje:

   ```python
   @router.get("/{motorcycle_id}")
   def get_motorcycle(motorcycle_id: int,
                      service: MotorcycleService = Depends(get_motorcycle_service)):
       return service.get_motorcycle(motorcycle_id)
   ```

   FastAPI przy każdym żądaniu wywołuje `get_motorcycle_service`, a ta sama ma zależności:

   ```
   endpoint ──Depends──> get_motorcycle_service
                             ├──Depends──> get_repository  → repozytorium z app.state
                             └──Depends──> get_audit_log   → AuditLog() (Singleton)
   ```

3. **Composition root (`app/main.py` + `build_repository`)** — jedyne miejsce, które wie o konkretnych klasach repozytoriów. Zmiana `STORAGE=memory` przełącza całą aplikację na RAM bez zmiany kodu.

### Czas życia obiektów (lifetime) — pytanie „dla zaawansowanych”

| Obiekt | Ile żyje | Dlaczego |
| --- | --- | --- |
| `AppConfig`, `AuditLog` | cały czas działania (Singleton) | wspólny stan |
| repozytorium | cały czas działania (tworzone raz w `create_app`) | wspólne dane (szczególnie RAM) |
| `MotorcycleService` | jedno żądanie | lekki, bez stanu — tworzenie jest tanie |

W ASP.NET Core odpowiadają temu `AddSingleton`, `AddScoped`, `AddTransient`.

### Jak pokazać, że działa

- Uruchom z `STORAGE=memory` i z domyślnym SQLite — ten sam kod, inne repozytorium. Po restarcie w SQLite dane zostają, w RAM znikają.
- `tests/test_service.py` — fixture `repository` z `params=["memory", "sqlite"]`: każdy test serwisu wykonuje się dla obu implementacji.
- `tests/test_api.py::test_dependency_override` — `app.dependency_overrides[get_repository] = ...` podmienia repozytorium w działającej aplikacji. Bez DI byłoby to niemożliwe bez zmiany kodu.

## 7. Droga jednego żądania — opowiedz to na przykładzie

`POST /api/motorcycles` z JSON-em motocykla:

1. Uvicorn odbiera żądanie HTTP i przekazuje je do FastAPI.
2. FastAPI dopasowuje trasę → `create_motorcycle` w `app/api/motorcycles.py`.
3. Pydantic sprawdza JSON według `MotorcycleCreate` (`app/models.py`). Błąd → 422, serwis w ogóle nie jest wołany.
4. FastAPI rozwiązuje `Depends`: pobiera repozytorium z `app.state`, `AuditLog()` (Singleton), tworzy `MotorcycleService`.
5. Endpoint woła `service.add_motorcycle(data)`.
6. Serwis woła `repository.add(data)` → SQLite wykonuje `INSERT` (zapytanie parametryzowane, bez SQL injection) i zwraca id.
7. Serwis zapisuje `CREATE` w dzienniku.
8. Endpoint zwraca **201 Created** z nagłówkiem `Location: /api/motorcycles/1` i JSON-em nowego motocykla.

## 8. Scenariusz pokazu (ok. 5 minut, w Swaggerze `/docs`)

1. `GET /health` → `{"status":"ok"}`.
2. `POST /api/motorcycles` — dodaj 2–3 motocykle, np.:
   ```json
   {"brand":"Yamaha","model":"MT-07","year":2021,"engine_cc":689,"mileage_km":12500,"category":"naked"}
   {"brand":"BMW","model":"R 1250 GS","year":2020,"engine_cc":1254,"mileage_km":40000,"category":"adventure"}
   ```
   Pokaż kod 201 i nagłówek `Location`.
3. `POST` z `"year": 1800` → **422** z opisem błędu (walidacja).
4. `GET /api/motorcycles?category=naked` → filtr.
5. `GET /api/motorcycles/stats` → statystyki.
6. `PUT /api/motorcycles/1` — zmień przebieg. `DELETE /api/motorcycles/2` → 204. Ponowny `GET /api/motorcycles/2` → 404.
7. **Singleton:** `GET /api/info` dwa razy — te same `object_id`. `GET /api/audit` — historia operacji z różnych żądań w jednym dzienniku.
8. **DI:** pokaż `MotorcycleService.__init__` i `dependencies.py`; uruchom `python -m pytest -v` i wskaż testy wykonane dla `memory` i `sqlite`.

## 9. Krótka wypowiedź (ok. 1–2 minuty)

> Zrobiłem REST API w Pythonie na FastAPI do ewidencji motocykli: CRUD, filtrowanie, statystyki i dziennik zmian. Aplikacja ma trzy warstwy: endpointy, serwis z logiką i repozytorium do danych.
>
> Singleton zastosowałem dla konfiguracji i dziennika zdarzeń, bo oba muszą istnieć w jednym egzemplarzu. Zaimplementowałem go metaklasą z blokadą, więc jest bezpieczny przy wielu wątkach serwera. Na endpoincie `/api/info` widać, że identyfikator obiektu się nie zmienia.
>
> Dependency Injection jest na dwóch poziomach. Serwis dostaje repozytorium i dziennik w konstruktorze i zależy od interfejsu repozytorium, nie od konkretnej bazy. FastAPI wstrzykuje serwis do endpointów przez `Depends`. Dzięki temu jednym ustawieniem przełączam SQLite na pamięć RAM, a w testach podmieniam repozytorium bez zmiany kodu. Mam 40 testów, uruchamianych automatycznie w GitHub Actions.

## 10. Pytania, które mogą paść — i odpowiedzi

**Czym różni się Singleton od zmiennej globalnej?**
Zmienną globalną można nadpisać i nie kontroluje ona tworzenia. Singleton kontroluje tworzenie (zawsze ten sam obiekt), może być tworzony leniwie (dopiero przy pierwszym użyciu) i w moim przypadku bezpiecznie wątkowo.

**Dlaczego Singleton, a nie po prostu jeden obiekt w module Pythona?**
Moduł w Pythonie też jest de facto singletonem i to jest częsty idiom. Tu wybrałem jawną implementację wzorca, bo projekt ma go pokazać, i dodałem bezpieczeństwo wątkowe oraz reset do testów.

**Po co blokada w Singletonie?**
Uvicorn wykonuje synchroniczne endpointy FastAPI w puli wątków. Bez blokady dwa wątki mogłyby jednocześnie utworzyć dwa obiekty. Test `test_singleton_is_thread_safe` uruchamia 50 wątków naraz.

**Dlaczego RLock?**
Konstruktor `AuditLog` tworzy `AppConfig`, więc ten sam wątek wchodzi do blokady dwukrotnie. `Lock` by się zakleszczył, `RLock` na to pozwala.

**Jakie są rodzaje DI?**
Przez konstruktor (użyte w serwisie), przez setter/właściwość, przez parametr metody (tak działa `Depends` w endpointach). Konstruktor jest najczęściej polecany, bo obiekt od razu ma komplet zależności.

**Co daje DI w praktyce?**
Testowalność (wstrzykuję atrapę lub RAM zamiast bazy), wymienność implementacji (SQLite → PostgreSQL bez zmiany serwisu), luźne powiązania, czytelne zależności widoczne w konstruktorze.

**Czym jest kontener DI?**
Mechanizm, który sam tworzy obiekty i przekazuje je tam, gdzie są potrzebne, według zarejestrowanych „przepisów”. We FastAPI to system `Depends`; w ASP.NET Core `IServiceCollection`; w Javie Spring.

**Czy repozytorium też jest singletonem?**
Ma jeden egzemplarz na aplikację, ale nie jest wzorcem Singleton — nie wymusza tego samo. O tym, że jest jedno, decyduje composition root (`create_app`). To różnica między „singletonem jako czasem życia w DI” a „wzorcem Singleton”. W testach mogę utworzyć wiele repozytoriów, czego wzorzec by nie pozwolił.

**Dlaczego serwis jest tworzony przy każdym żądaniu?**
Nie ma własnego stanu, więc tworzenie jest tanie, a współdzielone są tylko jego zależności.

**Dlaczego `/stats` jest przed `/{motorcycle_id}`?**
FastAPI dopasowuje trasy w kolejności deklaracji. Gdyby było odwrotnie, `stats` trafiłoby do `/{motorcycle_id}` i skończyło się 422, bo to nie liczba. Jest na to test.

**PUT a PATCH?**
PUT zamienia cały zasób (trzeba wysłać wszystkie pola), PATCH zmienia część. W projekcie jest PUT.

**Jak chronisz się przed SQL injection?**
Wszystkie zapytania są parametryzowane (`?`), wartości nie są doklejane do tekstu SQL.

**Dlaczego 201, 204, 404, 422?**
201 Created — utworzono zasób (plus `Location`). 204 No Content — usunięto, nie ma treści. 404 — brak zasobu. 422 Unprocessable Entity — składnia JSON poprawna, ale dane nie spełniają reguł.

**Czego brakuje do produkcji?**
Uwierzytelniania (np. JWT), trwałego dziennika (baza lub zewnętrzny system logów), bazy serwerowej przy wielu instancjach, migracji schematu (np. Alembic), konteneryzacji (Dockerfile).

## 11. Słowniczek

- **Endpoint** — adres + metoda HTTP obsługiwane przez API, np. `GET /api/motorcycles`.
- **CRUD** — Create, Read, Update, Delete.
- **Repozytorium** — obiekt ukrywający szczegóły zapisu danych.
- **Composition root** — jedno miejsce, gdzie składa się aplikację z zależności (`app/main.py`).
- **Metaklasa** — klasa, której obiektami są klasy; steruje m.in. tworzeniem obiektów.
- **Fixture (pytest)** — przygotowanie danych lub obiektów dla testu.
- **OpenAPI / Swagger** — standard opisu API i generowana z niego strona `/docs`.

## 12. Gdzie czego szukać w kodzie (ściąga)

| Chcę pokazać… | Plik i miejsce |
| --- | --- |
| implementację Singletona | `app/core/singleton.py`, `SingletonMeta.__call__` |
| klasy-singletony | `app/core/config.py`, `app/core/audit_log.py` |
| wstrzykiwanie przez konstruktor | `app/services/motorcycle_service.py`, `MotorcycleService.__init__` |
| `Depends` i łańcuch zależności | `app/dependencies.py`, `app/api/motorcycles.py` |
| interfejs i dwie implementacje | `app/repositories/` |
| wybór implementacji z konfiguracji | `app/dependencies.py`, `build_repository`; `app/main.py` |
| podmianę zależności w teście | `tests/test_api.py`, `test_dependency_override` |
| testy obu repozytoriów | `tests/test_service.py`, fixture `repository` |
