CaseLab3D R9.1A2 — Desktop wall minimum adapter fix

Baseline: R8.4 Functional Block Freeze + R9.1A Core/Geometry minimum wall patch.

Manual-test target:
- Desktop/Tkinter wall fields wall_front/wall_back/wall_left/wall_right.
- Any committed finite numeric value below 0.8 mm is clamped to 0.8 mm BEFORE the sensitive-change confirmation dialog and before Undo history is recorded.
- Core and geometry boundaries still hard-reject values below 0.8 mm for non-UI clients.

Expected desktop behavior:
1. Enter 0.1 (or 0.05) in a side-wall field.
2. Press Enter or leave the field.
3. The field becomes 0.8.
4. If the confirmation dialog is shown, it says "Będzie: 0.8".
5. Accept -> 0.8 remains; reject -> old value is restored.

Targeted regression:
32 passed + 20 subtests passed.
R9.1A2 contract: 6/6 passed.
