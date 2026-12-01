R9.3B7 — Mini3D Dual Status Footer

- Przywrócono wewnętrzny footer WebGL w trybie embedded.
- Footer WebGL ma własny wiersz layoutu i nie jest zasłaniany przez canvas/WebView2.
- W trybie embedded pokazuje kompaktowe dane: bufory, trójkąty, czas budowy i zoom.
- Natywny footer Tkinter „Podgląd konstrukcyjny · model wycentrowany” pozostaje osobno pod WebView2.
- Pełna diagnostyka nadal jest dostępna w title/tooltip.
