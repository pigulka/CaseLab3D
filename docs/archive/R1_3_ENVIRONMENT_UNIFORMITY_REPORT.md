# CaseLab 3D — R1.3 Environment Uniformity & Deprecation Clean-up

**Data:** 2026-09-20  
**Baza wejściowa:** `CaseLab3D_Z160_R1_2_PYTEST_COLLECTION_BOUNDARY.zip`  
**SHA256 bazy R1.2:** `9748c4db25af584623eae7b3e0f219de441c10d7f955deeb9d4380335c04ae0a`

## Cel

R1.3 ujednolica środowisko natywnej suity Pytesta bez zmian w kodzie produkcyjnym CaseLab 3D. Zakres obejmuje:

- politykę `0 warnings`,
- odporność testów na katalog uruchomienia (CWD),
- izolację `os.environ` i CWD pomiędzy testami,
- zachowanie wszystkich 225 testów z R1.2,
- trzy nowe testy safety-net R1.3.

## RED — stan wejściowy

Nowy `tools/test_r1_3_environment_uniformity.py` został uruchomiony przed wdrożeniem zmian infrastrukturalnych i prawidłowo zwrócił **3/3 FAIL**:

1. `test_zero_warnings_policy_is_strict_with_only_documented_production_exception`
   - `pytest.ini` miał tylko filtr ignorujący `ast.Num`, bez domyślnego `warnings-as-errors`.
2. `test_cwd_probe_passes_from_external_working_directory`
   - z obcego CWD test `test_r1_reactive_ui_bridge_boundary.py` szukał `caselab_core/reactive_events.py` względem `Path.cwd()` i kończył się FAIL.
3. `test_environment_isolation_guard_and_r1_2_collection_are_preserved`
   - brakowało globalnego testowego guardraila przywracającego `os.environ` i CWD po każdym teście.

Dodatkowy pomiar z `-W default::DeprecationWarning` wskazał dokładne źródło historycznego ostrzeżenia:

```text
caselab_app/foundation.py:924
DeprecationWarning: ast.Num is deprecated and will be removed in Python 3.14; use ast.Constant instead
```

Kod `caselab_app` jest objęty w R1.3 zasadą **read-only**, dlatego nie został zmodyfikowany. Ostrzeżenie zostało objęte jednym, dokładnie ograniczonym wyjątkiem konfiguracyjnym; wszystkie inne ostrzeżenia są błędami testów.

## Zmiany infrastruktury testowej

### `pytest.ini`

Dodano:

```ini
pythonpath = .

filterwarnings =
    error
    ignore:^ast\.Num is deprecated and will be removed in Python 3\.14; use ast\.Constant instead$:DeprecationWarning:caselab_app\.foundation
```

Efekt:

- importy testów są jawnie zakotwiczone w root projektu,
- każde nowe/nieoczekiwane ostrzeżenie powoduje FAIL,
- jedyny wyjątek dotyczy istniejącego ostrzeżenia z zamrożonego kodu produkcyjnego.

### `tools/conftest.py`

Dodano autouse fixture `isolate_process_environment_and_cwd()`:

- wykonuje snapshot `os.environ` i bieżącego CWD przed każdym testem,
- po teście usuwa nowe zmienne środowiskowe,
- przywraca zmienione/usunięte zmienne,
- przywraca poprzedni katalog roboczy.

Safety-net uruchamia dwa testy w tym samym procesie: pierwszy celowo zapisuje zmienną do `os.environ`, drugi musi widzieć środowisko czyste.

### CWD-sensitive test

`tools/test_r1_reactive_ui_bridge_boundary.py` został zmieniony wyłącznie po stronie testowej:

```python
PROJECT_ROOT = Path(__file__).resolve().parents[1]
self.target_file = PROJECT_ROOT / "caselab_core" / "reactive_events.py"
```

Usunięto zależność od procesu uruchamiającego test.

### R1.2 baseline guard

`tools/test_r1_2_collection_boundary.py` zachowuje historyczny node-id testu R1.2, ale oczekiwany licznik kolekcji został podniesiony z 225 do 228. Naiwne sprawdzenie substringu `"warning"` zastąpiono kontrolą rzeczywistej sekcji `warnings summary`, aby nazwa testu `test_zero_warnings_policy...` nie dawała fałszywego alarmu.

## GREEN — Safety-Net R1.3

```text
R1.3: 3/3 PASS
R1.2 + R1.3 safety-net: 8/8 PASS
```

Porównanie node-id kolekcji wykazało:

```text
R1.2 baseline node ids: 225
R1.3 node ids:          228
Missing baseline ids:     0
New R1.3 ids:              3
```

Nowe testy:

- `test_cwd_probe_passes_from_external_working_directory`
- `test_environment_isolation_guard_and_r1_2_collection_are_preserved`
- `test_zero_warnings_policy_is_strict_with_only_documented_production_exception`

## Pełny natywny Pytest — root projektu

```text
python -m pytest -q
228 passed, 177 subtests passed in 39.95s
real shell return: 42.249s
exit code: 0
warnings: 0
errors: 0
```

## Pełny natywny Pytest — obcy CWD

Uruchomienie wykonano z `/tmp`, wskazując root projektu jako target Pytesta:

```text
cd /tmp
python -m pytest <PROJECT_ROOT> -q

228 passed, 177 subtests passed in 39.59s
real shell return: 41.982s
exit code: 0
warnings: 0
errors: 0
```

Potwierdza to, że testy nie polegają już na katalogu procesu.

## Master Architecture Guardrail

```text
5/5 PASS
0 naruszeń
Ran 5 tests in 3.449s
```

Sprawdzone warstwy:

- Core dependency boundary,
- Runtime dependency boundary,
- GUI/domain access boundary,
- filesystem I/O boundary,
- compute/export GUI-import boundary.

## Kompilacja / składnia

```text
py_compile: 334/334 PASS
node --check web/app.js: PASS
```

## Release smoke

```text
python tools/release_smoke_test.py
exit code: 0
real: 17.155s
OK - Z160 test wydania zakonczony powodzeniem.
```

W tym środowisku dostępny był OpenSCAD, dlatego release smoke wykonał również realny render/manifold check Z98 i zakończył go PASS.

## Read-only production policy

Porównano zawartość plików produkcyjnych względem archiwum R1.2, pomijając wyłącznie generowane `__pycache__/*.pyc`.

```text
caselab_core:     IDENTICAL
caselab_geometry: IDENTICAL
caselab_runtime:  IDENTICAL
caselab_ui:       IDENTICAL
caselab_app:      IDENTICAL
web:              IDENTICAL
```

Zmiany trwałe dotyczą wyłącznie:

- `pytest.ini`,
- `tools/conftest.py`,
- `tools/test_r1_2_collection_boundary.py`,
- `tools/test_r1_3_environment_uniformity.py`,
- `tools/test_r1_reactive_ui_bridge_boundary.py`,
- niniejszego raportu.

## Ważna uwaga techniczna — `ast.Num`

R1.3 osiąga **0 warnings w natywnym `python -m pytest`**, ale pierwotna przyczyna jednego `DeprecationWarning` nadal znajduje się w zamrożonym kodzie produkcyjnym `caselab_app/foundation.py:924`. Ze względu na bezwzględną politykę read-only produkcji nie została ona w tym kroku zmieniona. Konfiguracja Pytesta dopuszcza wyłącznie ten dokładny warning z tego modułu; każde inne ostrzeżenie kończy testy błędem.

Przed migracją środowiska do Python 3.14 ten fragment kodu produkcyjnego powinien zostać obsłużony w osobnym, jawnie zatwierdzonym kroku, ponieważ alias `ast.Num` ma zostać usunięty.

## Status R1.3

**GREEN — gotowy do finalnej weryfikacji ZIP.**
