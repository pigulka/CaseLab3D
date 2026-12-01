R9.3B4 — Mini3D embedded height guard

Problem:
Natywne okno Edge/WebView2 po osadzeniu potrafiło być nieco wyższe od widocznego hosta Tk, przez co dolny footer strony Mini3D („Podgląd konstrukcyjny…”) był przycinany/zasłaniany.

Zmiana:
- osadzony Edge dostaje 24 logiczne px mniej wysokości niż host;
- wartość jest skalowana zgodnie z _native_embed_scale;
- szerokość, kamera, centrowanie i geometria nie są zmieniane;
- stare/testowe instancje bez pola guard zachowują dotychczasowy rozmiar.
