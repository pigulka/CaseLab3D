"""R9.3A — display-generation workflow consolidation contract.

This stage is intentionally UI/workflow-only: it must reuse the existing
project flags and geometry fields instead of introducing a second display
model.  The checks below protect the one-path TFT workflow and the removal of
the duplicate quick editor from the visible UI.
"""
from __future__ import annotations

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "caselab_ui" / "tabs" / "case_lid_tabs.py").read_text(encoding="utf-8")


def test_display_workflow_has_selection_and_generation_steps() -> None:
    # R9 Studio uprościł nagłówek sekcji 1 do "Wyświetlacz", ale sam kontrakt
    # wyboru modelu/miejsca/montażu pozostał ten sam. Nie wiążemy testu z
    # historycznym tekstem nagłówka, tylko z rzeczywistymi kontrolkami.
    assert 'tft_parent, text="Wyświetlacz"' in SOURCE
    assert 'self.tft_present_check' in SOURCE
    assert 'self.tft_location_combo' in SOURCE
    assert 'self.tft_model_combo' in SOURCE
    assert 'self.tft_lid_type_combo' in SOURCE
    assert 'TFT — 2. CO GENEROWAĆ' in SOURCE
    assert 'TFT — 3. WYMIARY I POZYCJA' in SOURCE
    assert 'GENERUJ / DOPASUJ Z WYBRANEGO MODELU' in SOURCE


def test_generation_checkboxes_reuse_canonical_project_flags() -> None:
    assert 'variable=self.lid_display_posts_enabled_var' in SOURCE
    assert 'variable=self.lid_display_clamp_enabled_var' in SOURCE
    assert 'variable=self.lid_display_bezel_enabled_var' in SOURCE
    assert 'Okno + kieszeń modułu TFT' in SOURCE


def test_duplicate_z48_editor_is_hidden_and_lid_inside_is_moving_only() -> None:
    marker = 'self.z48_tft_pocket_quick_frame.grid_remove()'
    assert marker in SOURCE
    assert 'show_inside_editor = present and lid_here and moving' in SOURCE
    assert 'self.z47_parametric_tft_pocket_check.grid_remove()' in SOURCE


def test_alignment_helpers_share_window_center_without_touching_zero_degree_receiver() -> None:
    start = SOURCE.index('def _align_tft_to_window():')
    end = SOURCE.index('def _center_tft_assembly():', start)
    block = SOURCE[start:end]
    for key in (
        'lid_display_frame_x', 'lid_display_frame_y',
        'lid_display_posts_x', 'lid_display_posts_y',
        'lid_display_bezel_x', 'lid_display_bezel_y',
    ):
        assert key in block
    assert 'lid_inside_tft_zero_x' not in block
    assert 'lid_inside_tft_zero_y' not in block


def test_moving_tft_disables_fixed_only_clamp_and_bezel_choices() -> None:
    assert 'fixed_state = "disabled" if moving else "normal"' in SOURCE
    assert 'self.tft_generate_clamp_check.configure(state=fixed_state)' in SOURCE
    assert 'self.tft_generate_bezel_check.configure(state=fixed_state)' in SOURCE
