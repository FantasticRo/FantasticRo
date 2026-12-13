"""
State-to-SVG Generator for Shop Jig 002: Zero-Day Strike
(7x7 Minesweeper + Battleship Vulnerability Hunting).
Renders an 8-bit NES screen (900x496) with:
- Chunky double-border Final Fantasy windows (#e6f4f1 outer + #00f5d4 inner over #080b14)
- Left 7x7 Sector Radar Grid (A..G rows, 1..7 cols, 38x38 tiles with crisp pixel digits & sprites)
- Right Exploit Chain Fleet & Cyberdeck Hardware Telemetry Box
- Bottom Tactical Status & 3-Line Live Strike Log
- Subtle 0.08 opacity CRT scanlines
"""
from __future__ import annotations

import html
from typing import Any

from cyberdeck.engine import COLS, GRID_SIZE, ROWS, get_chains_status, rc_to_coord
from cyberdeck.sprites import render_all_sprite_defs, use_digit, use_sprite


def _nes_window(
    x: int,
    y: int,
    w: int,
    h: int,
    outer_color: str = "#e6f4f1",
    inner_color: str = "#00f5d4",
    fill_color: str = "#080b14",
    title: str = "",
) -> str:
    parts = [
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill_color}"/>',
        f'<rect x="{x + 2}" y="{y}" width="{w - 4}" height="2" fill="{outer_color}"/>',
        f'<rect x="{x + 2}" y="{y + h - 2}" width="{w - 4}" height="2" fill="{outer_color}"/>',
        f'<rect x="{x}" y="{y + 2}" width="2" height="{h - 4}" fill="{outer_color}"/>',
        f'<rect x="{x + w - 2}" y="{y + 2}" width="2" height="{h - 4}" fill="{outer_color}"/>',
        f'<rect x="{x + 2}" y="{y + 2}" width="2" height="2" fill="{outer_color}"/>',
        f'<rect x="{x + w - 4}" y="{y + 2}" width="2" height="2" fill="{outer_color}"/>',
        f'<rect x="{x + 2}" y="{y + h - 4}" width="2" height="2" fill="{outer_color}"/>',
        f'<rect x="{x + w - 4}" y="{y + h - 4}" width="2" height="2" fill="{outer_color}"/>',
        f'<rect x="{x + 5}" y="{y + 5}" width="{w - 10}" height="{h - 10}" fill="none" stroke="{inner_color}" stroke-width="1"/>',
    ]
    if title:
        tw = int(len(title) * 7.8) + 18
        tx = x + 16
        parts.append(f'<rect x="{tx}" y="{y - 4}" width="{tw}" height="15" fill="{fill_color}"/>')
        parts.append(
            f'<text x="{tx + 8}" y="{y + 7}" font-family="\'Courier New\', Consolas, ui-monospace, monospace" '
            f'font-size="11" font-weight="700" letter-spacing="1.2" fill="{inner_color}">{html.escape(title)}</text>'
        )
    return "\n".join(parts)


def _pixel_bar(
    x: int,
    y: int,
    width: int,
    height: int,
    lit: int,
    total: int,
    fill_hex: str,
    bg_hex: str = "#121b33",
) -> str:
    seg_gap = 3
    seg_w = (width - (total - 1) * seg_gap) // total
    rects = [
        f'<rect x="{x - 2}" y="{y - 2}" width="{width + 4}" height="{height + 4}" fill="#05070d" stroke="#273b66" stroke-width="1"/>'
    ]
    for i in range(total):
        sx = x + i * (seg_w + seg_gap)
        color = fill_hex if i < lit else bg_hex
        rects.append(f'<rect x="{sx}" y="{y}" width="{seg_w}" height="{height}" fill="{color}"/>')
    return "\n".join(rects)


def _render_cyberdeck_slots(x: int, y: int, modules: list[str]) -> str:
    parts = [
        f'<rect x="{x}" y="{y}" width="494" height="68" fill="#060911" stroke="#1b2847" stroke-width="1"/>',
        f'<text x="{x + 12}" y="{y + 16}" font-family="\'Courier New\', Consolas, ui-monospace, monospace" '
        f'font-size="10.5" font-weight="700" letter-spacing="1" fill="#8b9ea6">CYBERDECK HARDWARE MODULES (UNLOCKED BY SINKING CHAINS)</text>',
    ]
    slot_specs = [
        ("BUS", "SSRF-PIV (2X)", 12),
        ("NPU", "SQLI-WORM (2X)", 132),
        ("KEY", "AUTH-BYP (3X)", 252),
        ("SHELL", "KERN-RCE (4X)", 372),
    ]
    for mod, src, ox in slot_specs:
        sx = x + ox
        sy = y + 24
        installed = mod in modules
        border = "#39ff14" if installed else "#273b66"
        bg = "#0c1f14" if installed else "#0b1020"
        title_col = "#39ff14" if installed else "#5d7881"
        sub_col = "#e6f4f1" if installed else "#3b4d6b"
        led_col = "#39ff14" if installed else "#1b2847"
        parts.extend([
            f'<rect x="{sx}" y="{sy}" width="110" height="36" fill="{bg}" stroke="{border}" stroke-width="1"/>',
            f'<rect x="{sx + 96}" y="{sy + 5}" width="6" height="6" fill="{led_col}"/>',
            f'<text x="{sx + 8}" y="{sy + 15}" font-family="\'Courier New\', Consolas, ui-monospace, monospace" '
            f'font-size="12" font-weight="700" fill="{title_col}">[{mod}]</text>',
            f'<text x="{sx + 8}" y="{sy + 29}" font-family="\'Courier New\', Consolas, ui-monospace, monospace" '
            f'font-size="9" font-weight="700" fill="{sub_col}">{"INSTALLED" if installed else src}</text>',
        ])
    return "\n".join(parts)


def render_board_svg(state: dict[str, Any]) -> str:
    width, height = 900, 496
    mono = "'Courier New', Consolas, ui-monospace, monospace"

    # Left 7x7 Radar Grid Window: x=14, y=16, w=326, h=332
    map_win_x, map_win_y, map_win_w, map_win_h = 14, 16, 326, 332
    cell_pitch = 38
    spr_px = 32
    spr_pad = (cell_pitch - spr_px) // 2  # 3px
    grid_origin_x = map_win_x + 42
    grid_origin_y = map_win_y + 46

    # Right Fleet & Telemetry Window: x=352, y=16, w=534, h=332
    stat_win_x, stat_win_y, stat_win_w, stat_win_h = 352, 16, 534, 332

    # Bottom Legend & Battle Log Window: x=14, y=360, w=872, h=122
    cmd_win_x, cmd_win_y, cmd_win_w, cmd_win_h = 14, 360, 872, 122

    svg_parts: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" '
        f'shape-rendering="crispEdges" role="img" aria-label="Zero-Day Strike 8-Bit Battleship Vulnerability Board">',
        "  <defs>",
        '    <pattern id="scanlines" width="4" height="4" patternUnits="userSpaceOnUse">',
        '      <rect x="0" y="0" width="4" height="2" fill="#000000" fill-opacity="0.08"/>',
        "    </pattern>",
        render_all_sprite_defs(pixel_size=2, tile_px=spr_px),
        "  </defs>",
        f'  <rect x="0" y="0" width="{width}" height="{height}" fill="#05070d"/>',
        f'  <rect x="2" y="2" width="{width - 4}" height="{height - 4}" fill="#080b14" stroke="#1b2847" stroke-width="2"/>',
    ]

    # 1. LEFT 7x7 BATTLESHIP + MINESWEEPER RADAR GRID
    svg_parts.append(_nes_window(map_win_x, map_win_y, map_win_w, map_win_h, title="SECTOR RADAR [7X7]"))

    # Column headers 1..7
    for c_idx, col_ch in enumerate(COLS):
        cx = grid_origin_x + c_idx * cell_pitch + cell_pitch // 2
        cy = grid_origin_y - 10
        svg_parts.append(
            f'<text x="{cx}" y="{cy}" text-anchor="middle" font-family="{mono}" '
            f'font-size="13" font-weight="700" fill="#00f5d4">{col_ch}</text>'
        )

    # Row headers A..G
    for r_idx, row_ch in enumerate(ROWS):
        rx = grid_origin_x - 16
        ry = grid_origin_y + r_idx * cell_pitch + cell_pitch // 2 + 5
        svg_parts.append(
            f'<text x="{rx}" y="{ry}" text-anchor="middle" font-family="{mono}" '
            f'font-size="13" font-weight="700" fill="#00f5d4">{row_ch}</text>'
        )

    # Grid backdrop frame
    grid_span = GRID_SIZE * cell_pitch
    svg_parts.append(
        f'<rect x="{grid_origin_x - 2}" y="{grid_origin_y - 2}" width="{grid_span + 4}" height="{grid_span + 4}" '
        f'fill="#05070d" stroke="#273b66" stroke-width="1"/>'
    )

    revealed = state.get("revealed", {})
    last_coord = state.get("last_coord", "")

    for r_idx in range(GRID_SIZE):
        for c_idx in range(GRID_SIZE):
            coord = rc_to_coord(r_idx, c_idx)
            cell_x = grid_origin_x + c_idx * cell_pitch
            cell_y = grid_origin_y + r_idx * cell_pitch
            sx = cell_x + spr_pad
            sy = cell_y + spr_pad

            svg_parts.append(
                f'<rect x="{cell_x}" y="{cell_y}" width="{cell_pitch}" height="{cell_pitch}" '
                f'fill="#070a12" stroke="#111a30" stroke-width="1"/>'
            )

            cell_info = revealed.get(coord)
            if cell_info is None:
                svg_parts.append(use_sprite("fog", sx, sy))
            else:
                kind = cell_info.get("kind")
                if kind == "sunk":
                    svg_parts.append(use_sprite("chain_patched", sx, sy))
                elif kind == "hit":
                    svg_parts.append(use_sprite("vuln_hit", sx, sy))
                else:
                    adj = int(cell_info.get("adj", 0))
                    if adj == 0:
                        svg_parts.append(use_sprite("clear_0", sx, sy))
                    else:
                        svg_parts.append(use_sprite("radar_bg", sx, sy))
                        svg_parts.append(use_digit(adj, sx, sy))

            if coord == last_coord:
                ret_col = "#39ff14" if (cell_info and cell_info.get("kind") == "sunk") else (
                    "#ffb703" if (cell_info and cell_info.get("kind") == "hit") else "#00f5d4"
                )
                svg_parts.append(
                    f'<rect x="{cell_x + 1}" y="{cell_y + 1}" width="{cell_pitch - 2}" height="{cell_pitch - 2}" '
                    f'fill="none" stroke="{ret_col}" stroke-width="2"/>'
                )

    if state.get("status") == "CLEARED":
        svg_parts.extend([
            f'<rect x="{grid_origin_x + 8}" y="{grid_origin_y + 96}" width="250" height="72" fill="#080b14" stroke="#39ff14" stroke-width="2"/>',
            f'<text x="{grid_origin_x + 133}" y="{grid_origin_y + 128}" text-anchor="middle" '
            f'font-family="{mono}" font-size="19" font-weight="700" fill="#39ff14">SECTOR PATCHED!</text>',
            f'<text x="{grid_origin_x + 133}" y="{grid_origin_y + 151}" text-anchor="middle" '
            f'font-family="{mono}" font-size="11" font-weight="700" fill="#e6f4f1">CLICK [NEW BOARD] BELOW TO REDEPLOY</text>',
        ])

    # 2. RIGHT TELEMETRY & EXPLOIT CHAIN TRACKER
    svg_parts.append(_nes_window(stat_win_x, stat_win_y, stat_win_w, stat_win_h, title="EXPLOIT FLEET & TELEMETRY"))

    sx = stat_win_x + 20
    sy = stat_win_y + 34
    run_str = f"#{int(state['run']):03d}"
    shots = int(state.get("shots", 0))
    hits = int(state.get("hits", 0))
    total_seg = int(state.get("total_segments", 11))
    unprobed_cnt = GRID_SIZE * GRID_SIZE - len(revealed)
    acc_pct = round((hits / shots) * 100) if shots > 0 else 100

    svg_parts.extend([
        f'<text x="{sx}" y="{sy}" font-family="{mono}" font-size="13.5" font-weight="700" fill="#8b9ea6">BOARD <tspan fill="#e6f4f1">{run_str}</tspan></text>',
        f'<text x="{sx + 118}" y="{sy}" font-family="{mono}" font-size="13.5" font-weight="700" fill="#8b9ea6">PROBES <tspan fill="#00f5d4">{shots:02d}</tspan></text>',
        f'<text x="{sx + 236}" y="{sy}" font-family="{mono}" font-size="13.5" font-weight="700" fill="#8b9ea6">HITS <tspan fill="#ffb703">{hits:02d}/{total_seg}</tspan></text>',
        f'<text x="{sx + 366}" y="{sy}" font-family="{mono}" font-size="13.5" font-weight="700" fill="#8b9ea6">FOG <tspan fill="#e6f4f1">{unprobed_cnt:02d}</tspan> LEFT</text>',
        f'<rect x="{sx}" y="{sy + 10}" width="494" height="1" fill="#1b2847"/>',
    ])

    bar_col = "#39ff14" if hits == total_seg else "#00f5d4"
    svg_parts.extend([
        f'<text x="{sx}" y="{sy + 34}" font-family="{mono}" font-size="12.5" font-weight="700" fill="#00f5d4">ZERO-DAYS FOUND</text>',
        _pixel_bar(sx + 150, sy + 22, 236, 14, hits, total_seg, bar_col),
        f'<text x="{sx + 400}" y="{sy + 34}" font-family="{mono}" font-size="12.5" font-weight="700" fill="#e6f4f1">ACC {acc_pct:3d}%</text>',
    ])

    chains_pub = get_chains_status(state)
    fleet_y = sy + 50
    svg_parts.append(
        f'<rect x="{sx}" y="{fleet_y}" width="494" height="156" fill="#060911" stroke="#1b2847" stroke-width="1"/>'
    )
    svg_parts.append(
        f'<text x="{sx + 12}" y="{fleet_y + 18}" font-family="{mono}" font-size="10.5" font-weight="700" letter-spacing="1" fill="#8b9ea6">'
        f'TARGET EXPLOIT CHAINS (SINK ALL SEGMENTS TO PATCH)</text>'
    )

    for idx, ch in enumerate(chains_pub):
        ry = fleet_y + 38 + idx * 30
        is_sunk = ch["sunk"]
        c_hits = ch["hits"]
        c_len = ch["length"]
        name_col = "#39ff14" if is_sunk else ("#ffb703" if c_hits > 0 else "#e6f4f1")
        status_txt = f"PATCHED -> [{ch['module']}]" if is_sunk else (
            f"DAMAGED ({c_hits}/{c_len})" if c_hits > 0 else f"HIDDEN ({c_len} TILES)"
        )
        status_col = "#39ff14" if is_sunk else ("#ffb703" if c_hits > 0 else "#5d7881")

        svg_parts.append(
            f'<text x="{sx + 12}" y="{ry + 4}" font-family="{mono}" font-size="12.5" font-weight="700" fill="{name_col}">{ch["id"]}</text>'
        )

        for seg_i in range(c_len):
            px_seg = sx + 136 + seg_i * 26
            if is_sunk:
                seg_fill, seg_stroke = "#39ff14", "#1b8a08"
            elif seg_i < c_hits:
                seg_fill, seg_stroke = "#ff2a6d", "#ffb703"
            else:
                seg_fill, seg_stroke = "#121b33", "#273b66"
            svg_parts.append(
                f'<rect x="{px_seg}" y="{ry - 9}" width="20" height="14" fill="{seg_fill}" stroke="{seg_stroke}" stroke-width="1"/>'
            )

        svg_parts.append(
            f'<text x="{sx + 266}" y="{ry + 4}" font-family="{mono}" font-size="11.5" font-weight="700" fill="{status_col}">{status_txt}</text>'
        )

    svg_parts.append(_render_cyberdeck_slots(sx, sy + 216, list(state.get("modules", []))))

    # 3. BOTTOM VISUAL KEY & LIVE STRIKE LOG WINDOW
    svg_parts.append(_nes_window(cmd_win_x, cmd_win_y, cmd_win_w, cmd_win_h, title="RADAR KEY & STRIKE LOG"))

    key_x = cmd_win_x + 18
    key_y = cmd_win_y + 20
    svg_parts.extend([
        f'<rect x="{key_x}" y="{key_y}" width="246" height="86" fill="#0c1222" stroke="#273b66" stroke-width="1"/>',
        f'<rect x="{key_x + 12}" y="{key_y + 11}" width="12" height="12" fill="#ff2a6d" stroke="#ffb703" stroke-width="1"/>',
        f'<text x="{key_x + 32}" y="{key_y + 21}" font-family="{mono}" font-size="11" font-weight="700" fill="#ffb703">ACTIVE ZERO-DAY HIT</text>',
        f'<rect x="{key_x + 12}" y="{key_y + 31}" width="12" height="12" fill="#39ff14" stroke="#113d1e" stroke-width="1"/>',
        f'<text x="{key_x + 32}" y="{key_y + 41}" font-family="{mono}" font-size="11" font-weight="700" fill="#39ff14">SUNK &amp; PATCHED CHAIN</text>',
        f'<rect x="{key_x + 12}" y="{key_y + 51}" width="12" height="12" fill="#080b14" stroke="#00f5d4" stroke-width="1"/>',
        f'<text x="{key_x + 15}" y="{key_y + 61}" font-family="{mono}" font-size="10" font-weight="700" fill="#00f5d4">2</text>',
        f'<text x="{key_x + 32}" y="{key_y + 61}" font-family="{mono}" font-size="11" font-weight="700" fill="#e6f4f1">ADJACENT VULNS (1-8)</text>',
        f'<text x="{key_x + 12}" y="{key_y + 79}" font-family="{mono}" font-size="10.5" font-weight="700" fill="#8b9ea6">LAST OP: <tspan fill="#00f5d4">@{html.escape(str(state.get("last_actor", "SYSTEM"))[:15])}</tspan></text>',
    ])

    log_x = cmd_win_x + 276
    log_y = cmd_win_y + 20
    svg_parts.append(f'<rect x="{log_x}" y="{log_y}" width="580" height="86" fill="#060911" stroke="#1b2847" stroke-width="1"/>')

    logs = list(state.get("log", []))[-3:]
    for i, line in enumerate(logs):
        ly = log_y + 24 + i * 24
        is_latest = i == len(logs) - 1
        line_col = "#e6f4f1" if is_latest else "#7da4ad"
        prefix = "> " if is_latest else "  "
        clipped = html.escape((prefix + line)[:66])
        svg_parts.append(
            f'<text x="{log_x + 14}" y="{ly}" font-family="{mono}" font-size="11.5" font-weight="700" fill="{line_col}">{clipped}</text>'
        )

    svg_parts.append(f'  <rect x="0" y="0" width="{width}" height="{height}" fill="url(#scanlines)"/>')
    svg_parts.append("</svg>\n")
    return "\n".join(svg_parts)
