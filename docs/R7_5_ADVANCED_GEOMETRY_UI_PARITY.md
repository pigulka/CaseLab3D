# R7.5 — Advanced Geometry UI Parity

## Cel

R7.5 wystawia w samodzielnym interfejsie Web zaawansowane funkcje geometryczne dostępne wcześniej głównie w Desktop, zachowując architekturę R7.1–R7.4: Web przekazuje wyłącznie intencję, a mutacja projektu i przygotowanie geometrii pozostają w headless core.

## Przepływ

```text
Web controls
  -> sendProjectCommand()
  -> POST /api/command
  -> SharedCoreAPI.dispatch_command()
  -> ProjectCommandDispatcher
  -> caselab_core advanced services
  -> canonical snapshot + fingerprint
  -> Web UI / WebGL
```

Web nie implementuje algorytmów wallpaper, EDGE ARMOR, PANEL SEAMS, RIVETED CRATE, cantilever collision ani TFT bezel fit.

## Preset Catalog i FAN compound

Web `/api/core` korzysta z `LazyPresetLibrary(BUNDLE_ROOT / "presets")`, czyli tej samej pełnej biblioteki definicji co Desktop. `preset_catalog` wystawia metadane ponad 400 presetów, a pełna definicja compound jest doczytywana dopiero przy `preset.instantiate`.

Panel Web umożliwia wyszukiwanie katalogu, wybór ściany oraz translację X/Y/Z. Presety compound zachowują względne położenie dzieci. Skrót FAN 40 wybiera compound FAN 40 z katalogu.

## Systemowe presety advanced

`caselab_core/advanced_geometry_presets.py` udostępnia zastrzeżone nazwy:

- `@advanced:wallpaper`
- `@advanced:edge_armor`
- `@advanced:panel_seam`
- `@advanced:riveted_crate`
- `@advanced:cantilever_b3`

Są wykonywane przez istniejącą komendę `preset.instantiate`, bez rozszerzania zamrożonej listy 30 komend R7.1.

### Wallpaper / A41

Core używa `wallpaper_fill.generate_wallpaper_elements()` i filtrowania przeszkód. Web wystawia m.in.:

- ścianę,
- pattern,
- recess/raised/cut/mixed,
- depth/margin/clearance,
- density/angle,
- rivet diameter/pitch/profile/head height,
- seam width/depth,
- smart rivet spacing.

### EDGE ARMOR A42

Core korzysta z `caselab_core.edge_armor`. Web pozwala wybrać styl `CLEAN`, `INDUSTRIAL`, `CRATE HEAVY` oraz zakres BODY/LID.

### PANEL SEAMS A43

Core korzysta z `caselab_core.panel_seams`. Web wystawia `SINGLE SEAM`, `DOUBLE SEAM`, `CRATE BELT`, center Z i clearance.

### RIVETED CRATE A46

Web udostępnia profile `LIGHT`, `STANDARD`, `HEAVY` i komponenty A41/A42/A43. Core składa istniejące moduły zamiast kopiować ich geometrię.

## SMART Cantilever B3

System preset B3 ustawia bezpieczny profil startowy i pozycje czterech snapów. Web umożliwia później edycję:

- enable/outward,
- width/thickness/length,
- hook/hook height,
- clearance/anchor/keep-out/PCB clearance,
- L1/L2/R1/R2 enable oraz Y.

`advanced_geometry_status` używa `caselab_geometry.cantilever_snap_planner.block_reasons()` i zwraca status kolizji bez logiki geometrycznej w JS.

## Advanced Panels FRONT/BACK

Web wystawia parametry wsuwanych paneli:

- pocket W/H/X/Z,
- global rail W/D,
- osobne left/right rail W/D oraz enable,
- bottom STOP W/X/Z offset/H/D,
- near-PCB,
- center relief W.

Zapis odbywa się przez `project.patch_params`.

## TFT Bezel / Readiness

Web wystawia:

- bezel/rim/lock enable,
- outer/window W/H,
- thickness/corner radius,
- fit clearance,
- insert depth/wall,
- lock size/height/inside shift,
- rim W/H,
- fit-test length.

Headless `bezel_fit_status()` zwraca status `ok/warning/error` z wymiarami tulei i ostrzeżeniami. Przycisk testu pasowania używa istniejącego eksportu STL `lid_display_bezel_fit_test`.

## Safety-Net R7.5

`tools/test_r7_5_advanced_geometry_ui.py` weryfikuje:

1. prawdziwy compound FAN 40 z pełnej biblioteki, względne pozycje elementów i SCAD,
2. Wallpaper i RIVETED CRATE wraz z A42/A43 oraz SCAD,
3. B3 + advanced panels + TFT bezel i wspólny SCAD,
4. obecność wszystkich sekcji UI,
5. brak algorytmów geometrii advanced w JS,
6. headless charakter nowego modułu core.

## Granice architektoniczne

- brak importów `tkinter`, `caselab_ui`, `caselab_app` w `advanced_geometry_presets.py`,
- brak generatorów advanced geometry w `web/app.js`,
- Web mutuje model tylko przez `preset.instantiate` i `project.patch_params`,
- wynikowa geometria korzysta z tego samego generatora SCAD co Desktop.
