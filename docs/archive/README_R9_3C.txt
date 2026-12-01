R9.3C — TFT MODE / EXPORT COHERENCE

Baza: R9_3B9_MINI3D_NATIVE_DUAL_STATUS

Cel:
Domknięcie rozdzielenia dwóch systemów TFT: stałego i ruchomego.
Przełączenie na ruchomy TFT może zachować w projekcie ustawienia docisku/ramki
stałego TFT, ale te elementy nie mogą pojawiać się w eksporcie, PNG ani instrukcji montażu.

Zmiany:
- nowy kanoniczny kontrakt efektywnego trybu wyświetlacza,
- artifact pipeline używa aktualnego `tilting_display_enabled` (z legacy fallback),
- ruchomy TFT eksportuje panel/retainer/pin i ignoruje stale flagi display_clamp/display_bezel,
- fixed TFT nadal eksportuje clamp/bezel zgodnie z checkboxami,
- PNG, dokumentacja techniczna i instrukcja montażu używają tej samej reguły,
- zapisane preferencje fixed-only nie są kasowane: po powrocie do stałego TFT wracają.

Geometria SCAD/STL nie została zmieniona.
