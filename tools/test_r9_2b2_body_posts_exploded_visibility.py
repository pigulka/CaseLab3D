"""R9.2B2 — fast Mini3D BODY-post visibility parity in exploded view."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "web" / "live_viewer.js").read_text(encoding="utf-8")


def test_fast_webgl_draws_body_posts_in_exploded_view():
    assert "['interior','cutaway','fitcheck','exploded'].includes(mode)" in SOURCE


def test_body_posts_still_require_body_posts_flag_and_posts_visibility():
    assert "showInternalBodyPosts&&vis.posts!==false&&p.body_posts&&bodyOn" in SOURCE


def test_fast_body_posts_use_project_post_coordinates():
    assert "this.num(p,'post_'+q+'_x')" in SOURCE
    assert "this.num(p,'post_'+q+'_y')" in SOURCE
