CaseLab 3D — R9.3D7 TFT DUAL KEY ROUTE FIX

Naprawa regresji D6: fallback Win32 nie blokuje już zwykłej ścieżki Tk dla DISPLAY.
Tk + GetAsyncKeyState działają równolegle, a deduplikator usuwa podwójne zdarzenie.
Fallback odzyskuje też cel z preview_selected_element, gdy capture zniknie po redraw.
Diagnostyka D7 trafia do technicznego CaseLab3D_LOG.txt.
