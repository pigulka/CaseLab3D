from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from caselab_core.project_repository import ProjectRepository
from caselab_core.text_aliases import merge_text_aliases
from caselab_web_server import generate_full_scad


def make_text(text='Z158 NAPIS', *, ident='txt_z158'):
    return {
        'id': ident,
        'name': text,
        'text': text,
        'wall': 'front',
        'mode': 'raised',
        'x': 0.0,
        'y': 0.0,
        'z': 12.0,
        'size': 5.0,
        'depth': 0.8,
        'rotate': 0.0,
        'font': 'Liberation Sans',
        'align': 'center',
        'enabled': True,
        'locked': False,
    }


# Najważniejsza regresja: puste `texts` nie może zasłaniać `text_items`.
legacy = {'texts': [], 'text_items': [make_text()]}
merged = merge_text_aliases(legacy)
assert len(merged) == 1 and merged[0]['text'] == 'Z158 NAPIS'

migrated = ProjectRepository().migrate_project_dict(legacy)
assert len(migrated['texts']) == 1
assert len(migrated['text_items']) == 1
assert migrated['texts'][0]['id'] == 'txt_z158'
assert migrated['text_items'][0]['id'] == 'txt_z158'

# Dwie aliasowe kopie o tym samym ID nie mogą tworzyć dwóch napisów.
dupe = {
    'texts': [make_text('STARY')],
    'text_items': [{**make_text('NOWY'), 'custom': 'desktop'}],
}
merged = merge_text_aliases(dupe)
assert len(merged) == 1
assert merged[0]['text'] == 'NOWY'  # desktopowy text_items ma pierwszeństwo
assert merged[0]['custom'] == 'desktop'

# Test pełnego toru WEB -> migracja projektu -> generator SCAD.
template = json.loads((ROOT / 'PRZYKLAD_PELNEGO_PROJEKTU_CASELAB.json').read_text(encoding='utf-8'))
template['texts'] = []
template['text_items'] = [make_text('ALIAS FRONT')]
scad = generate_full_scad(template, 'body')
assert '// tekst: ALIAS FRONT / raised' in scad
assert 'text_raised_front_back("ALIAS FRONT"' in scad

print('Z158 text alias merge + full SCAD generation PASS')
