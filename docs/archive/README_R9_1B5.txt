CaseLab 3D R9.1B5 — Mini3D Visible Viewport Compensation TEST

Cel:
- naprawa uciętego Mini3D przy Windows/Tk 150% gdy child Edge ma ~1.5x większy client rect,
- bez zmiany SetParent/MoveWindow i bez polegania na ignorowanym --force-device-scale-factor,
- logiczny obszar .app = 100% / embed_scale, aby toolbar i fit liczyły się dla widocznego hosta.

Diagnostyka w tytule Mini3D:
- vw=...x... dpr=...
- es=... (embed scale przekazana przez host)
- app=...x... (rzeczywisty logiczny obszar aplikacji)

Oczekiwane dla systemu użytkownika:
- dpr=1.00 pozostaje możliwe,
- es=1.50,
- app około 700x670 przy vw około 1050x1005,
- pełny toolbar widoczny/zawinięty,
- model dopasowany do widocznego obszaru panelu.
