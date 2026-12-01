R9.3D — TFT PROJECT ROUNDTRIP COHERENCE

Baza: R9_3C_TFT_EXPORT_COHERENCE

Cel:
Domknięcie zgodności trybu TFT przy zapisie i ponownym otwarciu projektu.

Zmiany:
- obecny klucz tilting_display_enabled jest autorytatywny, nawet gdy False;
- legacy tilting_tft_lid_enabled nadal jest obsługiwany;
- bardzo stare/UI-only projekty mogą odtworzyć ruchomy TFT z pól master workflow;
- przy otwieraniu przed ustawieniem widżetów normalizowane są: tft_system_enabled,
  tft_mount_location, tft_lid_type, lid_display_enabled i tilting_display_enabled;
- przy zapisie ten sam kontrakt jest materializowany w pliku projektu;
- stale pole tft_lid_type nie może już wyłączyć ruchomego TFT po reopen;
- stale legacy=True nie może nadpisać współczesnego tilting_display_enabled=False;
- TFT na FRONT/BACK/LEFT/RIGHT nie jest przymusowo przenoszony do LID;
- preferencje fixed-only (clamp/bezel) pozostają zapisane i nadal są filtrowane
  efektywnie przez kontrakt R9.3C.

Geometria SCAD/STL: bez zmian.
