"""End-to-end verification tests for Shop Jig 002: Zero-Day Strike (7x7 Battleship x Minesweeper)."""
from __future__ import annotations

import xml.etree.ElementTree as ET

from cyberdeck.cli import build_readme_game_section, parse_issue_command, render_cell_button
from cyberdeck.engine import (
    CHAIN_SPECS,
    GRID_SIZE,
    _decode_chains,
    apply_command,
    coord_to_rc,
    get_chains_status,
    new_game_state,
    rc_to_coord,
)
from cyberdeck.ui_bridge import render_board_and_alt


def test_cell_button_symbols():
    assert render_cell_button("o/r", "A1", {"kind": "sunk"}, 1, 1, True) == "🛡️"
    assert render_cell_button("o/r", "A1", {"kind": "hit"}, 1, 1, True) == "🐞"
    assert render_cell_button("o/r", "A1", {"kind": "miss", "adj": 0}, 1, 1, True) == "·"
    assert render_cell_button("o/r", "A1", {"kind": "miss", "adj": 3}, 1, 1, True) == "`3`"


def test_fleet_generation_across_20_runs():
    for run_num in range(1, 21):
        state = new_game_state(run_number=run_num, starter="tester")
        chains = _decode_chains(state["fleet_blob"], run_num)
        assert len(chains) == 4
        all_cells = [c for ch in chains for c in ch["cells"]]
        assert len(all_cells) == 11
        assert len(set(all_cells)) == 11, "Overlapping exploit chains!"
        # Boot cascade must never reveal a vulnerability cell
        for coord in state["revealed"]:
            assert coord not in all_cells


def test_minesweeper_numbers_sonar_and_full_board_clear():
    state = new_game_state(run_number=1, starter="FantasticRo")
    chains = _decode_chains(state["fleet_blob"], 1)
    vuln_coords = {c for ch in chains for c in ch["cells"]}

    # Fire SONAR ping first: guaranteed hit!
    ok_s, msg_s = apply_command(state, "SONAR", actor="op1")
    assert ok_s, msg_s
    assert state["hits"] == 1
    assert state["sonar_left"] == 0
    assert "🐞" in build_readme_game_section(state)

    # Second SONAR must be rejected
    ok_s2, _ = apply_command(state, "SONAR", actor="op1")
    assert not ok_s2

    # Probe one guaranteed miss cell that isn't revealed yet
    unprobed_misses = [
        rc_to_coord(r, c)
        for r in range(GRID_SIZE)
        for c in range(GRID_SIZE)
        if rc_to_coord(r, c) not in vuln_coords and rc_to_coord(r, c) not in state["revealed"]
    ]
    if unprobed_misses:
        m_coord = unprobed_misses[0]
        ok_m, _ = apply_command(state, m_coord, actor="op2")
        assert ok_m
        assert state["revealed"][m_coord]["kind"] == "miss"

    # Sink all 4 chains one segment at a time and check SVG validity each step
    for ch in chains:
        for cell in ch["cells"]:
            if cell not in state["revealed"]:
                ok_h, msg_h = apply_command(state, cell, actor="FantasticRo")
                assert ok_h, msg_h
                svg, alt = render_board_and_alt(state)
                root = ET.fromstring(svg)
                assert root.tag.endswith("svg")
                assert root.get("width") == "860"
                assert "<script" not in svg.lower()
                assert alt.startswith("Zero-Day Strike board #001:")
        assert ch["id"] in state["sunk_chains"]
        assert ch["module"] in state["modules"]

    assert state["status"] == "CLEARED"
    assert len(state["modules"]) == 4
    assert len(state["revealed"]) == 49  # Full board revealed upon clear

    pub = get_chains_status(state)
    assert all(p["sunk"] for p in pub)

    readme_md = build_readme_game_section(state)
    assert "\u2014" not in readme_md
    assert '<img src="./cyberdeck/boards/' in readme_md
    assert 'width="860"' in readme_md
    assert "🛡️" in readme_md
    assert "DEPLOY NEXT SECTOR BOARD" in readme_md

    # Deploy next board (#002)
    ok_new, _ = apply_command(state, "NEW", actor="visitor")
    assert ok_new
    assert state["run"] == 2
    assert state["status"] == "HUNTING"


def test_issue_title_parser():
    assert parse_issue_command("cyberdeck|D4|1|2") == "D4"
    assert parse_issue_command("strike|a7|3|11") == "A7"
    assert parse_issue_command("CYBERDECK|SONAR|1|1") == "SONAR"
    assert parse_issue_command("cyberdeck|NEW") == "NEW"
    assert parse_issue_command("unrelated issue") is None
    assert coord_to_rc("A1") == (0, 0)
    assert coord_to_rc("G7") == (6, 6)
    assert coord_to_rc("H8") is None


if __name__ == "__main__":
    test_cell_button_symbols()
    test_fleet_generation_across_20_runs()
    test_minesweeper_numbers_sonar_and_full_board_clear()
    test_issue_title_parser()
    print("ALL ZERO-DAY STRIKE TESTS PASSED!")
