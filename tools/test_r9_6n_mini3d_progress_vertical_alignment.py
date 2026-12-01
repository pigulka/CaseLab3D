from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / 'web' / 'desktop_viewer.html').read_text(encoding='utf-8')


def _embedded_progress_rule() -> str:
    m = re.search(r'body\.embedded \.progress-panel\{([^}]*)\}', HTML)
    assert m, 'embedded progress-panel CSS rule missing'
    return m.group(1).replace(' ', '')


def test_progress_card_is_lifted_but_side_alignment_is_unchanged():
    rule = _embedded_progress_rule()
    assert 'left:7px' in rule
    assert 'right:7px' in rule
    assert 'bottom:24px' in rule
    assert 'bottom:7px' not in rule


def test_progress_card_geometry_is_still_compact():
    rule = _embedded_progress_rule()
    assert 'padding:6px7px5px' in rule
    assert 'border-radius:5px' in rule


def test_no_r96l_whole_app_transform_regression_returns():
    m = re.search(r'function applyEmbedScale\(raw,requestFit=false\)\{(.*?)\n\}', HTML, re.S)
    assert m, 'applyEmbedScale function missing'
    body = m.group(1)
    assert '.style.transform' not in body
    assert '.style.transformOrigin' not in body
    assert '.style.zoom' not in body


def test_progress_card_content_and_all_visibility_controls_remain_present():
    assert 'Generowanie modelu do druku' in HTML
    labels = [
        'BODY', 'LID', 'PCB', 'TFT', 'Ramka', 'Słupki', 'Light-pipe',
        'Model do druku', 'Panele', 'LiPo', 'Klapka dolna'
    ]
    for label in labels:
        assert label in HTML, f'missing Mini3D control: {label}'
