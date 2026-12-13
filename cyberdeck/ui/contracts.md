# Zero-Day Strike UI Contracts

Pure-value contracts for `zero-day-strike-ui`. Every row below was executed against the reference implementation and `row_mutants.py` on 2026-12-13 (`28 of 28 mutants killed`).

## ui_state

Module `cyberdeck/ui_state.py` (stdlib only, plain values, no I/O, no imports from other `cyberdeck` modules).

Exports:
- `ROWS = "ABCDEFG"`
- `COLS = "1234567"`
- `GRID_SIZE = 7`
- `VALID_LOG_TYPES = ("online", "boot", "hit", "patch", "miss", "secured")`
- `format_log_entry(n: int, op: str, coord: str | None, log_type: str, text: str) -> dict[str, Any]`
- `build_grid_rows(revealed: dict[str, dict[str, Any]]) -> list[str]`
- `build_ui_payload(state: dict[str, Any], chains_pub: list[dict[str, Any]]) -> dict[str, Any]`

Rules:
- R1 (`format_log_entry` validation): Require `type(n) is int` (so `bool` is rejected) and `n >= 0`, else raise `ValueError("bad_n")`. Require `log_type in VALID_LOG_TYPES`, else raise `ValueError("bad_log_type")`.
- R2 (`format_log_entry` normalization): Strip `op`; if empty or `op.lower() == "system"`, set `"op": "system"`; else if `op` starts with `"@"`, keep `clean_op`; else prefix `"@" + clean_op`. If `coord` is truthy (`bool(coord)` and non-empty after strip), set `"coord": str(coord).strip().upper()`, else `None`. Strip `str(text)` for `"text"`. Return `{"n": n, "op": norm_op, "coord": norm_coord, "type": log_type, "text": norm_text}`.
- R3 (`build_grid_rows` 7x7 encoding): Iterate `r` in `0..6` (`ROWS[r]`) and `c` in `0..6` (`COLS[c]`), forming `coord = f"{ROWS[r]}{COLS[c]}"`. Look up `cell = revealed.get(coord)`: `None` -> `"?"`; `cell.get("kind") == "sunk"` -> `"P"`; `cell.get("kind") == "hit"` -> `"X"`; otherwise `adj = int(cell.get("adj", 0))` -> `"."` when `adj == 0` else `str(adj)`. Return 7 strings of length 7.
- R4 (`build_ui_payload` assembly): Read `last_raw = state.get("last_coord")`; `last_probe = str(last_raw).strip().upper()` if `last_raw` and `str(last_raw).strip()` else `None`. Map each item `ch` in `chains_pub` to `{"id": str(ch["id"]), "size": int(ch["length"]), "hits": int(ch["hits"]), "module": str(ch["module"])}`. Read `ui_log = list(state.get("ui_log") or [])[-6:]`. Return `{"board": int(state["run"]), "grid": build_grid_rows(state.get("revealed") or {}), "lastProbe": last_probe, "probes": int(state.get("shots", 0)), "chains": chains_out, "log": ui_log}`.

### Executable rules

- `format_log_entry(0, "system", None, "online", "board #001 armed") == {"n": 0, "op": "system", "coord": None, "type": "online", "text": "board #001 armed"}`
- `format_log_entry(0, "SYSTEM", "d1", "boot", " 10 safe cells cleared ") == {"n": 0, "op": "system", "coord": "D1", "type": "boot", "text": "10 safe cells cleared"}`
- `format_log_entry(0, "  ", "", "online", "armed") == {"n": 0, "op": "system", "coord": None, "type": "online", "text": "armed"}`
- `format_log_entry(1, "FantasticRo", "b1", "hit", "SSRF-PIV 1/2") == {"n": 1, "op": "@FantasticRo", "coord": "B1", "type": "hit", "text": "SSRF-PIV 1/2"}`
- `format_log_entry(2, "@visitor42", "f3", "patch", "SSRF-PIV, BUS installed") == {"n": 2, "op": "@visitor42", "coord": "F3", "type": "patch", "text": "SSRF-PIV, BUS installed"}`
- `format_log_entry(3, "op1", "C1", "miss", "2 adjacent zero-days") == {"n": 3, "op": "@op1", "coord": "C1", "type": "miss", "text": "2 adjacent zero-days"}`
- `format_log_entry(9, "op1", "F6", "secured", "sector cleared in 9 probes") == {"n": 9, "op": "@op1", "coord": "F6", "type": "secured", "text": "sector cleared in 9 probes"}`
- `format_log_entry(-1, "op1", "A1", "hit", "x")` raises `ValueError("bad_n")`
- `format_log_entry(True, "op1", "A1", "hit", "x")` raises `ValueError("bad_n")`
- `format_log_entry(1, "op1", "A1", "unknown", "x")` raises `ValueError("bad_log_type")`
- `build_grid_rows({}) == ["???????"] * 7`
- `build_grid_rows({"D1": {"kind": "miss"}})[3][0] == "."`
- `build_grid_rows({"B1": {"kind": "sunk", "chain": "SSRF-PIV"}, "B2": {"kind": "sunk", "chain": "SSRF-PIV"}, "C1": {"kind": "miss", "adj": 2}, "C2": {"kind": "miss", "adj": 3}, "D1": {"kind": "miss", "adj": 0}, "D2": {"kind": "miss", "adj": 1}, "F3": {"kind": "hit", "chain": "KERN-RCE"}}) == ["???????", "PP?????", "23?????", ".1?????", "???????", "??X????", "???????"]`
- `build_ui_payload({"run": 1}, []) == {"board": 1, "grid": ["???????"] * 7, "lastProbe": None, "probes": 0, "chains": [], "log": []}`
- `build_ui_payload({"run": 2, "shots": 3, "last_coord": "f3", "revealed": {"F3": {"kind": "hit", "chain": "KERN-RCE"}, "A1": {"kind": "miss", "adj": 0}}, "ui_log": [{"n": i, "op": "system", "coord": None, "type": "online", "text": f"t{i}"} for i in range(7)]}, [{"id": "KERN-RCE", "length": 4, "hits": 1, "module": "SHELL"}, {"id": "SSRF-PIV", "length": 2, "hits": 2, "module": "BUS"}]) == {"board": 2, "grid": [".??????", "???????", "???????", "???????", "???????", "??X????", "???????"], "lastProbe": "F3", "probes": 3, "chains": [{"id": "KERN-RCE", "size": 4, "hits": 1, "module": "SHELL"}, {"id": "SSRF-PIV", "size": 2, "hits": 2, "module": "BUS"}], "log": [{"n": i, "op": "system", "coord": None, "type": "online", "text": f"t{i}"} for i in range(1, 7)]}`
