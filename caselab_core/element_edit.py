"""Z135: wspólny zapis formularza bez utraty danych instancji."""
def merge_element_fields(old, fields, kind):
    merged = dict(old)
    merged.update(fields)
    protected = ("enabled", "locked") if kind == "hole" else ("enabled",)
    for key in protected:
        if key in old:
            merged[key] = old[key]
    if old.get("locked"):
        # Napis można odblokować checkboxem; inne zmiany wymagają odblokowania.
        changed = [key for key in fields if key not in protected and
                   key != "locked" and merged.get(key) != old.get(key)]
        if changed:
            raise ValueError("Element jest zablokowany. Najpierw go odblokuj.")
    return merged
