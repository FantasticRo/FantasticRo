"""
State-to-SVG Generator for Cyberdeck Vulnerability Run.
Renders an 8-bit NES RPG screen (900x484) with:
- Chunky double-border Final Fantasy windows (#e6f4f1 & #00f5d4 over #080b14)
- Left 9x9 Sector Tilemap (16x16 logical pixel sprites at 2px scale = 32x32 tiles)
- Right Status Window (RUN #, SECTOR, CMP bar, PTCH charges, THRT % bar, Cyberdeck Hardware Frame)
- Bottom Command Palette & Battle Log Box
- CRT Scanline Overlay at 0.08 opacity
"""
from __future__ import annotations

import html
from typing import Any

from cyberdeck.engine import MODULES_ORDER, SECTOR_NAMES, get_valid_commands
from cyberdeck.sprites import render_all_sprite_defs, use_sprite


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
    """
    Draw a classic NES Final Fantasy double-border window using crisp 1px outer/inner frames
    and pixel corner notches.
    """
    parts = [
        # Drop shadow / backing
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill_color}"/>',
        # Outer 2px crisp border with 2px stepped NES corners
        f'<rect x="{x + 2}" y="{y}" width="{w - 4}" height="2" fill="{outer_color}"/>',
        f'<rect x="{x + 2}" y="{y + h - 2}" width="{w - 4}" height="2" fill="{outer_color}"/>',
        f'<rect x="{x}" y="{y + 2}" width="2" height="{h - 4}" fill="{outer_color}"/>',
        f'<rect x="{x + w - 2}" y="{y + 2}" width="2" height="{h - 4}" fill="{outer_color}"/>',
        # Corner pixels
        f'<rect x="{x + 2}" y="{y + 2}" width="2" height="2" fill="{outer_color}"/>',
        f'<rect x="{x + w - 4}" y="{y + 2}" width="2" height="2" fill="{outer_color}"/>',
        f'<rect x="{x + 2}" y="{y + h - 4}" width="2" height="2" fill="{outer_color}"/>',
        f'<rect x="{x + w - 4}" y="{y + h - 4}" width="2" height="2" fill="{outer_color}"/>',
        # Inner 1px neon cyan frame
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
    pct: int,
    fill_hex: str,
    bg_hex: str = "#121b33",
    segments: int = 10,
) -> str:
    pct = max(0, min(100, pct))
    seg_gap = 2
    seg_w = (width - (segments - 1) * seg_gap) // segments
    lit = round((pct / 100.0) * segments)
    rects = [
        f'<rect x="{x - 2}" y="{y - 2}" width="{width + 4}" height="{height + 4}" fill="#05070d" stroke="#273b66" stroke-width="1"/>'
    ]
    for i in range(segments):
        sx = x + i * (seg_w + seg_gap)
        color = fill_hex if i < lit else bg_hex
        rects.append(f'<rect x="{sx}" y="{y}" width="{seg_w}" height="{height}" fill="{color}"/>')
    return "\n".join(rects)


def _render_cyberdeck_rig(x: int, y: int, modules: list[str]) -> str:
    """
    Draw an 8-bit hardware Cyberdeck schematic inside the right status box.
    Collecting BUS, NPU, KEY, SHELL lights up each hardware slot in phosphor green / cyan.
    """
    parts = [
        f'<rect x="{x}" y="{y}" width="496" height="86" fill="#060911" stroke="#1b2847" stroke-width="1"/>',
        f'<text x="{x + 12}" y="{y + 18}" font-family="\'Courier New\', Consolas, ui-monospace, monospace" '
        f'font-size="11" font-weight="700" letter-spacing="1" fill="#8b9ea6">CYBERDECK CHASSIS MK-IV // HARDWARE SLOTS</text>',
    ]
    slot_specs = [
        ("BUS", "-1 CMP/STEP", 12),
        ("NPU", "CHEAP SCAN", 132),
        ("KEY", "SAFE EXPLOIT", 252),
        ("SHELL", "ARMOR SHIELD", 372),
    ]
    for mod, perk, offset_x in slot_specs:
        sx = x + offset_x
        sy = y + 28
        installed = mod in modules
        border = "#39ff14" if installed else "#273b66"
        bg = "#0c1f14" if installed else "#0b1020"
        title_col = "#39ff14" if installed else "#5d7881"
        sub_col = "#e6f4f1" if installed else "#3b4d6b"
        led_col = "#39ff14" if installed else "#1b2847"

        parts.extend([
            f'<rect x="{sx}" y="{sy}" width="112" height="46" fill="{bg}" stroke="{border}" stroke-width="1"/>',
            # Gold / dark pins on left edge
            f'<rect x="{sx - 2}" y="{sy + 8}" width="2" height="4" fill="{"#fde047" if installed else "#273b66"}"/>',
            f'<rect x="{sx - 2}" y="{sy + 20}" width="2" height="4" fill="{"#fde047" if installed else "#273b66"}"/>',
            f'<rect x="{sx - 2}" y="{sy + 32}" width="2" height="4" fill="{"#fde047" if installed else "#273b66"}"/>',
            # Status LED
            f'<rect x="{sx + 98}" y="{sy + 6}" width="6" height="6" fill="{led_col}"/>',
            f'<text x="{sx + 8}" y="{sy + 19}" font-family="\'Courier New\', Consolas, ui-monospace, monospace" '
            f'font-size="13" font-weight="700" fill="{title_col}">[{mod}]</text>',
            f'<text x="{sx + 8}" y="{sy + 36}" font-family="\'Courier New\', Consolas, ui-monospace, monospace" '
            f'font-size="9.5" font-weight="700" fill="{sub_col}">{perk if installed else "EMPTY SLOT"}</text>',
        ])
    return "\n".join(parts)


def render_board_svg(state: dict[str, Any]) -> str:
    width, height = 900, 496
    tile_px = 32  # 16x16 logical pixels * 2px

    # Layout coordinates:
    # Left Tilemap Window: x=14, y=16, w=324, h=324 (inner 9*32 = 288x288 at x=32, y=34)
    map_win_x, map_win_y, map_win_w, map_win_h = 14, 16, 324, 324
    grid_origin_x, grid_origin_y = 32, 34

    # Right Status Window: x=352, y=16, w=534, h=324
    stat_win_x, stat_win_y, stat_win_w, stat_win_h = 352, 16, 534, 324

    # Bottom Command & Log Window: x=14, y=352, w=872, h=130
    cmd_win_x, cmd_win_y, cmd_win_w, cmd_win_h = 14, 352, 872, 130

    svg_parts: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" '
        f'shape-rendering="crispEdges" role="img" aria-label="Cyberdeck Vulnerability Run 8-Bit RPG Board">',
        "  <defs>",
        '    <pattern id="scanlines" width="4" height="4" patternUnits="userSpaceOnUse">',
        '      <rect x="0" y="0" width="4" height="2" fill="#000000" fill-opacity="0.08"/>',
        "    </pattern>",
        render_all_sprite_defs(pixel_size=2),
        "  </defs>",
        # Full NES screen void backdrop
        f'  <rect x="0" y="0" width="{width}" height="{height}" fill="#05070d"/>',
        f'  <rect x="2" y="2" width="{width - 4}" height="{height - 4}" fill="#080b14" stroke="#1b2847" stroke-width="2"/>',
    ]

    # 1. LEFT TILEMAP WINDOW
    sec_num = int(state["sector"])
    sec_title = f"SECTOR 0{sec_num}: {SECTOR_NAMES.get(sec_num, 'UNKNOWN')}"
    svg_parts.append(_nes_window(map_win_x, map_win_y, map_win_w, map_win_h, title=sec_title))

    # Render 9x9 tiles + entities
    grid = state["grid"]
    vulns = state["vulns"]
    traps = state["traps"]
    caches = state["caches"]
    px, py = int(state["px"]), int(state["py"])

    for gy in range(9):
        for gx in range(9):
            tx = grid_origin_x + gx * tile_px
            ty = grid_origin_y + gy * tile_px
            cell = grid[gy][gx]
            key = f"{gx},{gy}"

            if cell == "#":
                svg_parts.append(use_sprite("wall", tx, ty))
                continue

            # Base floor pattern alternating cleanly
            floor_sprite = "floor_a" if (gx + gy) % 2 == 0 else "floor_b"
            svg_parts.append(use_sprite(floor_sprite, tx, ty))

            if cell == "F":
                fw_sprite = "firewall_open" if state.get("firewall_open") else "firewall"
                svg_parts.append(use_sprite(fw_sprite, tx, ty))
            elif cell == "X":
                svg_parts.append(use_sprite("exit", tx, ty))

            # Caches
            if key in caches:
                svg_parts.append(use_sprite("cache", tx, ty))

            # Traps (only drawn if revealed)
            if key in traps and traps[key].get("revealed"):
                svg_parts.append(use_sprite("trap", tx, ty))

            # Vulnerabilities
            if key in vulns:
                v_stat = vulns[key]["status"]
                svg_parts.append(
                    use_sprite("vuln" if v_stat == "active" else "patched", tx, ty)
                )

    # Render Runner (@ sprite) on top + subtle targeting reticle
    rx = grid_origin_x + px * tile_px
    ry = grid_origin_y + py * tile_px
    svg_parts.append(f'<rect x="{rx}" y="{ry}" width="32" height="32" fill="none" stroke="#00f5d4" stroke-width="1"/>')
    svg_parts.append(use_sprite("runner", rx, ry))

    # Victory / Breached banner overlay on tilemap if run finished
    if state["status"] != "PLAYING":
        banner_col = "#39ff14" if state["status"] == "VICTORY" else "#ff2a6d"
        banner_txt = "CORE SECURED!" if state["status"] == "VICTORY" else "DECK BREACHED!"
        svg_parts.extend([
            f'<rect x="{grid_origin_x + 16}" y="{grid_origin_y + 108}" width="256" height="68" fill="#080b14" stroke="{banner_col}" stroke-width="2"/>',
            f'<text x="{grid_origin_x + 144}" y="{grid_origin_y + 138}" text-anchor="middle" '
            f'font-family="\'Courier New\', Consolas, ui-monospace, monospace" font-size="20" font-weight="700" fill="{banner_col}">{banner_txt}</text>',
            f'<text x="{grid_origin_x + 144}" y="{grid_origin_y + 160}" text-anchor="middle" '
            f'font-family="\'Courier New\', Consolas, ui-monospace, monospace" font-size="11" font-weight="700" fill="#e6f4f1">CLICK [NEW RUN] BELOW TO DEPLOY</text>',
        ])

    # 2. RIGHT STATUS WINDOW
    svg_parts.append(_nes_window(stat_win_x, stat_win_y, stat_win_w, stat_win_h, title="RUNNER TELEMETRY"))

    sx = stat_win_x + 20
    sy = stat_win_y + 34
    mono = "'Courier New', Consolas, ui-monospace, monospace"

    run_str = f"#{int(state['run']):03d}"
    turn_str = f"{int(state['turn']):03d}"
    score_str = f"{int(state.get('score', 0)):05d}"
    active_vulns = sum(1 for v in vulns.values() if v["status"] == "active")
    fw_label = "OPEN" if state.get("firewall_open") else "LOCKED"
    fw_col = "#39ff14" if state.get("firewall_open") else "#ff2a6d"

    # Top metadata strip
    svg_parts.extend([
        f'<text x="{sx}" y="{sy}" font-family="{mono}" font-size="14" font-weight="700" fill="#8b9ea6">RUN <tspan fill="#e6f4f1">{run_str}</tspan></text>',
        f'<text x="{sx + 118}" y="{sy}" font-family="{mono}" font-size="14" font-weight="700" fill="#8b9ea6">TURN <tspan fill="#e6f4f1">{turn_str}</tspan></text>',
        f'<text x="{sx + 242}" y="{sy}" font-family="{mono}" font-size="14" font-weight="700" fill="#8b9ea6">SECTOR <tspan fill="#00f5d4">{sec_num}/4</tspan></text>',
        f'<text x="{sx + 372}" y="{sy}" font-family="{mono}" font-size="14" font-weight="700" fill="#8b9ea6">SCORE <tspan fill="#ffb703">{score_str}</tspan></text>',
        f'<rect x="{sx}" y="{sy + 10}" width="496" height="1" fill="#1b2847"/>',
    ])

    # CMP (Compute) Gauge
    cmp_val = int(state["cmp"])
    svg_parts.extend([
        f'<text x="{sx}" y="{sy + 36}" font-family="{mono}" font-size="13" font-weight="700" fill="#00f5d4">CMP (COMPUTE)</text>',
        _pixel_bar(sx + 150, sy + 24, 240, 14, cmp_val, "#00f5d4"),
        f'<text x="{sx + 404}" y="{sy + 36}" font-family="{mono}" font-size="13" font-weight="700" fill="#e6f4f1">{cmp_val:3d}/100</text>',
    ])

    # THRT (Threat %) Gauge
    thrt_val = int(state["thrt"])
    thrt_col = "#ff2a6d" if thrt_val >= 60 else ("#ffb703" if thrt_val >= 30 else "#39ff14")
    svg_parts.extend([
        f'<text x="{sx}" y="{sy + 66}" font-family="{mono}" font-size="13" font-weight="700" fill="{thrt_col}">THRT (THREAT)</text>',
        _pixel_bar(sx + 150, sy + 54, 240, 14, thrt_val, thrt_col),
        f'<text x="{sx + 404}" y="{sy + 66}" font-family="{mono}" font-size="13" font-weight="700" fill="{thrt_col}">{thrt_val:3d}%</text>',
    ])

    # PTCH (Patch Charges) + Active Vulns + Gate Status
    ptch_val = int(state["ptch"])
    pips = []
    for i in range(6):
        px_pip = sx + 150 + i * 22
        pip_col = "#39ff14" if i < ptch_val else "#121b33"
        pips.append(f'<rect x="{px_pip}" y="{sy + 84}" width="16" height="14" fill="{pip_col}" stroke="#273b66" stroke-width="1"/>')

    svg_parts.extend([
        f'<text x="{sx}" y="{sy + 96}" font-family="{mono}" font-size="13" font-weight="700" fill="#39ff14">PTCH CHARGES</text>',
        *pips,
        f'<text x="{sx + 290}" y="{sy + 96}" font-family="{mono}" font-size="13" font-weight="700" fill="#e6f4f1">x{ptch_val}</text>',
        f'<text x="{sx + 340}" y="{sy + 96}" font-family="{mono}" font-size="13" font-weight="700" fill="#8b9ea6">GATE: <tspan fill="{fw_col}">{fw_label}</tspan></text>',
    ])

    # Legend / Target Readout Strip
    last_op = html.escape(state.get("last_actor") or "SYSTEM")
    svg_parts.extend([
        f'<rect x="{sx}" y="{sy + 112}" width="496" height="30" fill="#0c1222" stroke="#1b2847" stroke-width="1"/>',
        f'<rect x="{sx + 10}" y="{sy + 121}" width="12" height="12" fill="#00f5d4"/>',
        f'<text x="{sx + 28}" y="{sy + 131}" font-family="{mono}" font-size="11" font-weight="700" fill="#e6f4f1">@({px},{py})</text>',
        f'<rect x="{sx + 98}" y="{sy + 121}" width="12" height="12" fill="#ffb703"/>',
        f'<text x="{sx + 116}" y="{sy + 131}" font-family="{mono}" font-size="11" font-weight="700" fill="#ffb703">VULNS:{active_vulns}</text>',
        f'<rect x="{sx + 196}" y="{sy + 121}" width="12" height="12" fill="#39ff14"/>',
        f'<text x="{sx + 214}" y="{sy + 131}" font-family="{mono}" font-size="11" font-weight="700" fill="#39ff14">CACHE:{len(caches)}</text>',
        f'<text x="{sx + 308}" y="{sy + 131}" font-family="{mono}" font-size="11" font-weight="700" fill="#8b9ea6">LAST OP: <tspan fill="#00f5d4">@{last_op[:12]}</tspan></text>',
    ])

    # Equipped Cyberdeck Hardware Slots
    svg_parts.append(_render_cyberdeck_rig(sx, sy + 154, list(state.get("modules", []))))

    # 3. BOTTOM COMMAND & BATTLE LOG WINDOW
    svg_parts.append(_nes_window(cmd_win_x, cmd_win_y, cmd_win_w, cmd_win_h, title="COMMAND DECK & AUDIT LOG"))

    # Left sub-box inside Bottom Window: Classic FF Command Menu
    valid_map = get_valid_commands(state)
    cmd_menu = [
        ("STEP", any(valid_map[d] for d in ("N", "S", "E", "W"))),
        ("SCAN", valid_map["SCAN"]),
        ("PATCH", valid_map["PATCH"]),
        ("EXPLOIT", valid_map["EXPLOIT"]),
        ("SNAP", valid_map["SNAP"]),
    ]
    menu_x = cmd_win_x + 18
    menu_y = cmd_win_y + 22
    svg_parts.append(f'<rect x="{menu_x}" y="{menu_y}" width="224" height="92" fill="#0c1222" stroke="#273b66" stroke-width="1"/>')

    for idx, (label, is_ready) in enumerate(cmd_menu):
        col_idx = idx % 2
        row_idx = idx // 2
        cx = menu_x + 14 + col_idx * 106
        cy = menu_y + 24 + row_idx * 28
        txt_col = "#00f5d4" if is_ready else "#3b4d6b"
        cursor = "►" if is_ready else "·"
        svg_parts.append(
            f'<text x="{cx}" y="{cy}" font-family="{mono}" font-size="12.5" font-weight="700" fill="{txt_col}">{cursor}{label}</text>'
        )

    # Right sub-box inside Bottom Window: Last 3 Turn Outcomes
    log_x = cmd_win_x + 256
    log_y = cmd_win_y + 22
    svg_parts.append(f'<rect x="{log_x}" y="{log_y}" width="600" height="92" fill="#060911" stroke="#1b2847" stroke-width="1"/>')

    logs = list(state.get("log", []))[-3:]
    for i, line in enumerate(logs):
        ly = log_y + 26 + i * 26
        is_latest = i == len(logs) - 1
        line_col = "#e6f4f1" if is_latest else "#7da4ad"
        prefix = "> " if is_latest else "  "
        clipped = html.escape((prefix + line)[:68])
        svg_parts.append(
            f'<text x="{log_x + 14}" y="{ly}" font-family="{mono}" font-size="12" font-weight="700" fill="{line_col}">{clipped}</text>'
        )

    # 4. CRT SCANLINE OVERLAY (0.08 opacity across viewport)
    svg_parts.append(f'  <rect x="0" y="0" width="{width}" height="{height}" fill="url(#scanlines)"/>')
    svg_parts.append("</svg>\n")
    return "\n".join(svg_parts)
