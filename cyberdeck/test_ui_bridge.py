from __future__ import annotations

import subprocess
import xml.etree.ElementTree as ET

import pytest

from cyberdeck.engine import new_game_state
from cyberdeck.ui_bridge import RENDER_MJS, render_board_and_alt

UI = RENDER_MJS.parent


def _norm(s: str) -> str:
    return s.replace("\r\n", "\n")


@pytest.mark.parametrize("name", ["fresh", "midgame"])
def test_node_matches_examples(name):
    out = subprocess.run(
        ["node", str(RENDER_MJS), str(UI / "states" / f"{name}.json")],
        capture_output=True, encoding="utf-8", check=True,
    ).stdout
    expected = (UI / "examples" / f"{name}.svg").read_text(encoding="utf-8")
    assert _norm(out) == _norm(expected)


def test_bridge_fresh_board():
    svg, alt = render_board_and_alt(new_game_state(1))
    root = ET.fromstring(svg)
    assert root.get("width") == "860"
    assert root.get("height") == "512"
    assert "data:font/woff2;base64," in svg
    assert "@keyframes" in svg
    assert "<script" not in svg
    assert alt and alt.startswith("Zero-Day Strike board #001:")
    assert "\n" not in alt


def test_bridge_static_omits_keyframes():
    svg, _ = render_board_and_alt(new_game_state(1), static=True)
    assert "@keyframes" not in svg
    ET.fromstring(svg)
