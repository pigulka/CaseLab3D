CaseLab 3D R9.1B12 — CLEAN MAXIMIZED STARTUP REVEAL

Cel:
- podczas uruchamiania widoczny jest tylko mały splash CaseLab 3D,
- główny interfejs nie jest pokazywany w trakcie składania paneli,
- root pozostaje zmapowany niewidocznie, aby WebView2/Mini3D mogło się osadzić,
- po zakończeniu startu splash znika, a gotowy interfejs pojawia się od razu
  zmaksymalizowany.

Implementacja:
- caselab_app/application.py:
  * root po bootstrapie jest mapowany z alpha=0.0,
  * przed mapowaniem/ujawnieniem wymuszana jest maksymalizacja,
  * alpha wraca do 1.0 dopiero w _finish_startup_reveal(),
  * na platformie bez alpha używany jest pełnoekranowy fallback splash-a.
- caselab_ui/startup_splash.py:
  * splash ma normalnie tylko kompaktowe okno 570x280,
  * pełne pokrycie ekranu jest używane wyłącznie awaryjnie.
- tools/test_r9_1b12_startup_reveal_contract.py:
  * kontrakt niewidocznego mapowania root-a,
  * kontrakt maksymalizacji i atomowego ujawnienia,
  * kontrakt kompaktowego splash-a i fallbacku.

Geometria projektu/SCAD: bez zmian.
