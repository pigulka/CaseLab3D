# R1.2 — Pytest Collection Boundary & Deterministic Exit

## Status

R1.2 porządkuje granice natywnej kolekcji pytest oraz usuwa niedeterministyczne zachowania warstwy testowej. Kod produkcyjny CaseLab 3D nie został zmieniony.

Bazą była paczka:

`CaseLab3D_Z160_R7_8H_WEBGL_HARDWARE_FALLBACK_CONTEXT_SAFETY.zip`

SHA256 baseline'u:

`2449a409b95a2fb634f86312b4b91bb7be1a1ba718b85cf68a78ee30009e2d45`

## Zakres zmian

Dodano:

- `pytest.ini` — jawna granica kolekcji pytest,
- `tools/test_r1_2_collection_boundary.py` — safety-net R1.2 (5 testów),
- `tools/test_r1_2_release_gate.py` — natywny pytest gate dla `APP_VERSION == "Z160"` oraz pełnego `release_smoke_test.py`,
- `tools/_pytest_server_helpers.py` — zsynchronizowany start testowych serwerów HTTP.

Zmodyfikowano wyłącznie pliki testowe:

- `tools/test_r7_3_event_gateway.py`,
- `tools/test_r7_4_js_decoupling.py`,
- `tools/test_r7_5_advanced_geometry_ui.py`,
- `tools/test_r7_6_export_parity.py`,
- `tools/test_r7_7_parity_verification.py`,
- `tools/test_r7_8_responsive_viewport.py`,
- `tools/test_z135_integrity.py`,
- `tools/test_z136_web_ports.py`,
- `tools/test_z137_web_server.py`.

Nie zmieniono żadnego pliku w `caselab_core`, `caselab_geometry`, `caselab_runtime`, `caselab_ui`, `caselab_app`, ani żadnego pliku produkcyjnego WebGL/WebView2.

## Collection Boundary

`pytest.ini` ustala:

- `testpaths = tools`,
- `python_files = test_r*.py test_z*.py`,
- jawne ignorowanie sześciu legacy helperów nazwanych `test_*.py`, które nie definiują natywnych testów:
  - `test_z131_app_routing.py`,
  - `test_z132_hole_dimensions.py`,
  - `test_z133_circle_lifecycle.py`,
  - `test_z156_display_export_contract.py`,
  - `test_z158_text_alias_merge.py`,
  - `test_z160_split_display_stl.py`.

`release_smoke_test.py` nie jest już przypadkowo zbierany przez domyślne `*_test.py`. Zamiast tego pełny release smoke jest uruchamiany jawnie przez `test_r1_2_release_gate.py`.

Kanoniczna liczba testów:

- 219 istniejących natywnych testów po uporządkowaniu granicy,
- +5 testów safety-net R1.2,
- +1 release gate,
- = **225 testów**.

Pomiar `python -m pytest --collect-only -q`:

`225 tests collected in 0.17s`

Collection errors: **0**  
Import errors: **0**  
Warnings podczas collect-only: **0**  
Skipped/deselected: **0**

## RED → GREEN

Nowy `tools/test_r1_2_collection_boundary.py` został uruchomiony przed implementacją.

Stan RED:

- 5/5 testów FAIL,
- brak `pytest.ini`,
- przypadkowa kolekcja `release_smoke_test.py`,
- brak release gate,
- zagnieżdżone uruchomienie `test_r7_3_event_gateway.py` przez R7.8,
- niesynchronizowane testowe serwery HTTP.

Po minimalnej zmianie infrastruktury:

- **5/5 PASS**.

## Deterministyczne wyjście pytest

Zidentyfikowano trzy niezależne źródła niedeterministyczności w samej warstwie testowej:

1. `test_z135_integrity.py` używał 2 s jako normalnego limitu procesu, podczas gdy startup interpretera na wolniejszym środowisku mógł przekraczać 2 s. Normalny limit podniesiono do 8 s, a test wymuszonego timeoutu **pozostał 0.1 s**.
2. `test_r7_8_responsive_viewport.py` uruchamiał ponownie `test_r7_3_event_gateway.py` jako zagnieżdżony subprocess mimo że R7.3 jest częścią tej samej kolekcji pytest. Redundantny runner usunięto.
3. Testy serwerowe uruchamiały `serve_forever()` w wątku i mogły wywołać `shutdown()` zanim pętla serwera realnie wystartowała. Wspólny helper `start_server_thread()` czeka na pierwszy cykl `service_actions()` i dopiero wtedy zwraca sterowanie. Helper stosują R7.3–R7.7 oraz Z136/Z137.

Finalny pomiar pełnego procesu:

- komenda: `python -m pytest -q`,
- wynik: **225 passed**, **177 subtests passed**,
- warnings: **0**,
- wewnętrzny czas pytest: **36.78 s**,
- rzeczywisty wall-clock do powrotu powłoki: **38.591 s**,
- exit code: **0**.

## Ostrzeżenia

W natywnym pytest zastosowano wąski filtr tylko dla istniejącego ostrzeżenia Python 3.13:

`ast.Num is deprecated ... use ast.Constant instead`

R1.2 nie zmienia `caselab_app/foundation.py`, zgodnie z zakazem zmian produkcyjnych w tym kroku. Standalone `release_smoke_test.py` może nadal wypisać to ostrzeżenie, ponieważ nie korzysta z konfiguracji pytest; nie wpływa ono na kod wyjścia ani wynik smoke testu.

## Master Guardrail

`python tools/test_r6_full_system_architecture_guardrail.py`

- 5/5 PASS,
- 0 naruszeń,
- czas: 3.474 s,
- exit code: 0.

## Kompilacja / składnia

`py_compile`:

- **332/332 PASS**,
- 0 błędów.

`node --check`:

- **32/32 PASS** dla wszystkich plików `.js` projektu,
- w tym `web/app.js`,
- 0 błędów.

## Release smoke

`python -B tools/release_smoke_test.py`

- **PASS**,
- komunikat końcowy: `OK - Z160 test wydania zakonczony powodzeniem.`,
- exit code: **0**,
- wall-clock: **17.13 s**.

## Kontrola zmian względem R7.8h

Porównanie świeżo rozpakowanego baseline'u R7.8h z R1.2 wykazuje różnice wyłącznie w:

- `pytest.ini`,
- plikach testowych / helperach testowych wymienionych powyżej,
- niniejszym raporcie.

Pliki runtime wygenerowane/modyfikowane przez testy zostały przed pakowaniem przywrócone bitowo z baseline'u.

## Wniosek

R1.2 tworzy jedną kanoniczną ścieżkę:

`python -m pytest`

która ma jawny zakres kolekcji, kontrolowany release gate, stałą liczbę 225 testów i deterministycznie kończy proces kodem 0. Etap jest gotowy jako punkt wejścia do R1.3.
