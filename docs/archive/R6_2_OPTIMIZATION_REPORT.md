# CaseLab 3D — R6.2 Snapshot, Clone & Fingerprint Optimization Report

## Decision

**R6.2 — PASS**

Punktem wejścia był zamrożony baseline R6.1:

- archive: `CaseLab3D_Z160_R6_1_PERFORMANCE_BASELINE.zip`
- SHA256: `3069caadde0438e54efb7651708908186ab4941b5cdeb5edf36fca7324f1cf4b`
- pytest baseline: `296/296 GREEN`
- public `SharedCoreAPI` patch baseline: **18.487 ms/op** dla 1000 operacji
- dispatcher baseline: **11.556 ms/op**
- R6.1 profiling: do ~8.96 pełnych snapshotów oraz ~4.96 fingerprintów na komendę na publicznej granicy Core.

R6.2 usuwa redundantne pełne klony/canonicalizacje/fingerprintingi z gorącej ścieżki komend, zachowując izolację mutable state, undo/redo, CommandResult i kontrakty Web/UI.

## 1. TDD / kontrakt naprowadzający

Nowy test: `tools/test_r6_2_snapshot_optimization.py`.

Stan RED na R6.1:

- ciepła komenda wykonywała **9 `canonical_project_snapshot()`**,
- publiczny benchmark 1000× `patch_params`: około **18.291 ms/op**,
- test limitu snapshot/fingerprint: RED,
- test wymaganej poprawy >=20%: RED,
- testy izolacji istniejącego stanu: GREEN.

Finalny stan po refaktoryzacji:

```text
5 passed in 3.75s
RC=0
```

Instrumentacja ciepłej komendy:

- `canonical_project_snapshot()` = **0**,
- fingerprint passes = **2**,
- wynik `changed=True`,
- fingerprint zgodny z finalnym snapshotem.

## 2. Zakres refaktoryzacji produkcyjnej

Zmieniło się dokładnie 5 plików produkcyjnych:

1. `caselab_core/command_dispatcher.py`
2. `caselab_core/command_manifest.py`
3. `caselab_core/project_controller.py`
4. `caselab_core/shared_api.py`
5. `caselab_web_server.py`

Brak nowych/usuniętych plików produkcyjnych.

### 2.1 ProjectCommandDispatcher

- prywatny snapshot projektu jest utrzymywany jako snapshot kanoniczny należący wyłącznie do dispatchera,
- `_fingerprint` jest cache'owany razem ze snapshotem,
- pojedyncza komenda tworzy dokładnie jeden mutable candidate przez `deepcopy`,
- fingerprint candidate jest liczony bez ponownej canonicalizacji,
- poprzedni prywatny snapshot jest przenoszony do historii undo bez kolejnego klonu,
- undo/redo przechowuje pary `(snapshot, fingerprint)`, dzięki czemu nie wymaga re-hashowania,
- publiczny `snapshot` nadal zwraca defensywną kopię.

### 2.2 Command manifest

Dodano wewnętrzny prymityw `fingerprint_canonical_project_snapshot()` dla snapshotu już kanonicznego i będącego pod kontrolą właściciela stanu. Publiczny `project_fingerprint()` zachowuje dotychczasową bezpieczną semantykę canonicalize + hash.

### 2.3 ProjectController / SharedCoreAPI

- `ProjectController.create_headless_command_dispatcher()` stał się publiczną granicą kompozycji sesji headless,
- pierwsza komenda canonicalizuje projekt jeden raz i przekazuje własność świeżego snapshotu dispatcherowi,
- kolejne komendy porównują fingerprint z istniejącą sesją,
- reset sesji następuje wyłącznie po rzeczywistej różnicy modelu,
- `CommandResult.snapshot` jest już odłączony od prywatnego stanu dispatchera, więc SharedCoreAPI nie wykonuje drugiej niepotrzebnej kopii.

### 2.4 ProjectCommandGateway / Web

Gateway utrzymuje prywatny fingerprint sesji. Snapshot gatewaya jest odświeżany tylko wtedy, gdy fingerprint zwrócony przez Core faktycznie się zmienia. No-op nie powoduje invalidacji cache.

## 3. Wyniki wydajnościowe

### 3.1 Oficjalny benchmark 1000× `project.patch_params`

| Ścieżka | R6.1 | R6.2 | Redukcja czasu | Przyspieszenie |
|---|---:|---:|---:|---:|
| `ProjectCommandDispatcher` mean | 11.556 ms/op | **2.883 ms/op** | **75.1%** | **4.01×** |
| `SharedCoreAPI` mean | 18.487 ms/op | **3.555 ms/op** | **80.8%** | **5.20×** |
| narzut publicznej granicy | 6.931 ms/op | **0.673 ms/op** | **90.3%** | **10.31×** |

R6.2 `SharedCoreAPI`, 1000 operacji:

- total: **3555.247 ms**,
- mean: **3.555 ms/op**,
- median: **3.434 ms/op**,
- P95: **4.158 ms/op**,
- P99: **5.154 ms/op**,
- final fingerprint: `7ed017b7123337d10435269ea328aa206d57502e08da56f119a95ee2688d40b7`.

Wymagany kontrakt R6.2 zakładał minimum 20% poprawy (`<14.790 ms/op`). Uzyskany wynik **3.555 ms/op** posiada duży margines względem progu.

### 3.2 Pozostałe benchmarki diagnostyczne

W osobnym powtórnym pomiarze R6.2:

- snapshot + JSON round-trip: **2.219 ms/op** (R6.1: 2.236 ms/op),
- peak RSS delta przy generowaniu złożonej geometrii: **1,040,384 B** — bez wzrostu względem R6.1,
- Python peak allocations: ~**2.64 MiB**, praktycznie bez zmian,
- walidacja ParameterContract pozostaje zdominowana przez wymagany izolujący deepcopy; R6.2 celowo nie zmienia tego kontraktu.

Czas/hash benchmarku pełnego SCAD może zawierać ścieżki absolutne do zasobów w zależności od katalogu rozpakowania, dlatego bitową zgodność geometrii ocenia kanoniczny zestaw 10 profili poniżej, a nie path-dependent probe.

## 4. Izolacja i poprawność cache

Kontrakt R6.2 potwierdza:

- mutacja snapshotu zwróconego klientowi **nie może zmienić** prywatnego stanu dispatchera,
- mutacja listy `holes` w zwróconym snapshotcie nie przecieka do Core,
- no-op `patch_params` zachowuje fingerprint i nie invaliduje cache,
- rzeczywista zmiana modelu zmienia fingerprint i cache,
- kolejna komenda przez cached `SharedCoreAPI` pozostaje izolowana od modyfikacji poprzedniego `CommandResult`.

## 5. Safety-Net R6.2

Pełna kolekcja po R6.2: **301 testów**.

Deterministyczne partycje z rzeczywistym `RC=0`:

- R1–R4: **157/157 GREEN + 33 subtests**,
- R5–R7.7: **80/80 GREEN + 127 subtests**,
- post-R7.7/Z: **54/54 GREEN + 26 subtests**,
- R6.1 benchmark probes: **5/5 GREEN**, każdy w osobnym czystym procesie,
- R6.2 contract: **5/5 GREEN**.

**Łącznie: 301/301 GREEN + 186/186 subtests.**

Dodatkowe gate'y:

- Master Architecture Guardrail: **5/5 GREEN**,
- `py_compile`: **349/349 OK**,
- `node --check web/app.js`: **PASS**,
- `python tools/release_smoke_test.py`: **Z160 PASS, RC=0**,
- warnings policy: `filterwarnings=error`, **0 warnings / 0 errors**.

## 6. Geometry & SCAD invariance

Źródła geometrii i kontrolowane statyczne pliki SCAD względem R6.1:

- **17/17 BIT-IDENTICAL**.

Kanoniczne generowane profile SCAD:

- 8 template profiles,
- `PRZYKLAD_PELNEGO_PROJEKTU_CASELAB.json`,
- `TEST3_Z160`.

Wynik: **10/10 BIT-IDENTICAL** względem zamrożonych SHA256. `TEST3_Z160` pozostaje:

`83b94bb9eccae0ec5f0b62b7f40ac0398a6e228b1cbdfd5da6ead2e38642389b`

R6.2 nie zmienia geometrii ani kodu generatora SCAD.

## 7. Wniosek

R6.2 osiąga cel optymalizacyjny bez zmiany kontraktów funkcjonalnych. Najbardziej kosztowny fragment R6.1 — wielokrotne pełne snapshoty i fingerprintingi na pojedynczą komendę — został zastąpiony modelem własności prywatnego snapshotu + cache fingerprintu z defensywną kopią wyłącznie na granicy zwrotnej.

Najważniejszy efekt: **SharedCoreAPI patch path jest ~5.20× szybszy**, przy zachowaniu pełnej izolacji mutable state, historii undo/redo, kompatybilności Web/UI i 100% zgodności geometrii.
