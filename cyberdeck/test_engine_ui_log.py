from __future__ import annotations

from cyberdeck.engine import (
    CHAIN_SPECS,
    _decode_chains,
    apply_command,
    new_game_state,
    to_ui_state,
)


def _chains(state):
    return _decode_chains(state["fleet_blob"], state["run"])


def _first_safe(state, want_zero):
    from cyberdeck.engine import _adj_vuln_count, _vuln_set, coord_to_rc, rc_to_coord

    vulns = _vuln_set(_chains(state))
    for r in range(7):
        for c in range(7):
            k = rc_to_coord(r, c)
            if (r, c) in vulns or k in state["revealed"]:
                continue
            if (_adj_vuln_count(r, c, vulns) == 0) == want_zero:
                return k
    return None


def test_fresh_state_online_and_boot():
    st = new_game_state(1)
    log = st["ui_log"]
    assert log[0] == {"n": 0, "op": "system", "coord": None, "type": "online",
                      "text": "board #001 armed"}
    assert log[1]["type"] == "boot"
    assert log[1]["coord"] == "D1"
    assert log[1]["text"].endswith("safe cells cleared")


def test_sonar_hit_suffix():
    st = new_game_state(1)
    ok, _ = apply_command(st, "SONAR", "bob")
    assert ok
    e = st["ui_log"][-1]
    assert e["type"] in ("hit", "patch")
    if e["type"] == "hit":
        assert e["text"].endswith(" (sonar)")
    assert e["op"] == "@bob" and e["n"] == 1


def test_zero_cascade_miss():
    st = new_game_state(1)
    k = _first_safe(st, True)
    if k is None:
        return
    apply_command(st, k, "bob")
    e = st["ui_log"][-1]
    assert e["type"] == "miss" and e["coord"] == k
    assert e["text"].startswith("0 adjacent, ") and e["text"].endswith(" cells cleared")


def test_numbered_miss_pluralization():
    st = new_game_state(1)
    k = _first_safe(st, False)
    apply_command(st, k, "bob")
    e = st["ui_log"][-1]
    assert e["type"] == "miss"
    n = int(e["text"].split()[0])
    assert e["text"] == f"{n} adjacent zero-day" + ("s" if n != 1 else "")


def _play_all(st):
    for ch in _chains(st):
        for cell in ch["cells"]:
            if cell not in st["revealed"]:
                apply_command(st, cell, "bob")
                yield ch, cell


def test_sink_patch_and_secured_and_cap():
    st = new_game_state(1)
    seen_patch = 0
    for ch, cell in _play_all(st):
        e = st["ui_log"][-1]
        if st["status"] != "CLEARED" and e["type"] == "patch":
            seen_patch += 1
            assert e["text"] == f"{ch['id']}, {ch['module']} installed"
        assert len(st["ui_log"]) <= 6
    assert st["status"] == "CLEARED"
    assert seen_patch >= 1
    last = st["ui_log"][-1]
    assert last["type"] == "secured"
    assert last["text"] == f"sector cleared in {st['shots']} probes"
    assert st["ui_log"][-2]["type"] == "patch"
    assert len(CHAIN_SPECS) == 4


def test_to_ui_state_legacy_fallback_and_no_blob():
    st = new_game_state(1)
    del st["ui_log"]
    payload = to_ui_state(st)
    assert payload["log"] == [{"n": 0, "op": "system", "coord": None, "type": "online",
                               "text": "board #001 armed"}]
    assert "ui_log" not in st
    assert "fleet_blob" not in str(payload)
    assert payload["board"] == 1 and len(payload["grid"]) == 7
