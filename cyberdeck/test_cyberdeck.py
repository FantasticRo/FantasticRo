"""End-to-end verification tests for Cyberdeck Vulnerability Run."""
from __future__ import annotations

import xml.etree.ElementTree as ET
from collections import deque

from cyberdeck.cli import build_readme_game_section, parse_issue_command
from cyberdeck.engine import (
    MODULES_ORDER,
    SECTOR_MAPS,
    apply_command,
    build_sector_state,
    get_valid_commands,
    new_game_state,
)
from cyberdeck.render_svg import render_board_svg
from cyberdeck.sprites import SPRITES


def _bfs_path(grid: list[list[str]], start: tuple[int, int], goal: tuple[int, int], pass_firewall: bool = False) -> list[str] | None:
    q = deque([(start[0], start[1], [])])
    seen = {start}
    dirs = [("N", 0, -1), ("S", 0, 1), ("E", 1, 0), ("W", -1, 0)]
    while q:
        x, y, path = q.popleft()
        if (x, y) == goal:
            return path
        for name, dx, dy in dirs:
            nx, ny = x + dx, y + dy
            if not (0 <= nx < 9 and 0 <= ny < 9) or (nx, ny) in seen:
                continue
            cell = grid[ny][nx]
            if cell == "#":
                continue
            if cell == "F" and not pass_firewall:
                continue
            seen.add((nx, ny))
            q.append((nx, ny, path + [name]))
    return None


def test_sprites_are_16x16():
    for name, rows in SPRITES.items():
        assert len(rows) == 16, f"{name} has {len(rows)} rows"
        for r in rows:
            assert len(r) == 16, f"{name} row '{r}' len != 16"


def test_all_sectors_solvable_and_connected():
    for sec_num in (1, 2, 3, 4):
        sec = build_sector_state(sec_num)
        grid = sec["grid"]
        start = (sec["px"], sec["py"])

        # Find module cache
        mod_coords = [tuple(map(int, k.split(","))) for k, kind in sec["caches"].items() if kind == "module"]
        assert len(mod_coords) == 1, f"Sector {sec_num} missing module cache"
        path_to_mod = _bfs_path(grid, start, mod_coords[0], pass_firewall=False)
        assert path_to_mod is not None, f"Sector {sec_num} module unreachable before firewall"

        # Find exit X
        exits = [(x, y) for y in range(9) for x in range(9) if grid[y][x] == "X"]
        assert len(exits) == 1, f"Sector {sec_num} missing exit X"
        path_to_exit = _bfs_path(grid, mod_coords[0], exits[0], pass_firewall=True)
        assert path_to_exit is not None, f"Sector {sec_num} exit unreachable from module after firewall open"


def test_full_4_sector_victory_and_svg_validity():
    state = new_game_state(run_number=1, starter="FantasticRo")

    for expected_sec in (1, 2, 3, 4):
        assert state["sector"] == expected_sec
        assert state["status"] == "PLAYING"

        # Test SCAN works
        ok, _ = apply_command(state, "SCAN", actor="tester")
        assert ok

        # Navigate to module cache (stepping-patching any active vulns in the way if needed)
        mod_key = next(k for k, kind in state["caches"].items() if kind == "module")
        mx, my = map(int, mod_key.split(","))
        steps = _bfs_path(state["grid"], (state["px"], state["py"]), (mx, my), pass_firewall=False)
        assert steps is not None
        for d in steps:
            # Ensure we have PTCH or EXPLOIT if next tile has active vuln
            dx, dy = {"N": (0, -1), "S": (0, 1), "E": (1, 0), "W": (-1, 0)}[d]
            t_key = f"{state['px'] + dx},{state['py'] + dy}"
            if t_key in state["vulns"] and state["vulns"][t_key]["status"] == "active" and state["ptch"] == 0:
                ok_e, _ = apply_command(state, "EXPLOIT", actor="tester")
                assert ok_e
            ok_m, msg = apply_command(state, d, actor="tester")
            assert ok_m, msg

        assert MODULES_ORDER[expected_sec - 1] in state["modules"]
        assert state["firewall_open"] is True

        # Navigate from module cache to exit X
        ex, ey = next((x, y) for y in range(9) for x in range(9) if state["grid"][y][x] == "X")
        exit_steps = _bfs_path(state["grid"], (state["px"], state["py"]), (ex, ey), pass_firewall=True)
        assert exit_steps is not None
        for d in exit_steps:
            dx, dy = {"N": (0, -1), "S": (0, 1), "E": (1, 0), "W": (-1, 0)}[d]
            t_key = f"{state['px'] + dx},{state['py'] + dy}"
            if t_key in state["vulns"] and state["vulns"][t_key]["status"] == "active" and state["ptch"] == 0:
                if state["cmp"] < 15:
                    state["cmp"] = 25
                ok_e, _ = apply_command(state, "EXPLOIT", actor="tester")
                assert ok_e
            ok_m, msg = apply_command(state, d, actor="tester")
            assert ok_m, msg

        # Verify SVG is valid XML on every sector transition
        svg = render_board_svg(state)
        root = ET.fromstring(svg)
        assert root.tag.endswith("svg")
        assert "<script" not in svg.lower()

    assert state["status"] == "VICTORY"
    assert state["modules"] == ["BUS", "NPU", "KEY", "SHELL"]
    valid_after = get_valid_commands(state)
    assert valid_after["NEW"] is True
    assert valid_after["N"] is False

    readme_sec = build_readme_game_section(state)
    assert "— " not in readme_sec and "—" not in readme_sec
    assert "[NEW RUN]" in readme_sec


def test_issue_parser_and_snap_rollback():
    assert parse_issue_command("cyberdeck|N|1|1") == "N"
    assert parse_issue_command("CYBERDECK|exploit|12|44") == "EXPLOIT"
    assert parse_issue_command("cyberdeck|SCAN") == "SCAN"
    assert parse_issue_command("random bug report") is None

    state = new_game_state(run_number=1, starter="FantasticRo")
    ok, _ = apply_command(state, "S", actor="op1")
    assert ok
    assert (state["px"], state["py"]) == (1, 2)
    ok_snap, _ = apply_command(state, "SNAP", actor="op1")
    assert ok_snap
    assert (state["px"], state["py"]) == (1, 1)


if __name__ == "__main__":
    test_sprites_are_16x16()
    test_all_sectors_solvable_and_connected()
    test_full_4_sector_victory_and_svg_validity()
    test_issue_parser_and_snap_rollback()
    print("ALL CYBERDECK TESTS PASSED!")
