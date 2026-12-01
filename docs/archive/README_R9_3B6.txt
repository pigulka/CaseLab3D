R9.3B6 — MINI3D NATIVE FOOTER

Problem:
Po ukryciu wewnętrznego footera HTML w osadzonym WebView2 zniknął napis
„Podgląd konstrukcyjny…”. Widoczna dolna linia Tk była jednocześnie używana
jako techniczny status FAST/EXACT, więc zamiast opisu konstrukcyjnego pojawiał
się tekst „Mini 3D: szybki WebGL…”.

Zmiana:
- dodano osobny `mini_3d_footer_var` dla widocznego dolnego napisu,
- footer jest natywnym ttk.Label poza HWND WebView2, więc WebView2 nie może go zasłonić,
- techniczny `mini_3d_web_status_var` pozostaje niezależny i może być aktualizowany przez renderer,
- po FIT/READY footer wraca do „Podgląd konstrukcyjny · model wycentrowany”,
- przy recovery pokazuje „Podgląd konstrukcyjny · odzyskiwanie WebGL…”.

Geometria i SCAD/STL: bez zmian.
