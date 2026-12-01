# CaseLab 3D

Program do projektowania obudów drukowanych w 3D — parametryczne pudełka na
elektronikę (PCB, wyświetlacze TFT, złącza, wentylacja, zatrzaski) z eksportem
do OpenSCAD i STL.

*Parametric 3D-printable enclosure designer (Python/Tkinter desktop app + web UI,
OpenSCAD export). The UI is in Polish.*

**Wersja online:** https://pigulka.github.io/CaseLab3D/ — działa w przeglądarce, bez instalacji
(ten sam silnik Python przez Pyodide, STL przez OpenSCAD-WASM).

## Funkcje

- Kreator 2.0 — nowa obudowa z ustawień PCB, mocowań i elementów startowych;
  przycisk **„Wykonaj obudowę”** tworzy projekt i od razu generuje STL.
- Podgląd 2D wszystkich ścian (body / lid / ściany) i podgląd **Mini3D** (WebGL,
  osadzony Edge WebView2).
- Konstrukcje: klasyczna BODY + LID oraz **2 połówki poziome** (pióro i rowek,
  zatrzaski „klik”, zatrzaski wspornikowe z kontrolą złożenia).
- Otwory i presety złączy, wyświetlacze TFT (przesuwanie myszą i strzałkami),
  motywy obudowy, tapety, nity, pancerz krawędzi, grupy elementów.
- Eksport SCAD / STL / PNG przez OpenSCAD, raporty preflight i paczki do druku.
- Interfejs WWW (`START_CASELAB_WEB.bat`) współdzielący rdzeń z wersją desktop.

## Wymagania

- Windows 10/11 (Mini3D wymaga Microsoft Edge WebView2; reszta działa też gdzie indziej)
- Python **3.11+** z Tkinter (testowane do 3.14)
- [OpenSCAD](https://openscad.org/) — do eksportu STL/PNG
- opcjonalnie Pillow (obraz PCB jako podkład)

## Uruchomienie

```bat
URUCHOM_CASELAB.bat              :: normalny start
URUCHOM_CASELAB_DIAGNOSTYKA.bat  :: start z logiem pominiętych wyjątków
START_CASELAB_WEB.bat            :: interfejs WWW
```

albo bezpośrednio: `python CaseLab3D_Z160.pyw`.

Ścieżkę do OpenSCAD program wykrywa sam albo ustawia się ją w opcjach.
Projekty trafiają do `projekty/`, wyniki eksportu do `output/`.

## Testy

```bat
python -m pytest -q tools
python tools/release_smoke_test.py
python -m caselab_tools.production_baseline --check
```

## Struktura

| Katalog | Zawartość |
|---|---|
| `caselab_core/` | model projektu, komendy, presety, walidacja |
| `caselab_geometry/` | generowanie SCAD (otwory, napisy, zatrzaski) |
| `caselab_runtime/` | logika aplikacji desktop (bez zależności od Tk) |
| `caselab_ui/` | interfejs Tkinter, kreatory, Mini3D (WebView2) |
| `caselab_app/` | składanie aplikacji, kontrolery |
| `web/` | interfejs WWW i viewer WebGL |
| `tools/` | testy (pytest) i test wydania |
| `docs/` | architektura; `docs/archive/` — raporty etapów rozwoju |

Historia zmian: `README_R9_10.txt`, `README_R9_11.txt`, `README_R9_12.txt`.

## Strona i wersja online

Źródła: `site/` (strona), `online/` (warstwa zastępująca serwer w przeglądarce),
`caselab_core/headless_scad_engine.py` (silnik SCAD bez Tk, zgodny bajt w bajt z desktopem).
Budowanie gałęzi `gh-pages`:

```bash
npm install pyodide openscad-wasm-prebuilt
python tools/build_online_site.py --npm node_modules --fonts <katalog z LiberationSans-*.ttf> --out _site
```

