"""
CLI & GitHub Action driver for Cyberdeck Vulnerability Run.
- Parses issue titles like `cyberdeck|N|1|1` or `cyberdeck|SCAN` or `cyberdeck|NEW`
- Updates `cyberdeck/state.json`
- Renders `cyberdeck-board.svg`
- Rewrites ONLY the marked `<!-- CYBERDECK-GAME:START --> ... <!-- CYBERDECK-GAME:END -->`
  block at the bottom of `README.md`, preserving everything above it untouched.
"""
from __future__ import annotations

import argparse
import re
import sys
import urllib.parse
from pathlib import Path
from typing import Any

# Ensure repo root is importable
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from cyberdeck.engine import (
    MODULES_ORDER,
    SECTOR_NAMES,
    apply_command,
    get_valid_commands,
    load_state,
    new_game_state,
    save_state,
)
from cyberdeck.render_svg import render_board_svg

START_MARKER = "<!-- CYBERDECK-GAME:START -->"
END_MARKER = "<!-- CYBERDECK-GAME:END -->"

STATE_PATH = REPO_ROOT / "cyberdeck" / "state.json"
BOARDS_DIR = REPO_ROOT / "cyberdeck" / "boards"
README_PATH = REPO_ROOT / "README.md"
DEFAULT_REPO = "FantasticRo/FantasticRo"


def board_filename(state: dict[str, Any]) -> str:
    return f"board-r{int(state['run'])}-t{int(state['turn'])}.svg"


def issue_link(repo: str, cmd: str, run_num: int, turn_num: int, label: str, enabled: bool = True) -> str:
    if not enabled:
        return f"`[{label}]`"
    title = f"cyberdeck|{cmd}|{run_num}|{turn_num}"
    body = (
        f"Execute Cyberdeck command **{cmd}** on Run #{run_num:03d} (Turn {turn_num}).\n\n"
        "Just click **Submit new issue** below. The GitHub Action will execute your turn, "
        "redraw the 8-bit SVG board, and close this issue automatically."
    )
    q = urllib.parse.urlencode({"title": title, "body": body})
    url = f"https://github.com/{repo}/issues/new?{q}"
    return f"[**`[{label}]`**]({url})"


def build_readme_game_section(state: dict[str, Any], repo: str = DEFAULT_REPO) -> str:
    run_num = int(state["run"])
    turn_num = int(state["turn"])
    sec_num = int(state["sector"])
    valid = get_valid_commands(state)

    # Zero-stale-cache fix: unique per-turn SVG filename so GitHub's 302 redirect
    # to raw.githubusercontent.com (which strips query params and caches 300s) is always a cache MISS.
    board_img = f"![Cyberdeck Vulnerability Run](./cyberdeck/boards/{board_filename(state)})"

    # Movement links (exact [N] [S] [E] [W] mapping)
    n_lnk = issue_link(repo, "N", run_num, turn_num, "N", valid["N"])
    s_lnk = issue_link(repo, "S", run_num, turn_num, "S", valid["S"])
    e_lnk = issue_link(repo, "E", run_num, turn_num, "E", valid["E"])
    w_lnk = issue_link(repo, "W", run_num, turn_num, "W", valid["W"])

    # Tactical Action links
    scan_lnk = issue_link(repo, "SCAN", run_num, turn_num, "SCAN", valid["SCAN"])
    patch_lnk = issue_link(repo, "PATCH", run_num, turn_num, "PATCH", valid["PATCH"])
    exploit_lnk = issue_link(repo, "EXPLOIT", run_num, turn_num, "EXPLOIT", valid["EXPLOIT"])
    snap_lnk = issue_link(repo, "SNAP", run_num, turn_num, "SNAP", valid["SNAP"])
    new_lnk = issue_link(repo, "NEW", run_num, turn_num, "NEW RUN", valid["NEW"])

    status_badge = (
        f"**RUN #{run_num:03d}** · Sector `{sec_num}/4` ({SECTOR_NAMES.get(sec_num, '')}) · "
        f"Status: **`{state['status']}`**"
    )

    controls_line = (
        f"**MOVE:** {n_lnk} · {s_lnk} · {e_lnk} · {w_lnk} &nbsp;|&nbsp; "
        f"**TACTICAL:** {scan_lnk} · {patch_lnk} · {exploit_lnk} · {snap_lnk}"
    )
    if state["status"] != "PLAYING":
        controls_line += f" &nbsp;|&nbsp; **DEPLOY:** {new_lnk}"

    # Recent moves table & Top Operators leaderboard
    recent = list(state.get("recent_moves", []))[:5]
    if recent:
        recent_rows = "\n".join(
            f"| `{m['turn']}` | `{m['sector']}` | **{m['action']}** | [@{m['actor']}](https://github.com/{m['actor']}) |"
            for m in recent
        )
    else:
        recent_rows = "| `1` | `S1` | **DECK ONLINE** | System |"

    lb = state.get("leaderboard", {})
    sorted_lb = sorted(lb.items(), key=lambda kv: (-int(kv[1]), kv[0]))[:8]
    if sorted_lb:
        lb_inline = " · ".join(
            f"[@{user}](https://github.com/{user}) (`{cnt}`)" for user, cnt in sorted_lb
        )
    else:
        lb_inline = "_Be the first operator on the ledger._"

    req_mod = MODULES_ORDER[sec_num - 1]

    lines = [
        START_MARKER,
        "---",
        "",
        "#### Shop Jig 002 · Cyberdeck Vulnerability Run _(Community 8-Bit RPG)_",
        "",
        f"<sub>{status_badge}. Anyone can play the next turn: click an active command below, then click <b>Submit new issue</b>.</sub>",
        "",
        board_img,
        "",
        controls_line,
        "",
        "<details>",
        "<summary><sub><b>Field Manual, Sprite Legend &amp; Operator Ledger</b></sub></summary>",
        "",
        f"- **Objective:** Guide the Runner (`@` cyan visor) across 4 sectors, collect all 4 hardware fragments (`BUS` -> `NPU` -> `KEY` -> `SHELL`), neutralize active vulnerabilities, and reach the Core Uplink.",
        f"- **Current Sector Lock:** Collect **`[{req_mod}]`** (phosphor-green cache) or neutralize every amber/crimson **Active Vuln** on the floor to open the violet **Firewall Gate**.",
        "- **Tactical Actions:**",
        "  - **`[SCAN]`**: Reveal hidden crimson honeypots within 2 tiles and cool Threat by 4%.",
        "  - **`[PATCH]`**: Cleanly neutralize an adjacent vulnerability using `1 PTCH` charge (lowers Threat, grants `+5 CMP`).",
        "  - **`[EXPLOIT]`**: Burn Compute for a zero-day takedown when out of patches (raises Threat%).",
        "  - **`[SNAP]`**: Emergency state rollback to your last clean checkpoint.",
        "",
        "| Turn | Sector | Action | Operator |",
        "| :--- | :--- | :--- | :--- |",
        recent_rows,
        "",
        f"**Top Operators:** {lb_inline}",
        "</details>",
        END_MARKER,
    ]
    return "\n".join(lines)


def sync_files(state: dict[str, Any], repo: str = DEFAULT_REPO) -> None:
    save_state(STATE_PATH, state)
    BOARDS_DIR.mkdir(parents=True, exist_ok=True)
    target_svg = BOARDS_DIR / board_filename(state)
    # Prune older board-*.svg files so only the active turn's SVG lives in the tree
    for old_svg in BOARDS_DIR.glob("board-*.svg"):
        if old_svg != target_svg:
            old_svg.unlink()
    legacy_root_svg = REPO_ROOT / "cyberdeck-board.svg"
    if legacy_root_svg.exists():
        legacy_root_svg.unlink()
    target_svg.write_text(render_board_svg(state), encoding="utf-8")

    readme_text = README_PATH.read_text(encoding="utf-8")
    game_block = build_readme_game_section(state, repo=repo)

    if START_MARKER in readme_text and END_MARKER in readme_text:
        pattern = re.compile(
            re.escape(START_MARKER) + r".*?" + re.escape(END_MARKER),
            re.DOTALL,
        )
        updated = pattern.sub(lambda _m: game_block, readme_text)
    else:
        updated = readme_text.rstrip() + "\n\n" + game_block + "\n"

    README_PATH.write_text(updated, encoding="utf-8")


def parse_issue_command(title: str) -> str | None:
    """
    Accepts `cyberdeck|CMD` or `cyberdeck|CMD|RUN|TURN`.
    """
    m = re.match(r"^cyberdeck\|([A-Za-z]+)(?:\|\d+\|\d+)?$", title.strip(), re.IGNORECASE)
    if not m:
        return None
    return m.group(1).upper()


def main() -> int:
    parser = argparse.ArgumentParser(description="Cyberdeck Vulnerability Run CLI")
    parser.add_argument("--init", action="store_true", help="Initialize fresh state.json, SVG, and README")
    parser.add_argument("--render", action="store_true", help="Re-render SVG and README from current state.json")
    parser.add_argument("--cmd", type=str, help="Execute command directly (N, S, E, W, SCAN, PATCH, EXPLOIT, SNAP, NEW)")
    parser.add_argument("--issue-title", type=str, help="Parse command from GitHub Issue title")
    parser.add_argument("--actor", type=str, default="FantasticRo", help="GitHub username of player")
    parser.add_argument("--repo", type=str, default=DEFAULT_REPO, help="owner/repo for issue links")
    args = parser.parse_args()

    if args.init:
        state = new_game_state(run_number=1, starter=args.actor)
        sync_files(state, repo=args.repo)
        print("Initialized Cyberdeck Run #001 and rendered cyberdeck-board.svg + README.md")
        return 0

    state = load_state(STATE_PATH)

    if args.render:
        sync_files(state, repo=args.repo)
        print("Rendered cyberdeck-board.svg + README.md from existing state.json")
        return 0

    cmd = args.cmd
    if args.issue_title:
        cmd = parse_issue_command(args.issue_title)
        if not cmd:
            print(f"INVALID_TITLE: Could not parse Cyberdeck command from '{args.issue_title}'", file=sys.stderr)
            return 2

    if cmd:
        ok, msg = apply_command(state, cmd, actor=args.actor)
        if not ok:
            print(f"INVALID_MOVE: {msg}", file=sys.stderr)
            return 3
        sync_files(state, repo=args.repo)
        print(f"OK: {msg}")
        return 0

    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
