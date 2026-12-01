from __future__ import annotations

from caselab_core.io_port import application_io as io_fs
import json
import hashlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

SUPPORTED_SCHEMA_VERSION = 1
DEFAULT_SHAPES = {
    "rect", "rounded", "circle", "oval", "slot", "hexagon", "cross", "keyhole",
    "trapezoid", "db9", "custom_db9", "polygon", "compound"
}

@dataclass(slots=True)
class PresetPluginIssue:
    path: str
    code: str
    message: str
    preset_id: str = ""

@dataclass(slots=True)
class PresetPluginScanResult:
    presets: dict[str, dict[str, Any]] = field(default_factory=dict)
    sources: dict[str, str] = field(default_factory=dict)
    issues: list[PresetPluginIssue] = field(default_factory=list)
    files_scanned: int = 0
    files_loaded: int = 0

    @property
    def accepted_count(self) -> int:
        return len(self.presets)

    @property
    def rejected_count(self) -> int:
        return len(self.issues)

class PresetPluginManager:
    """Bezpieczny, deklaratywny system pluginów presetów USER w JSON.

    Nie importuje plików Python i nie wykonuje kodu użytkownika. Każdy plik jest
    walidowany, a błędny plugin zostaje pominięty bez zatrzymywania aplikacji.
    """
    def __init__(self, user_dir: Path, allowed_shapes: Iterable[str] | None = None):
        self.user_dir = Path(user_dir)
        self.allowed_shapes = set(allowed_shapes or DEFAULT_SHAPES)
        self._cache: dict[str, tuple[int, int, str, dict[str, dict[str, Any]]]] = {}
        self.last_scan = PresetPluginScanResult()

    def ensure_layout(self) -> None:
        io_fs.ensure_directory(self.user_dir, parents=True, exist_ok=True)
        readme = self.user_dir / 'README_PRESET_PLUGINS.txt'
        if not readme.exists():
            io_fs.save_text(readme, 'CaseLab 3D — presety USER jako pluginy JSON\n\nKażdy plik *.json może zawierać pojedynczy obiekt presetu albo obiekt z polem "presets".\nProgram nie wykonuje kodu Python z tego katalogu.\nBłędne pliki są pomijane i widoczne w raporcie Presety odrzucone.\n', encoding='utf-8')

    def _fingerprint(self, path: Path) -> tuple[int, int, str]:
        stat = path.stat()
        raw = path.read_bytes()
        return stat.st_mtime_ns, stat.st_size, hashlib.sha256(raw).hexdigest()

    def _normalise_document(self, path: Path, raw: Any) -> list[tuple[str, dict[str, Any]]]:
        if not isinstance(raw, dict):
            raise ValueError('Główny dokument JSON musi być obiektem.')
        schema = int(raw.get('schema_version', SUPPORTED_SCHEMA_VERSION) or SUPPORTED_SCHEMA_VERSION)
        if schema != SUPPORTED_SCHEMA_VERSION:
            raise ValueError(f'Nieobsługiwana wersja schematu: {schema}.')
        if isinstance(raw.get('presets'), dict):
            return [(str(k), v) for k, v in raw['presets'].items()]
        if 'id' in raw or 'name' in raw or 'type' in raw or 'hole' in raw or 'elements' in raw:
            pid = str(raw.get('id') or path.stem)
            return [(pid, raw)]
        # Zgodność ze starym eksportem: {"Nazwa": {definicja}, ...}
        return [(str(k), v) for k, v in raw.items()]

    @staticmethod
    def _clean_string_list(value: Any) -> list[str]:
        if value is None:
            return []
        if not isinstance(value, list):
            raise ValueError('Pole listowe musi być tablicą JSON.')
        return [str(x).strip() for x in value if str(x).strip()]

    @staticmethod
    def _positive_number(value: Any, label: str, allow_zero: bool = False) -> float:
        try:
            number = float(value)
        except Exception as exc:
            raise ValueError(f'{label} nie jest liczbą.') from exc
        if allow_zero:
            if number < 0:
                raise ValueError(f'{label} nie może być ujemne.')
        elif number <= 0:
            raise ValueError(f'{label} musi być większe od 0.')
        return number

    def _normalise_child(self, child: Any, index: int) -> dict[str, Any]:
        if not isinstance(child, dict):
            raise ValueError(f'Element {index + 1} presetu złożonego nie jest obiektem.')
        item = dict(child)
        shape = str(item.get('type') or item.get('shape') or 'rect').strip().lower()
        if shape not in self.allowed_shapes - {'compound'}:
            raise ValueError(f'Element {index + 1}: nieobsługiwany typ {shape}.')
        item['type'] = shape
        item.setdefault('role', f'element_{index + 1}')
        for key in ('x', 'y', 'z', 'dx', 'dy', 'dz'):
            if key in item:
                item[key] = float(item[key])
        if shape == 'circle':
            diameter = item.get('d', item.get('diameter', item.get('w', item.get('h', 0))))
            diameter = self._positive_number(diameter, f'Element {index + 1}: średnica')
            item['w'] = item['h'] = diameter
        else:
            item['w'] = self._positive_number(item.get('w', item.get('width', 0)), f'Element {index + 1}: W')
            item['h'] = self._positive_number(item.get('h', item.get('height', 0)), f'Element {index + 1}: H')
        item['radius'] = self._positive_number(item.get('radius', 0), f'Element {index + 1}: promień', allow_zero=True)
        return item

    def validate_preset(self, plugin_id: str, raw: Any, path: Path) -> tuple[str, dict[str, Any]]:
        if not isinstance(raw, dict):
            raise ValueError('Definicja presetu nie jest obiektem.')
        data = dict(raw)
        plugin_id = str(data.get('id') or plugin_id or path.stem).strip()
        if not plugin_id:
            raise ValueError('Brak identyfikatora presetu.')
        name = str(data.get('name') or plugin_id).strip()
        if not name:
            raise ValueError('Brak nazwy presetu.')

        # Nowy deklaratywny format może zawierać hole/elements.
        if isinstance(data.get('hole'), dict):
            merged = dict(data['hole'])
            for key in ('note','category','subcategory','tags','recommended_walls','recommended_surfaces','library_pack'):
                if key in data:
                    merged[key] = data[key]
            data = merged
        if isinstance(data.get('elements'), list) and 'children' not in data:
            data['children'] = data['elements']
            data['type'] = 'compound'

        preset_type = str(data.get('type') or data.get('shape') or 'rect').strip().lower()
        if preset_type not in self.allowed_shapes:
            raise ValueError(f'Nieobsługiwany typ otworu: {preset_type}.')

        result: dict[str, Any] = {
            'name': name,
            'type': preset_type,
            'note': str(data.get('note') or 'Preset użytkownika z pluginu JSON.'),
            'category': str(data.get('category') or 'Użytkownika'),
            'subcategory': str(data.get('subcategory') or 'Pluginy USER'),
            'tags': self._clean_string_list(data.get('tags')),
            'recommended_walls': self._clean_string_list(data.get('recommended_walls', data.get('recommended_surfaces'))),
            'library_pack': str(data.get('library_pack') or 'USER PLUGIN'),
            # W1745A: plugin_id jest naturalnym stabilnym ID definicji.
            'preset_id': str(data.get('preset_id') or f'clpreset:plugin:{plugin_id}'),
            '_plugin_id': plugin_id,
            '_plugin_path': str(path),
        }
        if preset_type == 'compound':
            children = data.get('children')
            if not isinstance(children, list) or not children:
                raise ValueError('Preset złożony nie zawiera elementów.')
            result['children'] = [self._normalise_child(ch, i) for i, ch in enumerate(children)]
            result['w'] = self._positive_number(data.get('w', data.get('width', 10)), 'W')
            result['h'] = self._positive_number(data.get('h', data.get('height', 5)), 'H')
            result['radius'] = self._positive_number(data.get('radius', 0), 'Promień', allow_zero=True)
        else:
            if preset_type == 'circle':
                diameter = data.get('d', data.get('diameter', data.get('w', data.get('h', 0))))
                diameter = self._positive_number(diameter, 'Średnica')
                result['w'] = result['h'] = diameter
            else:
                result['w'] = self._positive_number(data.get('w', data.get('width', 0)), 'W')
                result['h'] = self._positive_number(data.get('h', data.get('height', 0)), 'H')
            result['radius'] = self._positive_number(data.get('radius', 0), 'Promień', allow_zero=True)
        return f'USER: {name}', result

    def _load_file(self, path: Path) -> dict[str, dict[str, Any]]:
        mtime, size, digest = self._fingerprint(path)
        cached = self._cache.get(str(path))
        if cached and cached[:3] == (mtime, size, digest):
            return {k: dict(v) for k, v in cached[3].items()}
        raw = json.loads(path.read_text(encoding='utf-8'))
        entries = self._normalise_document(path, raw)
        loaded: dict[str, dict[str, Any]] = {}
        for plugin_id, preset in entries:
            key, value = self.validate_preset(plugin_id, preset, path)
            if key in loaded:
                raise ValueError(f'Powtórzona nazwa presetu w pliku: {key}.')
            loaded[key] = value
        self._cache[str(path)] = (mtime, size, digest, loaded)
        return {k: dict(v) for k, v in loaded.items()}

    def scan(self) -> PresetPluginScanResult:
        self.ensure_layout()
        result = PresetPluginScanResult()
        for path in sorted(self.user_dir.glob('*.json'), key=lambda p: p.name.lower()):
            if path.name.startswith('_'):
                continue
            result.files_scanned += 1
            try:
                loaded = self._load_file(path)
                for key, preset in loaded.items():
                    if key in result.presets:
                        result.issues.append(PresetPluginIssue(str(path), 'DUPLICATE_NAME', f'Powtórzona nazwa: {key}', key))
                        continue
                    result.presets[key] = preset
                    result.sources[key] = str(path)
                result.files_loaded += 1
            except Exception as exc:
                result.issues.append(PresetPluginIssue(str(path), 'INVALID_PLUGIN', str(exc)))
        self.last_scan = result
        return result

    def invalidate(self) -> None:
        self._cache.clear()

    def write_rejected_report(self, path: Path) -> Path:
        path = Path(path)
        lines = ['CaseLab 3D — odrzucone pluginy presetów', '=' * 52, '']
        if not self.last_scan.issues:
            lines.append('Brak odrzuconych pluginów.')
        else:
            for issue in self.last_scan.issues:
                lines.extend([f'Plik: {issue.path}', f'Kod: {issue.code}', f'Preset: {issue.preset_id or "-"}', f'Błąd: {issue.message}', ''])
        io_fs.save_text(path, '\n'.join(lines), encoding='utf-8')
        return path

    def diagnostics(self) -> dict[str, Any]:
        return {
            'user_dir': str(self.user_dir),
            'files_scanned': self.last_scan.files_scanned,
            'files_loaded': self.last_scan.files_loaded,
            'accepted': self.last_scan.accepted_count,
            'rejected': self.last_scan.rejected_count,
            'cache_entries': len(self._cache),
        }
