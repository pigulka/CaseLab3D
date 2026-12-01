"""R9.11A: domyślne wartości formularza WWW jako kontrakt API.

Interfejs WWW buduje projekt jako ``{...wczytany_projekt, ...pola_formularza}``
(``project()`` w ``web/app.js``), więc generator SCAD zawsze dostaje m.in.
``shell_split_z``. API (``/api/scad``, ``/api/render/start``, eksporty)
przyjmowało natomiast projekt bez tych pól i kończyło się ``KeyError``.

Ten moduł odczytuje TE SAME wartości domyślne z ``web/index.html`` i listę
pól zawsze wysyłanych przez UI (``const ids = [...]`` w ``web/app.js``).
Pola spoza formularza biorą wartość z ``data/desktop_construction_defaults.json``
(świeży projekt desktopu, moduły opcjonalne wyłączone). Serwer uzupełnia
wyłącznie klucz, którego brak przerwał generację SCAD.
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

from caselab_core.default_project import blank_project_overlay

WEB_DIR = Path(__file__).resolve().parents[1] / "web"

_IDS_RE = re.compile(r"^const ids\s*=\s*(\[.*?\]);", re.M | re.S)


class _FormDefaultsParser(HTMLParser):
    """Zbiera wartości początkowe pól input/select/textarea według ``id``."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.values: dict[str, Any] = {}
        self.numeric: set[str] = set()
        self._select_id: str | None = None
        self._select_first: str | None = None
        self._select_chosen: str | None = None
        self._option_value: str | None = None
        self._option_selected = False
        self._option_text: list[str] = []
        self._textarea_id: str | None = None
        self._textarea_text: list[str] = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        element_id = a.get("id")
        if tag == "input" and element_id:
            if "data-num" in a:
                self.numeric.add(element_id)
            if (a.get("type") or "").lower() == "checkbox":
                self.values[element_id] = "checked" in a
            else:
                self.values[element_id] = a.get("value") or ""
        elif tag == "select" and element_id:
            self._select_id = element_id
            self._select_first = None
            self._select_chosen = None
            if "data-num" in a:
                self.numeric.add(element_id)
        elif tag == "option" and self._select_id:
            self._option_value = a.get("value")
            self._option_selected = "selected" in a
            self._option_text = []
        elif tag == "textarea" and element_id:
            self._textarea_id = element_id
            self._textarea_text = []

    def handle_data(self, data):
        if self._option_value is None and self._select_id is not None:
            self._option_text.append(data)
        if self._textarea_id is not None:
            self._textarea_text.append(data)

    def handle_endtag(self, tag):
        if tag == "option" and self._select_id:
            value = self._option_value if self._option_value is not None else "".join(self._option_text).strip()
            if self._select_first is None:
                self._select_first = value
            if self._option_selected and self._select_chosen is None:
                self._select_chosen = value
            self._option_value = None
            self._option_selected = False
        elif tag == "select" and self._select_id:
            chosen = self._select_chosen if self._select_chosen is not None else self._select_first
            self.values[self._select_id] = chosen if chosen is not None else ""
            self._select_id = None
        elif tag == "textarea" and self._textarea_id:
            self.values[self._textarea_id] = "".join(self._textarea_text)
            self._textarea_id = None


def _to_number(raw: Any) -> Any:
    """Odpowiednik ``Number(value)`` z JSON-em: 2 -> int, 2.5 -> float."""
    try:
        number = float(str(raw).replace(",", ".").strip())
    except (TypeError, ValueError):
        return raw
    if number != number or number in (float("inf"), float("-inf")):
        return raw
    return int(number) if number.is_integer() else number


def always_sent_field_ids(web_dir: Path = WEB_DIR) -> list[str]:
    """Pola, które ``project()`` w app.js wysyła zawsze (lista ``const ids``)."""
    text = (web_dir / "app.js").read_text(encoding="utf-8")
    match = _IDS_RE.search(text)
    if not match:
        raise RuntimeError("Nie znaleziono 'const ids = [...]' w web/app.js")
    return list(json.loads(match.group(1).replace("'", '"')))


@lru_cache(maxsize=4)
def _cached_defaults(web_dir_str: str) -> tuple[tuple[str, Any], ...]:
    web_dir = Path(web_dir_str)
    parser = _FormDefaultsParser()
    parser.feed((web_dir / "index.html").read_text(encoding="utf-8"))
    parser.close()
    result = []
    for field_id in always_sent_field_ids(web_dir):
        if field_id not in parser.values:
            continue
        value = parser.values[field_id]
        if field_id in parser.numeric and not isinstance(value, bool):
            value = _to_number(value)
        result.append((field_id, value))
    return tuple(result)


def web_form_defaults(web_dir: Path = WEB_DIR) -> dict[str, Any]:
    """Wartości domyślne pól zawsze wysyłanych przez UI WWW (świeża kopia)."""
    return dict(_cached_defaults(str(Path(web_dir).resolve())))


DESKTOP_DEFAULTS_PATH = Path(__file__).resolve().parent / "data" / "desktop_construction_defaults.json"


@lru_cache(maxsize=2)
def _cached_desktop_defaults(path_str: str) -> tuple[tuple[str, Any], ...]:
    path = Path(path_str)
    if not path.is_file():
        return ()
    data = json.loads(path.read_text(encoding="utf-8"))
    return tuple(sorted(data.get("parameters", {}).items()))


def desktop_construction_defaults(path: Path = DESKTOP_DEFAULTS_PATH) -> dict[str, Any]:
    """Domyślne parametry świeżego projektu desktopu (bez modułów opcjonalnych).

    Plik generuje ``python -m caselab_tools.export_desktop_defaults``.
    """
    return dict(_cached_desktop_defaults(str(Path(path).resolve())))


_MISSING = object()


def required_parameter_default(key: str) -> tuple[bool, Any]:
    """Wartość dla klucza wymaganego przez generator, a brakującego w projekcie.

    Kolejność: wartość pustego projektu dla flag modułów opcjonalnych, pole formularza WWW wysyłane zawsze przez UI (to samo, co dostałby
    projekt z przeglądarki), potem domyślna wartość desktopu.
    """
    # Moduły opcjonalne (PCB, LiPo, TFT, panele...) nigdy nie są włączane
    # przez uzupełnianie: brak flagi oznacza brak modułu, jak w pustym projekcie.
    blank = blank_project_overlay()
    blank["pcb_enabled"] = False
    for source in (blank, web_form_defaults(), desktop_construction_defaults()):
        value = source.get(key, _MISSING)
        if value is not _MISSING:
            return True, value
    return False, None
