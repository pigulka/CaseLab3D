"""Kontrola obrysu PCB względem prostych wewnętrznych ścian w płaszczyźnie XY."""


def pcb_wall_clearances(case_w, case_l, pcb_w, pcb_l, x=0.0, y=0.0,
                        wall_left=0.0, wall_right=0.0,
                        wall_front=0.0, wall_back=0.0):
    """Ujemna wartość oznacza przecięcie nominalnej granicy wnętrza.

    Nie jest to test bryłowy: nie uwzględnia kieszeni, prowadnic ani osi Z.
    """
    return (case_w / 2 + x - pcb_w / 2 - wall_left,
            case_w / 2 - x - pcb_w / 2 - wall_right,
            case_l / 2 + y - pcb_l / 2 - wall_front,
            case_l / 2 - y - pcb_l / 2 - wall_back)


def clearance_warning(values):
    sides = ("lewa", "prawa", "przód", "tył")
    collisions = [f"{side}: {abs(value):.2f} mm"
                  for side, value in zip(sides, values) if value < -1e-6]
    if collisions:
        return "KOLIZJA XY - " + ", ".join(collisions)
    if min(values) < 1.0:
        return "UWAGA: luz poniżej 1.0 mm"
    return ""
