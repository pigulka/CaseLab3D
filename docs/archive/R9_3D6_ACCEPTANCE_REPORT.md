# R9.3D6 — TFT Physical Arrow Bridge

## Problem
Ruchomy TFT działał myszą i respektował blokadę, ale nie reagował na strzałki
ani w Sketch, ani przy aktywnym osadzonym Mini3D.

## Root cause
Desktop ma dwie różne kolejki wejścia: Tkinter i natywne HWND Chromium/Edge.
Zdarzenie klawiatury może nie dotrzeć do Tk. Poprzednie poprawki oparte o fokus
oraz Web Local nie obejmowały wiarygodnie rzeczywistej ścieżki Desktop Mini3D.

## Implementacja
Dodano Windows physical-arrow bridge (`GetAsyncKeyState`) z kontrolą foreground
po korzeniu HWND (`GA_ROOT`). Bridge kieruje wejście do istniejącego kontrolera
ruchu TFT i nie zmienia semantyki geometrii ani blokad.

## Walidacja
- R1/R9 headless regression pack: 253 PASS + 9 subtests PASS.
- Target D1/D2/D3/D6 + roundtrip/export coherence: 24/24 PASS.
- Kolekcja: 532 testy.
- Python compilation zmienionych modułów: PASS.
- Testy Windows API są hermetyczne przez provider stanu klawiszy; rzeczywiste
  zachowanie GetAsyncKeyState/Edge wymaga weryfikacji na docelowym Windows.
