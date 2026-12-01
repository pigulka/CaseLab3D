R9.2B4 — ROZDZIELENIE SYSTEMÓW MOCOWANIA LID

Poprawka usuwa wizualną i logiczną nieścisłość, gdy równocześnie aktywne były:
- otwory LID powiązane ze słupkami BODY,
- słupki montażowe od spodu LID.

Zasady:
1. Tryb "Mocowanie LID do BODY: otwory LID → słupki BODY" oznacza śrubę przez LID do słupka BODY.
   Po włączeniu tego trybu niezależne słupki LID są automatycznie wyłączane.
2. Jeżeli użytkownik jawnie włączy "Słupki montażowe od spodu pokrywki", powiązanie BODY↔LID zostaje wyłączone.
   Słupki BODY pozostają i mogą dalej służyć np. jako podpory PCB.
3. Przy otwieraniu projektu zapisanego w R9.2B3 z oboma trybami ON pierwszeństwo ma jawne powiązanie BODY↔LID,
   a konfliktujące słupki LID są wyłączane.

Nie zmieniono geometrii SCAD ani reguł eksportu.
