"""Pure UI state shaper for the cyberdeck."""

ROWS = "ABCDEFG"
COLS = "1234567"
GRID_SIZE = 7
VALID_LOG_TYPES = ("online", "boot", "hit", "patch", "miss", "secured")


def format_log_entry(n: int, op: str, coord: str | None, log_type: str, text: str) -> dict:
    if type(n) is not int or n < 0:
        raise ValueError("bad_n")
    if log_type not in VALID_LOG_TYPES:
        raise ValueError("bad_log_type")

    clean_op = str(op).strip()
    if not clean_op or clean_op.lower() == "system":
        norm_op = "system"
    elif clean_op.startswith("@"):
        norm_op = clean_op
    else:
        norm_op = "@" + clean_op

    if coord is None or not str(coord).strip():
        norm_coord = None
    else:
        norm_coord = str(coord).strip().upper()

    norm_text = str(text).strip()

    return {
        "n": n,
        "op": norm_op,
        "coord": norm_coord,
        "type": log_type,
        "text": norm_text,
    }


def build_grid_rows(revealed: dict) -> list:
    rows = []
    for r in range(GRID_SIZE):
        row_chars = []
        for c in range(GRID_SIZE):
            coord = f"{ROWS[r]}{COLS[c]}"
            cell = (revealed or {}).get(coord)
            if cell is None:
                row_chars.append("?")
            elif cell.get("kind") == "sunk":
                row_chars.append("P")
            elif cell.get("kind") == "hit":
                row_chars.append("X")
            else:
                adj = int(cell.get("adj") or 0)
                row_chars.append("." if adj == 0 else str(adj))
        rows.append("".join(row_chars))
    return rows


def build_ui_payload(state: dict, chains_pub: list) -> dict:
    last_raw = state.get("last_coord")
    last_probe = None
    if last_raw and str(last_raw).strip():
        last_probe = str(last_raw).strip().upper()

    chains_out = []
    for ch in chains_pub or []:
        chains_out.append({
            "id": str(ch["id"]),
            "size": int(ch["length"]),
            "hits": int(ch["hits"]),
            "module": str(ch["module"]),
        })

    ui_log = list(state.get("ui_log") or [])[-6:]

    return {
        "board": int(state.get("run", 0)),
        "grid": build_grid_rows(state.get("revealed") or {}),
        "lastProbe": last_probe,
        "probes": int(state.get("shots", 0)),
        "chains": chains_out,
        "log": ui_log,
    }
