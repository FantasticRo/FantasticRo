"""
Deterministic Cyberdeck Vulnerability Run engine.
9x9 sectors, 4 progressive floors (BUS -> NPU -> KEY -> SHELL),
tactical actions (N, S, E, W, SCAN, PATCH, EXPLOIT, SNAP, NEW),
and leaderboard tracking.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

MODULES_ORDER = ["BUS", "NPU", "KEY", "SHELL"]

VULN_TYPES = {
    1: [("CVE-RCE", 22), ("SSRF-01", 18)],
    2: [("AUTH-BYP", 24), ("SQLI-X9", 20), ("DESER-7", 24)],
    3: [("KERN-0D", 26), ("HEAP-OVF", 24), ("JWT-FORG", 22)],
    4: [("ROOT-ESC", 30), ("SMM-RING", 28), ("ZERO-CLK", 26), ("MEM-CORR", 24)],
}

# 9x9 sector layouts:
# '#' = Server Rack Wall
# '.' = Floor
# '@' = Runner spawn
# 'V' = Active Vulnerability (RCE / SSRF)
# 'C' = Cyberdeck Hardware Cache (grants floor's module + PTCH + CMP)
# 'P' = Extra Patch Cache (+2 PTCH, +15 CMP)
# 'T' = Hidden Trap (revealed by SCAN; stepping blind spikes Threat)
# 'F' = Firewall Gate (unlocks when all 'V' neutralized OR floor module collected)
# 'X' = Sector Uplink / Deck Core Exit
SECTOR_MAPS: dict[int, list[str]] = {
    1: [
        "#########",
        "#@..#C.V#",
        "#.#.#.#.#",
        "#..T..#.#",
        "###.###.#",
        "#P..V...#",
        "#.#####F#",
        "#.......X",
        "#########",
    ],
    2: [
        "#########",
        "#@..T..P#",
        "#.###.#.#",
        "#V..#...#",
        "#.#.###.#",
        "#C#..V.T#",
        "#.#.###F#",
        "#...V..X#",
        "#########",
    ],
    3: [
        "#########",
        "#@.V#..C#",
        "#.#.#.#.#",
        "#.#T..#P#",
        "#.##.##.#",
        "#..V..T.#",
        "###.###F#",
        "#..V...X#",
        "#########",
    ],
    4: [
        "#########",
        "#@.T#C.V#",
        "#.#.#.#.#",
        "#V..P..T#",
        "#.###.###",
        "#..V..#.#",
        "#.###.#F#",
        "#..V...X#",
        "#########",
    ],
}

SECTOR_NAMES = {
    1: "PERIMETER INGRESS",
    2: "TOKEN BROKER MESH",
    3: "ENCLAVE HYPERVISOR",
    4: "ZERO-TRUST CORE",
}

DIRS = {
    "N": (0, -1),
    "S": (0, 1),
    "E": (1, 0),
    "W": (-1, 0),
}


def build_sector_state(sector_num: int) -> dict[str, Any]:
    raw_rows = SECTOR_MAPS[sector_num]
    grid: list[list[str]] = []
    px, py = 1, 1
    vulns: dict[str, dict[str, Any]] = {}
    traps: dict[str, dict[str, Any]] = {}
    caches: dict[str, str] = {}
    v_list = VULN_TYPES[sector_num]
    v_idx = 0

    for y, row in enumerate(raw_rows):
        g_row: list[str] = []
        for x, ch in enumerate(row):
            key = f"{x},{y}"
            if ch == "@":
                px, py = x, y
                g_row.append(".")
            elif ch == "V":
                v_name, v_dmg = v_list[v_idx % len(v_list)]
                v_idx += 1
                vulns[key] = {"name": v_name, "threat": v_dmg, "status": "active"}
                g_row.append(".")
            elif ch == "T":
                traps[key] = {"revealed": False, "triggered": False}
                g_row.append(".")
            elif ch == "C":
                caches[key] = "module"
                g_row.append(".")
            elif ch == "P":
                caches[key] = "patch"
                g_row.append(".")
            else:
                g_row.append(ch)
        grid.append(g_row)

    return {
        "grid": grid,
        "px": px,
        "py": py,
        "vulns": vulns,
        "traps": traps,
        "caches": caches,
        "firewall_open": False,
    }


def new_game_state(
    run_number: int = 1,
    leaderboard: dict[str, int] | None = None,
    recent_moves: list[dict[str, str]] | None = None,
    starter: str = "SYSTEM",
) -> dict[str, Any]:
    sec = build_sector_state(1)
    state: dict[str, Any] = {
        "run": run_number,
        "turn": 1,
        "sector": 1,
        "status": "PLAYING",  # PLAYING | VICTORY | BREACHED
        "px": sec["px"],
        "py": sec["py"],
        "cmp": 80,          # Compute (max 100)
        "max_cmp": 100,
        "ptch": 3,          # Clean Patch charges
        "thrt": 10,         # Threat % (100% = system breach)
        "score": 0,
        "modules": [],      # Subset of ["BUS", "NPU", "KEY", "SHELL"]
        "grid": sec["grid"],
        "vulns": sec["vulns"],
        "traps": sec["traps"],
        "caches": sec["caches"],
        "firewall_open": False,
        "snapshot": None,
        "last_actor": "",
        "log": [
            f"RUN #{run_number:03d} ONLINE: SECTOR 1 ({SECTOR_NAMES[1]}).",
            "OBJECTIVE: RECOVER [BUS] MODULE & PATCH ACTIVE VULNS.",
            f"OPERATOR @{starter.upper()} INITIALIZED DECK.",
        ],
        "recent_moves": recent_moves or [],
        "leaderboard": leaderboard or {},
    }
    state["snapshot"] = _make_snapshot(state)
    return state


def _make_snapshot(state: dict[str, Any]) -> dict[str, Any]:
    return copy.deepcopy({
        "px": state["px"],
        "py": state["py"],
        "cmp": state["cmp"],
        "ptch": state["ptch"],
        "thrt": state["thrt"],
        "modules": state["modules"],
        "vulns": state["vulns"],
        "traps": state["traps"],
        "caches": state["caches"],
        "firewall_open": state["firewall_open"],
    })


def _append_log(state: dict[str, Any], msg: str) -> None:
    state["log"].append(msg.upper())
    state["log"] = state["log"][-3:]


def _active_vuln_keys(state: dict[str, Any]) -> list[str]:
    return [k for k, v in state["vulns"].items() if v["status"] == "active"]


def _adjacent_active_vulns(state: dict[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    px, py = state["px"], state["py"]
    found: list[tuple[str, dict[str, Any]]] = []
    for dx, dy in [(0, -1), (1, 0), (0, 1), (-1, 0)]:
        key = f"{px + dx},{py + dy}"
        v = state["vulns"].get(key)
        if v and v["status"] == "active":
            found.append((key, v))
    return found


def _check_firewall_unlock(state: dict[str, Any]) -> None:
    if state["firewall_open"]:
        return
    req_mod = MODULES_ORDER[state["sector"] - 1]
    all_patched = len(_active_vuln_keys(state)) == 0
    if req_mod in state["modules"] or all_patched:
        state["firewall_open"] = True
        _append_log(state, "FIREWALL GATE UNLOCKED! CORE UPLINK OPEN.")


def _advance_sector_or_win(state: dict[str, Any], actor: str) -> None:
    if state["sector"] >= 4:
        state["status"] = "VICTORY"
        state["score"] += 250
        _append_log(state, f"CORE SECURED BY @{actor}! CYBERDECK 100% COMPLETE!")
        return

    next_sec = state["sector"] + 1
    sec = build_sector_state(next_sec)
    state["sector"] = next_sec
    state["px"] = sec["px"]
    state["py"] = sec["py"]
    state["grid"] = sec["grid"]
    state["vulns"] = sec["vulns"]
    state["traps"] = sec["traps"]
    state["caches"] = sec["caches"]
    state["firewall_open"] = False

    # NPU module gives +10 CMP recovery between floors
    bonus_cmp = 25 + (10 if "NPU" in state["modules"] else 0)
    state["cmp"] = min(state["max_cmp"], state["cmp"] + bonus_cmp)
    state["ptch"] = min(9, state["ptch"] + 1)
    state["thrt"] = max(0, state["thrt"] - 15)
    state["score"] += 100
    state["snapshot"] = _make_snapshot(state)
    _append_log(
        state,
        f"DESCENDED TO SECTOR {next_sec}: {SECTOR_NAMES[next_sec]} (+{bonus_cmp} CMP).",
    )


def apply_command(
    state: dict[str, Any],
    cmd: str,
    actor: str = "anon",
) -> tuple[bool, str]:
    """
    Mutates `state` in place if valid. Returns (ok, summary_message).
    """
    cmd = cmd.strip().upper()

    if cmd == "NEW":
        if state["status"] == "PLAYING" and actor.lower() != "fantasticro":
            return False, "Current run is still active; finish or breach before resetting."
        next_run = int(state.get("run", 1)) + 1
        fresh = new_game_state(
            run_number=next_run,
            leaderboard=state.get("leaderboard", {}),
            recent_moves=state.get("recent_moves", []),
            starter=actor,
        )
        state.clear()
        state.update(fresh)
        _record_actor(state, actor, "NEW RUN")
        return True, f"Initialized RUN #{next_run:03d}."

    if state["status"] != "PLAYING":
        return False, f"Run #{state['run']} has ended ({state['status']}). Click [NEW RUN] to deploy."

    action_summary = ""

    if cmd in DIRS:
        dx, dy = DIRS[cmd]
        nx, ny = state["px"] + dx, state["py"] + dy
        if not (0 <= ny < 9 and 0 <= nx < 9):
            return False, "Move out of sector bounds."

        tile = state["grid"][ny][nx]
        t_key = f"{nx},{ny}"

        if tile == "#":
            return False, "Blocked by armored server rack (#)."

        if tile == "F" and not state["firewall_open"]:
            req_mod = MODULES_ORDER[state["sector"] - 1]
            return False, f"Firewall locked! Collect [{req_mod}] cache or neutralize all floor vulns."

        # Stepping onto an active vuln engages it in melee (auto-patch if PTCH>0) and steps onto the cleared tile
        v = state["vulns"].get(t_key)
        if v and v["status"] == "active":
            if state["ptch"] > 0:
                state["ptch"] -= 1
                v["status"] = "patched"
                state["px"], state["py"] = nx, ny
                cmp_cost = 1 if "BUS" in state["modules"] else 2
                state["cmp"] = max(0, state["cmp"] - cmp_cost)
                thrt_drop = 8 if "SHELL" in state["modules"] else 5
                state["thrt"] = max(0, state["thrt"] - thrt_drop)
                state["score"] += 40
                _append_log(state, f"@{actor} STEP-PATCHED {v['name']} (-1 PTCH, -{thrt_drop}% THRT).")
                _check_firewall_unlock(state)
                action_summary = f"MOVE {cmd} + PATCH {v['name']}"
            else:
                return False, f"Active {v['name']} blocks ({nx},{ny})! Use [PATCH] or [EXPLOIT] while adjacent."
        else:
            # Save clean pre-move snapshot if Threat is low
            state["px"], state["py"] = nx, ny
            cmp_cost = 1 if "BUS" in state["modules"] else 2
            state["cmp"] = max(0, state["cmp"] - cmp_cost)
            action_summary = f"MOVE {cmd}"

            # Check caches
            if t_key in state["caches"]:
                c_kind = state["caches"].pop(t_key)
                if c_kind == "module":
                    mod_name = MODULES_ORDER[state["sector"] - 1]
                    if mod_name not in state["modules"]:
                        state["modules"].append(mod_name)
                    state["ptch"] = min(9, state["ptch"] + 1)
                    state["cmp"] = min(state["max_cmp"], state["cmp"] + 20)
                    state["score"] += 75
                    state["snapshot"] = _make_snapshot(state)
                    _append_log(state, f"ACQUIRED [{mod_name}] MODULE! +1 PTCH, +20 CMP, SNAP SAVED.")
                    _check_firewall_unlock(state)
                    action_summary = f"LOOT [{mod_name}]"
                else:
                    state["ptch"] = min(9, state["ptch"] + 2)
                    state["cmp"] = min(state["max_cmp"], state["cmp"] + 15)
                    state["score"] += 35
                    _append_log(state, "LOOTED CYBERDECK CACHE: +2 PTCH, +15 CMP.")
                    action_summary = "LOOT CACHE"
            # Check traps
            elif t_key in state["traps"] and not state["traps"][t_key]["triggered"]:
                trap = state["traps"][t_key]
                trap["triggered"] = True
                if trap["revealed"]:
                    trap["revealed"] = True
                    state["score"] += 15
                    _append_log(state, f"BYPASSED EXPOSED HONEYPOT AT ({nx},{ny}) CLEANLY.")
                else:
                    trap["revealed"] = True
                    spike = 14 if "SHELL" in state["modules"] else 22
                    state["thrt"] = min(100, state["thrt"] + spike)
                    _append_log(state, f"HONEYPOT TRIPPED AT ({nx},{ny})! THREAT +{spike}%!")
                    action_summary = f"MOVE {cmd} (TRAP!)"
            elif tile == "X" or (tile == "F" and state["firewall_open"] and ny == 7 and nx == 8):
                pass
            else:
                _append_log(state, f"@{actor} STEPPED {cmd} TO ({nx},{ny}).")

            if state["grid"][state["py"]][state["px"]] == "X":
                _advance_sector_or_win(state, actor)
                action_summary = f"UPLINK -> SEC {state['sector']}"

    elif cmd == "SCAN":
        cost = 6 if "NPU" in state["modules"] else 10
        if state["cmp"] < cost:
            return False, f"Insufficient Compute for SCAN (need {cost} CMP)."
        state["cmp"] -= cost
        px, py = state["px"], state["py"]
        revealed = 0
        for ty in range(max(0, py - 2), min(9, py + 3)):
            for tx in range(max(0, px - 2), min(9, px + 3)):
                tk = f"{tx},{ty}"
                if tk in state["traps"] and not state["traps"][tk]["revealed"]:
                    state["traps"][tk]["revealed"] = True
                    revealed += 1
        state["thrt"] = max(0, state["thrt"] - 4)
        state["score"] += 15 * revealed + 5
        if revealed:
            _append_log(state, f"SCAN EXPOSED {revealed} HIDDEN HONEYPOT(S)! (-4% THRT).")
        else:
            _append_log(state, "SCAN COMPLETE: PERIMETER CLEAR (-4% THRT).")
        action_summary = f"SCAN ({revealed} FOUND)"

    elif cmd == "PATCH":
        adj = _adjacent_active_vulns(state)
        if not adj:
            return False, "No adjacent active vulnerability to PATCH. Move next to an amber node first."
        if state["ptch"] <= 0:
            return False, "Out of PATCH charges (0 PTCH)! Loot a green cache or use [EXPLOIT]."
        v_key, v_obj = adj[0]
        state["ptch"] -= 1
        v_obj["status"] = "patched"
        drop = 12 if "SHELL" in state["modules"] else 8
        state["thrt"] = max(0, state["thrt"] - drop)
        state["cmp"] = min(state["max_cmp"], state["cmp"] + 5)
        state["score"] += 50
        _append_log(state, f"CLEAN PATCH ON {v_obj['name']}! -{drop}% THRT, +5 CMP.")
        _check_firewall_unlock(state)
        action_summary = f"PATCH {v_obj['name']}"

    elif cmd == "EXPLOIT":
        adj = _adjacent_active_vulns(state)
        if not adj:
            return False, "No adjacent active vulnerability to EXPLOIT."
        cost = 10 if "KEY" in state["modules"] else 15
        if state["cmp"] < cost:
            return False, f"Need {cost} CMP to run zero-day EXPLOIT."
        v_key, v_obj = adj[0]
        state["cmp"] -= cost
        v_obj["status"] = "patched"
        backlash = max(6, v_obj["threat"] - (10 if "KEY" in state["modules"] else 0))
        state["thrt"] = min(100, state["thrt"] + backlash)
        state["score"] += 65
        _append_log(state, f"EXPLOITED {v_obj['name']}! ZERO-DAY BACKLASH +{backlash}% THRT.")
        _check_firewall_unlock(state)
        action_summary = f"EXPLOIT {v_obj['name']}"

    elif cmd == "SNAP":
        if not state.get("snapshot"):
            return False, "No clean snapshot buffer available."
        if state["cmp"] < 12:
            return False, "Need 12 CMP for emergency SNAP rollback."
        snap = copy.deepcopy(state["snapshot"])
        cmp_after = max(10, state["cmp"] - 12)
        state["px"] = snap["px"]
        state["py"] = snap["py"]
        state["ptch"] = snap["ptch"]
        state["thrt"] = max(0, min(snap["thrt"], state["thrt"] - 25))
        state["modules"] = snap["modules"]
        state["vulns"] = snap["vulns"]
        state["traps"] = snap["traps"]
        state["caches"] = snap["caches"]
        state["firewall_open"] = snap["firewall_open"]
        state["cmp"] = cmp_after
        _append_log(state, f"EMERGENCY SNAP ROLLBACK EXECUTED! THREAT RESET TO {state['thrt']}%.")
        action_summary = "SNAP ROLLBACK"

    else:
        return False, f"Unknown command '{cmd}'."

    # Ambient threat pulse if unpatched vulns remain and player runs out of compute
    if state["status"] == "PLAYING":
        if state["cmp"] == 0:
            state["thrt"] = min(100, state["thrt"] + 8)
            state["cmp"] = 15
            _append_log(state, "COMPUTE DEPLETED! THROTTLE SURGE +8% THRT (+15 EMERGENCY CMP).")

        if state["thrt"] >= 100:
            state["thrt"] = 100
            state["status"] = "BREACHED"
            _append_log(state, "CRITICAL 100% THREAT! IDS LOCKDOWN: DECK BREACHED!")

    state["turn"] = int(state.get("turn", 1)) + 1
    _record_actor(state, actor, action_summary)
    return True, action_summary


def _record_actor(state: dict[str, Any], actor: str, action_summary: str) -> None:
    clean_actor = actor.strip().lstrip("@") or "anon"
    state["last_actor"] = clean_actor
    entry = {
        "turn": str(state["turn"]),
        "actor": clean_actor,
        "action": action_summary,
        "sector": f"S{state['sector']}",
    }
    moves = [entry] + list(state.get("recent_moves", []))
    state["recent_moves"] = moves[:6]

    lb = dict(state.get("leaderboard", {}))
    lb[clean_actor] = int(lb.get(clean_actor, 0)) + 1
    state["leaderboard"] = lb


def get_valid_commands(state: dict[str, Any]) -> dict[str, bool]:
    """Return map of command -> whether currently valid/recommended."""
    if state["status"] != "PLAYING":
        return {k: (k == "NEW") for k in ["N", "S", "E", "W", "SCAN", "PATCH", "EXPLOIT", "SNAP", "NEW"]}

    valid: dict[str, bool] = {}
    px, py = state["px"], state["py"]
    for d, (dx, dy) in DIRS.items():
        nx, ny = px + dx, py + dy
        if not (0 <= ny < 9 and 0 <= nx < 9):
            valid[d] = False
            continue
        tile = state["grid"][ny][nx]
        if tile == "#":
            valid[d] = False
        elif tile == "F" and not state["firewall_open"]:
            valid[d] = False
        else:
            v = state["vulns"].get(f"{nx},{ny}")
            if v and v["status"] == "active" and state["ptch"] <= 0:
                valid[d] = False
            else:
                valid[d] = True

    adj = len(_adjacent_active_vulns(state)) > 0
    scan_cost = 6 if "NPU" in state["modules"] else 10
    exp_cost = 10 if "KEY" in state["modules"] else 15

    valid["SCAN"] = state["cmp"] >= scan_cost
    valid["PATCH"] = adj and state["ptch"] > 0
    valid["EXPLOIT"] = adj and state["cmp"] >= exp_cost
    valid["SNAP"] = state.get("snapshot") is not None and state["cmp"] >= 12
    valid["NEW"] = False
    return valid


def load_state(path: Path) -> dict[str, Any]:
    if not path.exists():
        return new_game_state()
    return json.loads(path.read_text(encoding="utf-8"))


def save_state(path: Path, state: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
