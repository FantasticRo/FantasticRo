"""
CLI & GitHub Action driver for Shop Jig 002: Zero-Day Strike
(7x7 Minesweeper + Battleship Vulnerability Hunting).
- Parses issue titles like `strike|D4|1|5` or `cyberdeck|D4|1|5` or `strike|SONAR|1|5`
- Updates `cyberdeck/state.json`
- Renders unique per-turn `cyberdeck/boards/board-r<R>-t<T>.svg` (zero Fastly stale cache!)
- Rewrites ONLY `<!-- CYBERDECK-GAME:START --> ... <!-- CYBERDECK-GAME:END -->` at the bottom of `README.md`.
"""
from __future__ import annotations

import argparse
import html
import re
import sys
import urllib.parse
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from cyberdeck.engine import (
    COLS,
    GRID_SIZE,
    ROWS,
    apply_command,
    load_state,
    new_game_state,
    rc_to_coord,
    save_state,
)
from cyberdeck.ui_bridge import render_board_and_alt

START_MARKER = "<!-- CYBERDECK-GAME:START -->"
END_MARKER = "<!-- CYBERDECK-GAME:END -->"

STATE_PATH = REPO_ROOT / "cyberdeck" / "state.json"
BOARDS_DIR = REPO_ROOT / "cyberdeck" / "boards"
README_PATH = REPO_ROOT / "README.md"
DEFAULT_REPO = "FantasticRo/FantasticRo"


def board_filename(state: dict[str, Any]) -> str:
    return f"board-r{int(state['run'])}-t{int(state['turn'])}.svg"


def strike_link(repo: str, cmd: str, run_num: int, turn_num: int, label: str) -> str:
    title = f"cyberdeck|{cmd}|{run_num}|{turn_num}"
    body = (
        f"Fire Zero-Day probe at **{cmd}** on Board #{run_num:03d}.\n\n"
        "Click **Submit new issue** below. The GitHub Action will resolve your strike, "
        "cascade any 0-zones, redraw the 8-bit radar board, and close this issue in ~5 seconds."
    )
    q = urllib.parse.urlencode({"title": title, "body": body})
    url = f"https://github.com/{repo}/issues/new?{q}"
    return f"[**`{label}`**]({url})"


def render_cell_button(
    repo: str,
    coord: str,
    cell_info: dict[str, Any] | None,
    run_num: int,
    turn_num: int,
    hunting: bool,
) -> str:
    if cell_info is None:
        if hunting:
            return strike_link(repo, coord, run_num, turn_num, coord)
        return f"`{coord}`"

    kind = cell_info.get("kind")
    if kind == "sunk":
        return "🛡️"
    if kind == "hit":
        return "🐞"
    adj = int(cell_info.get("adj", 0))
    if adj == 0:
        return "·"
    return f"`{adj}`"


def build_readme_game_section(
    state: dict[str, Any], repo: str = DEFAULT_REPO, alt_text: str = ""
) -> str:
    if not alt_text:
        _svg, alt_text = render_board_and_alt(state)
    run_num = int(state["run"])
    turn_num = int(state["turn"])
    shots = int(state.get("shots", 0))
    hits = int(state.get("hits", 0))
    total_seg = int(state.get("total_segments", 11))
    sunk_cnt = len(state.get("sunk_chains", []))
    hunting = state.get("status") == "HUNTING"
    revealed = state.get("revealed", {})

    board_img = (
        f'<img src="./cyberdeck/boards/{board_filename(state)}" width="860" '
        f'alt="{html.escape(alt_text, quote=True)}">'
    )

    # Build clickable 7x7 coordinate matrix right below the SVG!
    col_header = "| 🎯 | " + " | ".join(f"**{c}**" for c in COLS) + " |"
    col_align = "| :---: | " + " | ".join(":---:" for _ in COLS) + " |"
    matrix_rows: list[str] = [col_header, col_align]
    for r_idx, r_ch in enumerate(ROWS):
        row_cells = [
            render_cell_button(
                repo,
                rc_to_coord(r_idx, c_idx),
                revealed.get(rc_to_coord(r_idx, c_idx)),
                run_num,
                turn_num,
                hunting,
            )
            for c_idx in range(GRID_SIZE)
        ]
        matrix_rows.append(f"| **{r_ch}** | " + " | ".join(row_cells) + " |")

    # Tactical Bar (SONAR Ping or NEW BOARD)
    sonar_left = int(state.get("sonar_left", 0))
    if hunting:
        if sonar_left > 0:
            tactical_bar = (
                f"**TACTICAL:** {strike_link(repo, 'SONAR', run_num, turn_num, '[📡 SONAR PING (1 LEFT)]')} "
                "<sub>(Auto-locks onto 1 guaranteed unhit vulnerability segment)</sub>"
            )
        else:
            tactical_bar = "<sub>**TACTICAL:** `[📡 SONAR EXPENDED]` · Use the Minesweeper proximity numbers (`1`-`8`) to triangulate remaining chains!</sub>"
    else:
        tactical_bar = (
            f"🏆 **SECTOR CLEARED IN `{shots}` PROBES!** &nbsp; "
            f"{strike_link(repo, 'NEW', run_num, turn_num, '[🚀 DEPLOY NEXT SECTOR BOARD]')}"
        )

    # Recent strikes & Leaderboard
    recent = list(state.get("recent_moves", []))[:5]
    if recent:
        recent_rows = "\n".join(
            f"| `#{m['turn']}` | **`{m['coord']}`** | {m['result']} | [@{m['actor']}](https://github.com/{m['actor']}) |"
            for m in recent
        )
    else:
        recent_rows = "| `#0` | **`BOOT`** | INITIAL PERIMETER SWEEP | System |"

    lb = state.get("leaderboard", {})
    # Sort by sinks desc, hits desc, probes desc
    def _lb_key(kv: tuple[str, Any]) -> tuple[int, int, int, str]:
        u, v = kv
        if isinstance(v, dict):
            return (-int(v.get("sinks", 0)), -int(v.get("hits", 0)), -int(v.get("probes", 0)), u)
        return (0, 0, -int(v), u)

    sorted_lb = sorted(lb.items(), key=_lb_key)[:8]
    if sorted_lb:
        lb_parts = []
        for user, stats in sorted_lb:
            if isinstance(stats, dict):
                h, s, p = stats.get("hits", 0), stats.get("sinks", 0), stats.get("probes", 0)
                lb_parts.append(f"[@{user}](https://github.com/{user}) (`{h}` hits · `{s}` patched · `{p}` probes)")
            else:
                lb_parts.append(f"[@{user}](https://github.com/{user}) (`{stats}` probes)")
        lb_inline = " · ".join(lb_parts)
    else:
        lb_inline = "_Fire the first probe to claim top spot on the ledger._"

    lines = [
        START_MARKER,
        "---",
        "",
        "#### Shop Jig 002 · Zero-Day Strike",
        "",
        "<sub>Click any coordinate below (<code>A1</code> to <code>G7</code>) and hit <b>Submit new issue</b> to fire a probe.</sub>",
        "",
        board_img,
        "",
        *matrix_rows,
        "",
        tactical_bar,
        "",
        "<details>",
        "<summary><sub><b>How It Works &amp; Security Researcher Leaderboard</b></sub></summary>",
        "",
        "- **Battleship Chains:** 4 hidden multi-tile exploit chains (`KERN-RCE` 4x, `AUTH-BYP` 3x, `SQLI-WORM` 2x, `SSRF-PIV` 2x = 11 total segments) are lurking in the 7x7 sector.",
        "- **Minesweeper Radar:** Missing a chain isn't wasted! Every miss reveals the exact count (`1`-`8`) of vulnerability segments in the 8 surrounding tiles, and `0`-count zones **auto-cascade** open in a single click.",
        "- **Sink to Patch:** Hit every segment of an exploit chain (`🐞`) to sink &amp; patch it (`🛡️`) and install its hardware module (`[BUS]`, `[NPU]`, `[KEY]`, `[SHELL]`) into the Cyberdeck.",
        "",
        "| Probe | Target | Outcome | Researcher |",
        "| :--- | :--- | :--- | :--- |",
        recent_rows,
        "",
        f"**Top Researchers:** {lb_inline}",
        "</details>",
        END_MARKER,
    ]
    return "\n".join(lines)


def sync_files(state: dict[str, Any], repo: str = DEFAULT_REPO) -> None:
    save_state(STATE_PATH, state)
    BOARDS_DIR.mkdir(parents=True, exist_ok=True)
    target_svg = BOARDS_DIR / board_filename(state)
    for old_svg in BOARDS_DIR.glob("board-*.svg"):
        if old_svg != target_svg:
            old_svg.unlink()
    legacy_root_svg = REPO_ROOT / "cyberdeck-board.svg"
    if legacy_root_svg.exists():
        legacy_root_svg.unlink()
    svg_text, alt_text = render_board_and_alt(state)
    target_svg.write_text(svg_text, encoding="utf-8")

    readme_text = README_PATH.read_text(encoding="utf-8")
    game_block = build_readme_game_section(state, repo=repo, alt_text=alt_text)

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
    Accepts `cyberdeck|<CMD>` or `strike|<CMD>` with optional `|<RUN>|<TURN>`.
    Examples: `cyberdeck|D4|1|2`, `cyberdeck|SONAR|1|2`, `cyberdeck|NEW|1|15`
    """
    m = re.match(
        r"^(?:cyberdeck|strike)\|([A-Za-z0-9]+)(?:\|\d+\|\d+)?$",
        title.strip(),
        re.IGNORECASE,
    )
    if not m:
        return None
    return m.group(1).upper()


def main() -> int:
    parser = argparse.ArgumentParser(description="Zero-Day Strike CLI")
    parser.add_argument("--init", action="store_true", help="Initialize fresh Board #001")
    parser.add_argument("--render", action="store_true", help="Re-render SVG and README from state.json")
    parser.add_argument("--cmd", type=str, help="Execute command directly (A1..G7, SONAR, NEW)")
    parser.add_argument("--issue-title", type=str, help="Parse command from GitHub Issue title")
    parser.add_argument("--actor", type=str, default="FantasticRo", help="GitHub username of player")
    parser.add_argument("--repo", type=str, default=DEFAULT_REPO, help="owner/repo for issue links")
    args = parser.parse_args()

    if args.init:
        existing_lb = {}
        if STATE_PATH.exists():
            try:
                old = load_state(STATE_PATH)
                existing_lb = old.get("leaderboard", {})
            except Exception:
                existing_lb = {}
        state = new_game_state(run_number=1, leaderboard=existing_lb, starter=args.actor)
        sync_files(state, repo=args.repo)
        print("Initialized Zero-Day Strike Board #001 and rendered SVG + README.md")
        return 0

    state = load_state(STATE_PATH)

    if args.render:
        sync_files(state, repo=args.repo)
        print("Rendered SVG + README.md from existing state.json")
        return 0

    cmd = args.cmd
    if args.issue_title:
        cmd = parse_issue_command(args.issue_title)
        if not cmd:
            print(f"INVALID_TITLE: Could not parse command from '{args.issue_title}'", file=sys.stderr)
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
