from dataclasses import dataclass

@dataclass(frozen=True)
class HoleCommitResult:
    indices: list[int]
    items: list[dict]
    source: str

class HoleController:
    """Kontroler domenowy W320. Nie importuje Tkintera.

    UI dostarcza gotowe dane geometryczne, kontroler wykonuje atomową walidację
    i zapis do współdzielonego ProjectModel. Odświeżenie widoku pozostaje w UI.
    """
    def __init__(self, facade):
        self.facade=facade

    def commit_many(self, app, holes, source="unknown"):
        self.facade.bind_legacy(app)
        prepared = self.facade.holes.prepare_many(holes)
        mutation = self.facade.commands.add_many("holes", prepared, id_prefix="hole")
        return HoleCommitResult(list(mutation.indices), [dict(item) for item in mutation.items], str(source))
