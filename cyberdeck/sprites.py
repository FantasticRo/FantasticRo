"""
16x16 8-bit NES Sprite Matrix Definitions for Shop Jig 002: Zero-Day Strike
(7x7 Minesweeper + Battleship Vulnerability Hunting).
Every logical pixel is mapped to a tight 8-bit palette and rendered as run-length
merged <path> symbols with shape-rendering="crispEdges".
"""
from __future__ import annotations

PALETTE: dict[str, str] = {
    "K": "#05070d",  # Deep void black
    "N": "#080b14",  # NES window navy
    "B": "#0e1528",  # Unprobed tile base
    "T": "#1b2847",  # Tile bevel / grid trim
    "L": "#2a3f6e",  # Highlight steel bevel
    "S": "#5d7881",  # Muted slate
    "W": "#e6f4f1",  # Crisp off-white
    "C": "#00f5d4",  # Electric cyan (1-count / HUD accent)
    "Z": "#4cc9f0",  # Sky cyan (2-count / Sonar)
    "A": "#ffb703",  # Warning amber (Active HIT / 3-count)
    "R": "#ff2a6d",  # Crimson core (Active HIT core / 4+ count)
    "r": "#9e1440",  # Dark crimson shadow
    "G": "#39ff14",  # Phosphor green (Sunk & Patched Chain!)
    "D": "#113d1e",  # Dark emerald backing for Patched Chain
    "V": "#7209b7",  # Violet accent
}


def _check_grid(name: str, rows: list[str]) -> list[str]:
    if len(rows) != 16 or any(len(r) != 16 for r in rows):
        raise ValueError(f"Sprite {name} must be 16x16")
    return rows


# 16x16 logical pixel sprites (at pixel_size=2 -> 32x32 px; at pixel_size=3 -> 48x48 px)
SPRITES: dict[str, list[str]] = {
    # Unprobed encrypted sector node (beveled 8-bit server block with crosshair dot)
    "fog": _check_grid("fog", [
        "TTTTTTTTTTTTTTTK",
        "TLLLLLLLLLLLLLLK",
        "TLBBBBBBBBBBBBLK",
        "TLBTTTTTTTTTTBLK",
        "TLBTBBBBBBBBTBLK",
        "TLBTBBBBBBBBTBLK",
        "TLBTBBTTTTBBTBLK",
        "TLBTBBTLLTBBTBLK",
        "TLBTBBTLLTBBTBLK",
        "TLBTBBTTTTBBTBLK",
        "TLBTBBBBBBBBTBLK",
        "TLBTBBBBBBBBTBLK",
        "TLBTTTTTTTTTTBLK",
        "TLBBBBBBBBBBBBLK",
        "TKKKKKKKKKKKKKKK",
        "KKKKKKKKKKKKKKKK",
    ]),
    # Probed clean tile with 0 adjacent vulns (recessed dark circuit trace, auto-cascades!)
    "clear_0": _check_grid("clear_0", [
        "KKKKKKKKKKKKKKKK",
        "KNNNNNNNNNNNNNNK",
        "KNNNNNNNNNNNNNNK",
        "KNNNNTNNNNTNNNNK",
        "KNNNNTNNNNTNNNNK",
        "KNNNNNNNNNNNNNNK",
        "KNNNNNNTTNNNNNNK",
        "KNNNNNNTTNNNNNNK",
        "KNNNNNNNNNNNNNNK",
        "KNNNNTNNNNTNNNNK",
        "KNNNNTNNNNTNNNNK",
        "KNNNNNNNNNNNNNNK",
        "KNNNNNNNNNNNNNNK",
        "KNNNNNNNNNNNNNNK",
        "KKKKKKKKKKKKKKKK",
        "KKKKKKKKKKKKKKKK",
    ]),
    # Probed miss tile frame (Minesweeper proximity number 1..8 overlaid in crisp pixel digits)
    "radar_bg": _check_grid("radar_bg", [
        "KKKKKKKKKKKKKKKK",
        "KTTTTTTTTTTTTTTK",
        "KTNNNNNNNNNNNNTK",
        "KTNNNNNNNNNNNNTK",
        "KTNNNNNNNNNNNNTK",
        "KTNNNNNNNNNNNNTK",
        "KTNNNNNNNNNNNNTK",
        "KTNNNNNNNNNNNNTK",
        "KTNNNNNNNNNNNNTK",
        "KTNNNNNNNNNNNNTK",
        "KTNNNNNNNNNNNNTK",
        "KTNNNNNNNNNNNNTK",
        "KTNNNNNNNNNNNNTK",
        "KTNNNNNNNNNNNNTK",
        "KTTTTTTTTTTTTTTK",
        "KKKKKKKKKKKKKKKK",
    ]),
    # Active Vulnerability HIT! (Exploit segment exposed, chain still live: amber + crimson core)
    "vuln_hit": _check_grid("vuln_hit", [
        "KKKKKKKKKKKKKKKK",
        "KAAA........AAAK",
        "KAA..AAAAAA..AAK",
        "KA..AARRRRAA..AK",
        "K..AARRRRRRAA..K",
        "K..ARRRWWRRRA..K",
        "K.AARRWWWWWRRA.K",
        "K.AARRWKKWWRRA.K",
        "K.AARRWKKWWRRA.K",
        "K.AARRWWWWWRRA.K",
        "K..ARRRWWRRRA..K",
        "K..AARRRRRRAA..K",
        "KA..AARRRRAA..AK",
        "KAA..AAAAAA..AAK",
        "KAAA........AAAK",
        "KKKKKKKKKKKKKKKK",
    ]),
    # Sunk / Fully Patched Exploit Chain segment! (Phosphor green hardware lock module)
    "chain_patched": _check_grid("chain_patched", [
        "KKKKKKKKKKKKKKKK",
        "KGGGGGGGGGGGGGGK",
        "KGDDDDDDDDDDDDGK",
        "KGDGGGGGGGGGGDGK",
        "KGDGDDDDDDDDGDGK",
        "KGDGDDDDDDGGDGDK",
        "KGDGDDDDDGGGDGDK",
        "KGDGDGGDGGGDDGDK",
        "KGDGDGGGGDDDDGDK",
        "KGDGDDGGGDDDDGDK",
        "KGDGDDDGDDDDDGDK",
        "KGDGDDDDDDDDGDGK",
        "KGDGGGGGGGGGGDGK",
        "KGDDDDDDDDDDDDGK",
        "KGGGGGGGGGGGGGGK",
        "KKKKKKKKKKKKKKKK",
    ]),
}

# Crisp 5x7 pixel bitmap digits for Minesweeper radar counts (1-8) so zero font-fallback issues occur
DIGITS_5X7: dict[int, list[str]] = {
    1: [
        "..X..",
        ".XX..",
        "..X..",
        "..X..",
        "..X..",
        "..X..",
        ".XXX.",
    ],
    2: [
        ".XXX.",
        "X...X",
        "....X",
        "..XX.",
        ".X...",
        "X....",
        "XXXXX",
    ],
    3: [
        "XXXX.",
        "....X",
        "....X",
        ".XXX.",
        "....X",
        "....X",
        "XXXX.",
    ],
    4: [
        "X...X",
        "X...X",
        "X...X",
        "XXXXX",
        "....X",
        "....X",
        "....X",
    ],
    5: [
        "XXXXX",
        "X....",
        "XXXX.",
        "....X",
        "....X",
        "X...X",
        ".XXX.",
    ],
    6: [
        ".XXX.",
        "X....",
        "XXXX.",
        "X...X",
        "X...X",
        "X...X",
        ".XXX.",
    ],
    7: [
        "XXXXX",
        "....X",
        "...X.",
        "..X..",
        ".X...",
        ".X...",
        ".X...",
    ],
    8: [
        ".XXX.",
        "X...X",
        "X...X",
        ".XXX.",
        "X...X",
        "X...X",
        ".XXX.",
    ],
}

COUNT_COLORS: dict[int, str] = {
    1: "#00f5d4",  # Electric cyan
    2: "#4cc9f0",  # Sky blue
    3: "#ffb703",  # Warning amber
    4: "#ff2a6d",  # Crimson
    5: "#ff2a6d",
    6: "#ff2a6d",
    7: "#e6f4f1",
    8: "#e6f4f1",
}


def render_sprite_symbol(sprite_name: str, pixel_size: int = 2) -> str:
    """
    Build a reusable <g id="spr-..."> definition where each palette color is a single
    merged <path> of horizontal pixel runs.
    """
    rows = SPRITES[sprite_name]
    by_color: dict[str, list[str]] = {}
    for r_idx, row in enumerate(rows):
        y = r_idx * pixel_size
        c_idx = 0
        while c_idx < 16:
            ch = row[c_idx]
            if ch == ".":
                c_idx += 1
                continue
            run_len = 1
            while c_idx + run_len < 16 and row[c_idx + run_len] == ch:
                run_len += 1
            color = PALETTE[ch]
            x = c_idx * pixel_size
            w = run_len * pixel_size
            by_color.setdefault(color, []).append(f"M{x} {y}h{w}v{pixel_size}h-{w}z")
            c_idx += run_len
    paths = [
        f'      <path d="{"".join(cmds)}" fill="{color}"/>'
        for color, cmds in by_color.items()
    ]
    return f'    <g id="spr-{sprite_name}">\n' + "\n".join(paths) + "\n    </g>"


def render_digit_symbol(digit: int, tile_px: int = 32) -> str:
    """
    Render a centered 5x7 pixel number (scaled 2px = 10x14 or 3px = 15x21) inside a tile_px box.
    """
    scale = 3 if tile_px >= 36 else 2
    ox = (tile_px - 5 * scale) // 2
    oy = (tile_px - 7 * scale) // 2
    color = COUNT_COLORS.get(digit, "#e6f4f1")
    cmds: list[str] = []
    for r_idx, row in enumerate(DIGITS_5X7[digit]):
        y = oy + r_idx * scale
        for c_idx, ch in enumerate(row):
            if ch == "X":
                x = ox + c_idx * scale
                cmds.append(f"M{x} {y}h{scale}v{scale}h-{scale}z")
    return (
        f'    <g id="num-{digit}">\n'
        f'      <path d="{"".join(cmds)}" fill="{color}"/>\n'
        f"    </g>"
    )


def render_all_sprite_defs(pixel_size: int = 2, tile_px: int = 32) -> str:
    parts = [render_sprite_symbol(name, pixel_size=pixel_size) for name in SPRITES]
    parts.extend(render_digit_symbol(d, tile_px=tile_px) for d in range(1, 9))
    return "\n".join(parts)


def use_sprite(sprite_name: str, x: int, y: int) -> str:
    return f'  <use href="#spr-{sprite_name}" x="{x}" y="{y}"/>'


def use_digit(digit: int, x: int, y: int) -> str:
    return f'  <use href="#num-{digit}" x="{x}" y="{y}"/>'
