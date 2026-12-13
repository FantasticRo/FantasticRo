"""
Deterministic Minesweeper + Battleship Hybrid Engine for Shop Jig 002: Zero-Day Strike.
- 7x7 Sector Grid (A1..G7, 49 nodes)
- 4 Hidden Multi-Tile Exploit Chains (11 total vuln segments):
  1. KERN-RCE  (4 tiles) -> Unlocks [SHELL]
  2. AUTH-BYP  (3 tiles) -> Unlocks [KEY]
  3. SQLI-WORM (2 tiles) -> Unlocks [NPU]
  4. SSRF-PIV  (2 tiles) -> Unlocks [BUS]
- Minesweeper + Battleship Hybrid Rules:
  * Clicking a hidden vuln segment = DIRECT HIT! (Amber/Crimson core).
    If that completes the entire chain = CHAIN SUNK & PATCHED! (All segments flip to
    Phosphor Green hardware modules and equip the corresponding Cyberdeck slot).
  * Clicking an empty cell = RADAR SWEEP! Reveals 8-neighbor adjacent vuln count (0-8).
    If count == 0, automatically flood-fills contiguous 0-zones + their numbered perimeter,
    clearing huge chunks of the board in a single click!
- Public State Safety:
  * Only deterministic salted SHA-256 board layout seeded from a secret repo salt or
    run-seed? Wait: since the repo is public, can we keep hidden coordinates private or
    obfuscated so casual README viewers don't spoil it, while keeping state.json deterministic?
    Yes! Storing base64/XOR-masked chain coordinates in state.json prevents accidental
    spoilers if someone glances at state.json, while staying 100% serverless!
"""
from __future__ import annotations

import base64
import hashlib
import json
import random
from collections import deque
from pathlib import Path
from typing import Any

from cyberdeck.ui_state import build_ui_payload, format_log_entry

ROWS = "ABCDEFG"
COLS = "1234567"
GRID_SIZE = 7

CHAIN_SPECS = [
    {"id": "KERN-RCE", "length": 4, "module": "SHELL"},
    {"id": "AUTH-BYP", "length": 3, "module": "KEY"},
    {"id": "SQLI-WORM", "length": 2, "module": "NPU"},
    {"id": "SSRF-PIV", "length": 2, "module": "BUS"},
]

MODULES_ORDER = ["BUS", "NPU", "KEY", "SHELL"]


def coord_to_rc(coord: str) -> tuple[int, int] | None:
    c = coord.strip().upper()
    if len(c) != 2 or c[0] not in ROWS or c[1] not in COLS:
        return None
    return ROWS.index(c[0]), COLS.index(c[1])


def rc_to_coord(r: int, c: int) -> str:
    return f"{ROWS[r]}{COLS[c]}"


def _encode_chains(chains: list[dict[str, Any]], run_number: int) -> str:
    raw = json.dumps(chains, separators=(",", ":")).encode("utf-8")
    mask = hashlib.sha256(f"jig002-run-{run_number}".encode("utf-8")).digest()
    xored = bytes(b ^ mask[i % len(mask)] for i, b in enumerate(raw))
    return base64.b64encode(xored).decode("ascii")


def _decode_chains(blob: str, run_number: int) -> list[dict[str, Any]]:
    xored = base64.b64decode(blob.encode("ascii"))
    mask = hashlib.sha256(f"jig002-run-{run_number}".encode("utf-8")).digest()
    raw = bytes(b ^ mask[i % len(mask)] for i, b in enumerate(xored))
    return json.loads(raw.decode("utf-8"))


def _generate_fleet(seed_val: int) -> list[dict[str, Any]]:
    """
    Place the 4 exploit chains (lengths 4, 3, 2, 2 = 11 cells) on the 7x7 grid.
    Prefers non-overlapping placements with slight spacing so 0-cascades exist
    and Minesweeper numbers are rich and deductive.
    """
    rng = random.Random(seed_val)

    for attempt in range(500):
        occupied: set[tuple[int, int]] = set()
        buffered: set[tuple[int, int]] = set()
        placed: list[dict[str, Any]] = []
        relax_buffer = attempt >= 120  # Try spaced ships first for juicy 0-cascades!

        ok_all = True
        for spec in CHAIN_SPECS:
            length = spec["length"]
            candidates: list[list[tuple[int, int]]] = []
            for horiz in (True, False):
                max_r = GRID_SIZE - (1 if horiz else length)
                max_c = GRID_SIZE - (length if horiz else 1)
                for r in range(max_r + 1):
                    for c in range(max_c + 1):
                        cells = [
                            (r + (0 if horiz else i), c + (i if horiz else 0))
                            for i in range(length)
                        ]
                        if any(pt in occupied for pt in cells):
                            continue
                        if not relax_buffer and any(pt in buffered for pt in cells):
                            continue
                        candidates.append(cells)

            if not candidates:
                ok_all = False
                break

            chosen = rng.choice(candidates)
            for r, c in chosen:
                occupied.add((r, c))
                # Orthogonal buffer keeps chains distinct while still allowing diagonal number overlaps
                for dr, dc in ((0, 0), (-1, 0), (1, 0), (0, -1), (0, 1)):
                    buffered.add((r + dr, c + dc))

            placed.append({
                "id": spec["id"],
                "length": length,
                "module": spec["module"],
                "cells": [rc_to_coord(r, c) for r, c in chosen],
            })

        if ok_all and len(placed) == len(CHAIN_SPECS):
            return placed

    raise RuntimeError("Failed to place exploit chains on 7x7 grid")


def _vuln_set(chains: list[dict[str, Any]]) -> set[tuple[int, int]]:
    out: set[tuple[int, int]] = set()
    for ch in chains:
        for coord in ch["cells"]:
            rc = coord_to_rc(coord)
            if rc:
                out.add(rc)
    return out


def _adj_vuln_count(r: int, c: int, vulns: set[tuple[int, int]]) -> int:
    cnt = 0
    for dr in (-1, 0, 1):
        for dc in (-1, 0, 1):
            if dr == 0 and dc == 0:
                continue
            if (r + dr, c + dc) in vulns:
                cnt += 1
    return cnt


def _flood_reveal_zeros(
    start_r: int,
    start_c: int,
    vulns: set[tuple[int, int]],
    revealed: dict[str, Any],
) -> int:
    """
    Standard Minesweeper BFS cascade from a 0-count cell:
    reveals contiguous 0-cells and their immediate numbered boundary (never revealing vulns).
    Returns total newly revealed clean cells.
    """
    q = deque([(start_r, start_c)])
    newly_opened = 0

    while q:
        r, c = q.popleft()
        coord = rc_to_coord(r, c)
        if coord in revealed or (r, c) in vulns:
            continue

        adj = _adj_vuln_count(r, c, vulns)
        revealed[coord] = {"kind": "miss", "adj": adj}
        newly_opened += 1

        if adj == 0:
            for dr in (-1, 0, 1):
                for dc in (-1, 0, 1):
                    if dr == 0 and dc == 0:
                        continue
                    nr, nc = r + dr, c + dc
                    if 0 <= nr < GRID_SIZE and 0 <= nc < GRID_SIZE:
                        n_coord = rc_to_coord(nr, nc)
                        if n_coord not in revealed and (nr, nc) not in vulns:
                            q.append((nr, nc))

    return newly_opened


def new_game_state(
    run_number: int = 1,
    leaderboard: dict[str, dict[str, int]] | None = None,
    recent_moves: list[dict[str, str]] | None = None,
    starter: str = "SYSTEM",
    seed_override: int | None = None,
) -> dict[str, Any]:
    seed_val = seed_override if seed_override is not None else (run_number * 7919 + 202612)
    chains = _generate_fleet(seed_val)
    vulns = _vuln_set(chains)

    # Auto-open one guaranteed 0-adjacent corner/edge cell at the start of every run
    # so visitors immediately see Minesweeper numbers on Turn 1 and have a deduction foothold!
    revealed: dict[str, Any] = {}
    zero_starts = [
        (r, c)
        for r in range(GRID_SIZE)
        for c in range(GRID_SIZE)
        if (r, c) not in vulns and _adj_vuln_count(r, c, vulns) == 0
    ]
    ui_log = [format_log_entry(0, "system", None, "online", f"board #{run_number:03d} armed")]
    opening_note = "4 EXPLOIT CHAINS (11 SEGMENTS) DETECTED IN SECTOR."
    if zero_starts:
        rng = random.Random(seed_val ^ 0x5A5A)
        sr, sc = rng.choice(zero_starts)
        opened = _flood_reveal_zeros(sr, sc, vulns, revealed)
        ui_log.append(
            format_log_entry(
                0, "system", rc_to_coord(sr, sc), "boot", f"{opened} safe cells cleared"
            )
        )
        opening_note = f"BOOT SCAN @ {rc_to_coord(sr, sc)} CLEARED {opened} SAFE NODES."

    return {
        "game": "zero-day-strike",
        "run": run_number,
        "turn": 1,
        "status": "HUNTING",  # HUNTING | CLEARED
        "shots": 0,
        "hits": 0,
        "total_segments": sum(s["length"] for s in CHAIN_SPECS),
        "sunk_chains": [],       # e.g. ["SSRF-PIV", ...]
        "modules": [],           # e.g. ["BUS", "NPU", "KEY", "SHELL"]
        "sonar_left": 1,         # 1 tactical SONAR ping per run
        "revealed": revealed,    # coord -> {"kind": "miss", "adj": N} | {"kind": "hit", "chain": id}
        "last_coord": "",
        "last_actor": starter.lstrip("@") or "SYSTEM",
        "fleet_blob": _encode_chains(chains, run_number),
        "log": [
            f"BOARD #{run_number:03d} ONLINE: 7X7 ZERO-DAY STRIKE.",
            opening_note,
            "CLICK ANY COORDINATE BELOW TO FIRE A PROBE!",
        ],
        "ui_log": ui_log[-6:],
        "recent_moves": recent_moves or [],
        "leaderboard": leaderboard or {},
    }


def _normalize_leaderboard(raw_lb: dict[str, Any]) -> dict[str, dict[str, int]]:
    """Upgrade legacy int leaderboard entries cleanly to {hits, patches, probes}."""
    out: dict[str, dict[str, int]] = {}
    for user, val in (raw_lb or {}).items():
        if isinstance(val, int):
            out[user] = {"hits": 0, "sinks": 0, "probes": val}
        elif isinstance(val, dict):
            out[user] = {
                "hits": int(val.get("hits", 0)),
                "sinks": int(val.get("sinks", 0)),
                "probes": int(val.get("probes", 0)),
            }
    return out


def _append_log(state: dict[str, Any], msg: str) -> None:
    state["log"].append(msg.upper())
    state["log"] = state["log"][-3:]


def _append_ui_log(state: dict[str, Any], entry: dict[str, Any]) -> None:
    state["ui_log"] = (list(state.get("ui_log") or []) + [entry])[-6:]


def get_chains_status(state: dict[str, Any]) -> list[dict[str, Any]]:
    """
    Return public status of the 4 chains (without leaking unhit coordinates while HUNTING).
    """
    chains = _decode_chains(state["fleet_blob"], int(state["run"]))
    revealed = state["revealed"]
    result: list[dict[str, Any]] = []
    for ch in chains:
        hits_on_chain = sum(
            1 for c in ch["cells"] if revealed.get(c, {}).get("kind") in ("hit", "sunk")
        )
        is_sunk = ch["id"] in state["sunk_chains"]
        result.append({
            "id": ch["id"],
            "length": ch["length"],
            "module": ch["module"],
            "hits": hits_on_chain,
            "sunk": is_sunk,
            "cells": ch["cells"] if is_sunk or state["status"] != "HUNTING" else [],
        })
    return result


def apply_command(
    state: dict[str, Any],
    cmd: str,
    actor: str = "anon",
) -> tuple[bool, str]:
    """
    Execute `<COORD>` (e.g. `D4`), `SONAR`, or `NEW`.
    """
    if state.get("game") != "zero-day-strike":
        fresh = new_game_state(run_number=int(state.get("run", 1)), starter=actor)
        state.clear()
        state.update(fresh)

    cmd = cmd.strip().upper()
    clean_actor = actor.strip().lstrip("@") or "anon"

    if cmd == "NEW":
        if state["status"] == "HUNTING" and clean_actor.lower() != "fantasticro":
            return False, "Sector hunt still active! Patch all 4 exploit chains first."
        next_run = int(state.get("run", 1)) + 1
        fresh = new_game_state(
            run_number=next_run,
            leaderboard=_normalize_leaderboard(state.get("leaderboard", {})),
            recent_moves=state.get("recent_moves", []),
            starter=clean_actor,
        )
        state.clear()
        state.update(fresh)
        return True, f"DEPLOYED BOARD #{next_run:03d}"

    if state["status"] != "HUNTING":
        return False, f"Board #{state['run']:03d} is CLEARED! Click [NEW BOARD] to deploy next sector."

    chains = _decode_chains(state["fleet_blob"], int(state["run"]))
    vulns = _vuln_set(chains)
    coord_to_chain = {c: ch for ch in chains for c in ch["cells"]}
    revealed: dict[str, Any] = state["revealed"]

    is_hit = False
    is_sink = False
    action_summary = ""

    if cmd == "SONAR":
        if int(state.get("sonar_left", 0)) <= 0:
            return False, "SONAR charge already expended on this board."
        unhit_vulns = [
            c for ch in chains for c in ch["cells"] if c not in revealed
        ]
        if not unhit_vulns:
            return False, "No hidden vulnerabilities remaining."
        # Deterministic choice based on turn + run
        rng = random.Random(int(state["run"]) * 131 + int(state["turn"]))
        target = rng.choice(unhit_vulns)
        state["sonar_left"] = int(state["sonar_left"]) - 1
        ok, sub_msg = _resolve_strike(
            state, target, chains, vulns, coord_to_chain, clean_actor, via_sonar=True
        )
        return ok, sub_msg

    rc = coord_to_rc(cmd)
    if rc is None:
        return False, f"Unknown coordinate '{cmd}'. Pick A1..G7."

    if cmd in revealed:
        return False, f"Node {cmd} was already probed! Pick an unprobed coordinate."

    return _resolve_strike(
        state, cmd, chains, vulns, coord_to_chain, clean_actor, via_sonar=False
    )


def _resolve_strike(
    state: dict[str, Any],
    coord: str,
    chains: list[dict[str, Any]],
    vulns: set[tuple[int, int]],
    coord_to_chain: dict[str, dict[str, Any]],
    clean_actor: str,
    via_sonar: bool = False,
) -> tuple[bool, str]:
    revealed = state["revealed"]
    r, c = coord_to_rc(coord)  # type: ignore[misc]
    state["shots"] = int(state.get("shots", 0)) + 1
    state["last_coord"] = coord
    state["last_actor"] = clean_actor
    shots = state["shots"]

    is_hit = False
    is_sink = False
    prefix = "SONAR HIT" if via_sonar else "DIRECT HIT"

    if coord in coord_to_chain:
        is_hit = True
        ch = coord_to_chain[coord]
        revealed[coord] = {"kind": "hit", "chain": ch["id"]}
        state["hits"] = int(state.get("hits", 0)) + 1

        # Check if entire exploit chain is now exposed -> SINK & PATCH!
        if all(cell in revealed for cell in ch["cells"]):
            is_sink = True
            for cell in ch["cells"]:
                revealed[cell] = {"kind": "sunk", "chain": ch["id"]}
            if ch["id"] not in state["sunk_chains"]:
                state["sunk_chains"].append(ch["id"])
            if ch["module"] not in state["modules"]:
                state["modules"].append(ch["module"])

            _append_log(
                state,
                f"@{clean_actor} PATCHED {ch['id']} ({ch['length']}X) @ {coord}! [{ch['module']}] EQUIPPED!",
            )
            _append_ui_log(
                state,
                format_log_entry(
                    shots, clean_actor, coord, "patch", f"{ch['id']}, {ch['module']} installed"
                ),
            )
            action_summary = f"{coord} -> SANK {ch['id']}!"
        else:
            hits_now = sum(1 for cell in ch["cells"] if cell in revealed)
            _append_log(
                state,
                f"{prefix}! @{clean_actor} STRUCK ZERO-DAY @ {coord} ({hits_now}/{ch['length']} SEGMENT)!",
            )
            _append_ui_log(
                state,
                format_log_entry(
                    shots,
                    clean_actor,
                    coord,
                    "hit",
                    f"{ch['id']} {hits_now}/{ch['length']}" + (" (sonar)" if via_sonar else ""),
                ),
            )
            action_summary = f"{coord} -> HIT!"
    else:
        adj = _adj_vuln_count(r, c, vulns)
        if adj == 0:
            opened = _flood_reveal_zeros(r, c, vulns, revealed)
            _append_log(
                state,
                f"@{clean_actor} PROBED {coord} (0 ADJ) -> CASCADE CLEARED {opened} NODES!",
            )
            _append_ui_log(
                state,
                format_log_entry(
                    shots, clean_actor, coord, "miss", f"0 adjacent, {opened} cells cleared"
                ),
            )
            action_summary = f"{coord} -> CLEAR ({opened} OPENED)"
        else:
            revealed[coord] = {"kind": "miss", "adj": adj}
            _append_log(
                state,
                f"@{clean_actor} PROBED {coord} -> RADAR DETECTS {adj} ADJACENT VULN(S).",
            )
            _append_ui_log(
                state,
                format_log_entry(
                    shots,
                    clean_actor,
                    coord,
                    "miss",
                    f"{adj} adjacent zero-day" + ("s" if adj != 1 else ""),
                ),
            )
            action_summary = f"{coord} -> RADAR [{adj}]"

    # Check full board victory!
    if len(state["sunk_chains"]) == len(CHAIN_SPECS):
        state["status"] = "CLEARED"
        # Auto-reveal remaining safe cells so the completed board looks super clean
        for rr in range(GRID_SIZE):
            for cc in range(GRID_SIZE):
                k = rc_to_coord(rr, cc)
                if k not in revealed:
                    revealed[k] = {"kind": "miss", "adj": _adj_vuln_count(rr, cc, vulns)}
        _append_ui_log(
            state,
            format_log_entry(
                shots, clean_actor, coord, "secured", f"sector cleared in {shots} probes"
            ),
        )
        _append_log(
            state,
            f"SECTOR SECURED IN {state['shots']} PROBES! FINAL PATCH BY @{clean_actor}!",
        )

    state["turn"] = int(state.get("turn", 1)) + 1

    # Record move & leaderboard
    lb = _normalize_leaderboard(state.get("leaderboard", {}))
    rec = lb.setdefault(clean_actor, {"hits": 0, "sinks": 0, "probes": 0})
    rec["probes"] += 1
    if is_hit:
        rec["hits"] += 1
    if is_sink:
        rec["sinks"] += 1
    state["leaderboard"] = lb

    move_entry = {
        "turn": str(state["shots"]),
        "coord": coord,
        "result": action_summary.split(" -> ", 1)[-1],
        "actor": clean_actor,
    }
    state["recent_moves"] = ([move_entry] + list(state.get("recent_moves", [])))[:6]

    return True, action_summary


def load_state(path: Path) -> dict[str, Any]:
    if not path.exists():
        return new_game_state(run_number=1)
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("game") != "zero-day-strike":
        # Preserve previous operator count on migration to Jig 002 v2
        return new_game_state(
            run_number=int(data.get("run", 1)),
            leaderboard=_normalize_leaderboard(data.get("leaderboard", {})),
            starter="FantasticRo",
        )
    return data


def save_state(path: Path, state: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")


def to_ui_state(state: dict[str, Any]) -> dict[str, Any]:
    """Return the public UI payload (never exposes fleet_blob)."""
    if not state.get("ui_log"):
        state = dict(state)
        state["ui_log"] = [
            format_log_entry(0, "system", None, "online", f"board #{int(state['run']):03d} armed")
        ]
    return build_ui_payload(state, get_chains_status(state))
