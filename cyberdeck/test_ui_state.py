"""Spec tests for cyberdeck.ui_state (contract: cyberdeck/ui/contracts.md)."""

import pytest


def _mod():
    from cyberdeck import ui_state

    return ui_state


def test_reference_coords():
    rows = "ABCDEFG"
    cols = "1234567"
    coords = [f"{r}{c}" for r in rows for c in cols]
    assert len(coords) == 49
    assert coords[0] == "A1"
    assert coords[-1] == "G7"
    assert len(set(coords)) == 49


def test_exports_constants():
    m = _mod()
    assert m.ROWS == "ABCDEFG"
    assert m.COLS == "1234567"
    assert m.GRID_SIZE == 7
    assert m.VALID_LOG_TYPES == ("online", "boot", "hit", "patch", "miss", "secured")


# ---- format_log_entry ----

@pytest.mark.parametrize(
    "args,expected",
    [
        (
            (0, "system", None, "online", "board #001 armed"),
            {"n": 0, "op": "system", "coord": None, "type": "online", "text": "board #001 armed"},
        ),
        (
            (0, "SYSTEM", "d1", "boot", " 10 safe cells cleared "),
            {"n": 0, "op": "system", "coord": "D1", "type": "boot", "text": "10 safe cells cleared"},
        ),
        (
            (0, "  ", "", "online", "armed"),
            {"n": 0, "op": "system", "coord": None, "type": "online", "text": "armed"},
        ),
        (
            (1, "FantasticRo", "b1", "hit", "SSRF-PIV 1/2"),
            {"n": 1, "op": "@FantasticRo", "coord": "B1", "type": "hit", "text": "SSRF-PIV 1/2"},
        ),
        (
            (2, "@visitor42", "f3", "patch", "SSRF-PIV, BUS installed"),
            {"n": 2, "op": "@visitor42", "coord": "F3", "type": "patch", "text": "SSRF-PIV, BUS installed"},
        ),
        (
            (3, "op1", "C1", "miss", "2 adjacent zero-days"),
            {"n": 3, "op": "@op1", "coord": "C1", "type": "miss", "text": "2 adjacent zero-days"},
        ),
        (
            (9, "op1", "F6", "secured", "sector cleared in 9 probes"),
            {"n": 9, "op": "@op1", "coord": "F6", "type": "secured", "text": "sector cleared in 9 probes"},
        ),
    ],
)
def test_format_log_entry_examples(args, expected):
    assert _mod().format_log_entry(*args) == expected


def test_format_log_entry_negative_n():
    with pytest.raises(ValueError) as exc:
        _mod().format_log_entry(-1, "op1", "A1", "hit", "x")
    assert str(exc.value) == "bad_n"


def test_format_log_entry_bool_n():
    with pytest.raises(ValueError) as exc:
        _mod().format_log_entry(True, "op1", "A1", "hit", "x")
    assert str(exc.value) == "bad_n"


def test_format_log_entry_bad_log_type():
    with pytest.raises(ValueError) as exc:
        _mod().format_log_entry(1, "op1", "A1", "unknown", "x")
    assert str(exc.value) == "bad_log_type"


def test_format_log_entry_accepts_all_valid_types():
    m = _mod()
    for t in m.VALID_LOG_TYPES:
        assert m.format_log_entry(0, "system", None, t, "x")["type"] == t


def test_format_log_entry_zero_n_allowed():
    assert _mod().format_log_entry(0, "system", None, "online", "x")["n"] == 0


# ---- build_grid_rows ----

def test_build_grid_rows_empty():
    assert _mod().build_grid_rows({}) == ["???????"] * 7


def test_build_grid_rows_miss_without_adj_is_dot():
    assert _mod().build_grid_rows({"D1": {"kind": "miss"}})[3][0] == "."


def test_build_grid_rows_mixed():
    revealed = {
        "B1": {"kind": "sunk", "chain": "SSRF-PIV"},
        "B2": {"kind": "sunk", "chain": "SSRF-PIV"},
        "C1": {"kind": "miss", "adj": 2},
        "C2": {"kind": "miss", "adj": 3},
        "D1": {"kind": "miss", "adj": 0},
        "D2": {"kind": "miss", "adj": 1},
        "F3": {"kind": "hit", "chain": "KERN-RCE"},
    }
    assert _mod().build_grid_rows(revealed) == [
        "???????",
        "PP?????",
        "23?????",
        ".1?????",
        "???????",
        "??X????",
        "???????",
    ]


def test_build_grid_rows_shape():
    rows = _mod().build_grid_rows({"G7": {"kind": "miss", "adj": 4}})
    assert len(rows) == 7
    assert all(len(r) == 7 for r in rows)
    assert rows[6][6] == "4"


# ---- build_ui_payload ----

def test_build_ui_payload_minimal_defaults():
    assert _mod().build_ui_payload({"run": 1}, []) == {
        "board": 1,
        "grid": ["???????"] * 7,
        "lastProbe": None,
        "probes": 0,
        "chains": [],
        "log": [],
    }


def test_build_ui_payload_full_and_log_slice():
    state = {
        "run": 2,
        "shots": 3,
        "last_coord": "f3",
        "revealed": {
            "F3": {"kind": "hit", "chain": "KERN-RCE"},
            "A1": {"kind": "miss", "adj": 0},
        },
        "ui_log": [
            {"n": i, "op": "system", "coord": None, "type": "online", "text": f"t{i}"}
            for i in range(7)
        ],
    }
    chains = [
        {"id": "KERN-RCE", "length": 4, "hits": 1, "module": "SHELL"},
        {"id": "SSRF-PIV", "length": 2, "hits": 2, "module": "BUS"},
    ]
    assert _mod().build_ui_payload(state, chains) == {
        "board": 2,
        "grid": [".??????", "???????", "???????", "???????", "???????", "??X????", "???????"],
        "lastProbe": "F3",
        "probes": 3,
        "chains": [
            {"id": "KERN-RCE", "size": 4, "hits": 1, "module": "SHELL"},
            {"id": "SSRF-PIV", "size": 2, "hits": 2, "module": "BUS"},
        ],
        "log": [
            {"n": i, "op": "system", "coord": None, "type": "online", "text": f"t{i}"}
            for i in range(1, 7)
        ],
    }


def test_build_ui_payload_last_probe_blank_is_none():
    p = _mod().build_ui_payload({"run": 1, "last_coord": "   "}, [])
    assert p["lastProbe"] is None


def test_build_ui_payload_last_probe_stripped_upper():
    p = _mod().build_ui_payload({"run": 1, "last_coord": " c4 "}, [])
    assert p["lastProbe"] == "C4"


def test_build_ui_payload_short_log_unchanged():
    entry = {"n": 0, "op": "system", "coord": None, "type": "online", "text": "a"}
    p = _mod().build_ui_payload({"run": 1, "ui_log": [entry]}, [])
    assert p["log"] == [entry]


def test_build_ui_payload_none_ui_log_and_revealed():
    p = _mod().build_ui_payload({"run": 1, "ui_log": None, "revealed": None}, [])
    assert p["log"] == []
    assert p["grid"] == ["???????"] * 7
