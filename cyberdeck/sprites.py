"""
16x16 NES-style pixel sprite matrices and run-length SVG renderer for Cyberdeck Run.
Every logical pixel is mapped to crispEdges SVG rects.
"""
from __future__ import annotations

PALETTE: dict[str, str] = {
    # Base floor / circuit darks
    "0": "#080b14",  # void navy
    "1": "#0c1222",  # dark server slate
    "2": "#121b33",  # rack panel mid
    "3": "#1b2847",  # circuit trace / rivet
    "4": "#273b66",  # steel highlight

    # Runner (@ sprite) - Electric cyan visor/coat with dark slate trim
    "C": "#00f5d4",  # electric cyan
    "c": "#00a896",  # mid cyan shade
    "S": "#1e293b",  # dark slate coat trim
    "W": "#e6f4f1",  # off-white glint

    # Active Vuln (RCE / SSRF) - Pulsing warning amber + crimson core
    "A": "#ffb703",  # warning amber
    "a": "#cc8400",  # dark amber
    "R": "#ff2a6d",  # crimson core
    "r": "#9e1440",  # deep crimson

    # Firewall Gate - Brushed steel / violet blocks + lock glyph
    "V": "#7209b7",  # neon violet block
    "v": "#480ca8",  # deep violet
    "B": "#4cc9f0",  # sky-blue lock / energy glyph
    "M": "#64748b",  # brushed steel

    # Cyberdeck Cache / Modules - Phosphor green hardware
    "G": "#39ff14",  # phosphor green
    "g": "#1b8a08",  # deep phosphor green

    # Exit / Deck CoreUplink
    "Y": "#fde047",  # gold pin
}


def _check_grid(name: str, rows: list[str]) -> list[str]:
    if len(rows) != 16 or any(len(r) != 16 for r in rows):
        raise ValueError(f"Sprite {name} must be 16x16")
    return rows


SPRITES: dict[str, list[str]] = {
    # Floor Variant A: subtle circuit bus tile
    "floor_a": _check_grid("floor_a", [
        "1111111111111110",
        "1222222222222210",
        "1211111311111210",
        "1211111311111210",
        "1211111333311210",
        "1211111111311210",
        "1211111111311210",
        "1233331111311210",
        "1211131111111210",
        "1211131111111210",
        "1211131113111210",
        "1211111113111210",
        "1211111113333210",
        "1211111111111210",
        "1222222222222210",
        "0000000000000000",
    ]),

    # Floor Variant B: server grate tile
    "floor_b": _check_grid("floor_b", [
        "1111111111111110",
        "1211111111111210",
        "1112211111221110",
        "1111111111111110",
        "1122221112222110",
        "1111111111111110",
        "1122221112222110",
        "1111111111111110",
        "1111111311111110",
        "1122221112222110",
        "1111111111111110",
        "1122221112222110",
        "1111111111111110",
        "1112211111221110",
        "1211111111111210",
        "0000000000000000",
    ]),

    # Server Rack Wall: dark armored cabinet with LED indicators
    "wall": _check_grid("wall", [
        "4444444444444440",
        "4222222222222230",
        "4200000000000230",
        "420C0c0000330230",
        "4200000000000230",
        "4222222222222230",
        "4200000000000230",
        "420333300A000230",
        "4200000000000230",
        "4222222222222230",
        "4200000000000230",
        "420G000033330230",
        "4200000000000230",
        "4222222222222230",
        "3333333333333330",
        "0000000000000000",
    ]),

    # Runner (@ sprite): hooded cyberrunner with electric cyan visor & coat
    "runner": _check_grid("runner", [
        "....SSSSSSSS....",
        "...SSCCCCCCSS...",
        "..SSCCCCCCCCSS..",
        "..SSWWWWCCCCSS..",
        "..SSWWWWCCCCSS..",
        "..SSSCCCCCCSSS..",
        "...SSSSSSSSSS...",
        "..SSCCCCCCCCSS..",
        ".SSCCcSSSScCCSS.",
        ".SSCCcSCCSCCCcS.",
        ".SSCCcSCCSCCCcS.",
        "..SSCCCCCCCCSS..",
        "...SSCC..CCSS...",
        "...SScC..CcSS...",
        "..SSSS....SSSS..",
        "................",
    ]),

    # Active Vulnerability (RCE/SSRF): warning amber hazard shell + crimson core
    "vuln": _check_grid("vuln", [
        "......AAAA......",
        "....AAaaaaAA....",
        "...AaaRRRRaaA...",
        "..AaRRRRRRRRaA..",
        ".AaRRRWWWWWRRaA.",
        ".AaRRWWrrrrRRaA.",
        "AaRRRWrRRRRrRRaA",
        "AaRRRWrRRRRrRRaA",
        "AaRRRWrRRRRrRRaA",
        "AaRRRRrrrrRRRRaA",
        ".AaRRRRRRRRRRaA.",
        ".AaRRRRWWWRRRaA.",
        "..AaRRRRRRRRaA..",
        "...AaaRRRRaaA...",
        "....AAaaaaAA....",
        "......AAAA......",
    ]),

    # Patched Node (neutralized vuln): clean cyan/green checkmark socket
    "patched": _check_grid("patched", [
        "................",
        "....33333333....",
        "...3111111113...",
        "..311111111113..",
        ".3111111111GG13.",
        ".311111111GGg13.",
        ".31111111GGg113.",
        ".311GG11GGg1113.",
        ".3111GGGGg11113.",
        ".31111GGg111113.",
        ".311111g1111113.",
        "..311111111113..",
        "...3111111113...",
        "....33333333....",
        "................",
        "................",
    ]),

    # Firewall Gate (Locked): brushed steel & neon violet barrier with lock glyph
    "firewall": _check_grid("firewall", [
        "MMMMMMMMMMMMMMMM",
        "MVVVVVVVVVVVVVVM",
        "MVvvvvvvvvvvvvVM",
        "MVvVVVVBBBBVVvVM",
        "MVvVVVBB..BBVvVM",
        "MVvVVVBB..BBVvVM",
        "MVvVVBBBBBBBBvVM",
        "MVvVVBBBBBBBBvVM",
        "MVvVVBBB00BBBvVM",
        "MVvVVBBB00BBBvVM",
        "MVvVVBBBBBBBBvVM",
        "MVvVVVVVVVVVVvVM",
        "MVvvvvvvvvvvvvVM",
        "MVVVVVVVVVVVVVVM",
        "MMMMMMMMMMMMMMMM",
        "0000000000000000",
    ]),

    # Firewall Gate (Unlocked): open energy archway
    "firewall_open": _check_grid("firewall_open", [
        "MMMM........MMMM",
        "MVVM........MVVM",
        "MVvM........MvVM",
        "MVBM........MBVM",
        "MVBM........MBVM",
        "MVvM........MvVM",
        "MVBM........MBVM",
        "MVBM........MBVM",
        "MVvM........MvVM",
        "MVBM........MBVM",
        "MVBM........MBVM",
        "MVvM........MvVM",
        "MVVM........MVVM",
        "MMMM........MMMM",
        "3333........3333",
        "................",
    ]),

    # Cyberdeck Cache (Hardware Fragment / Patch Charge): phosphor green IC chip
    "cache": _check_grid("cache", [
        "....Y..Y..Y.....",
        "....Y..Y..Y.....",
        "..GGGGGGGGGGGG..",
        ".GGggggggggggGG.",
        "YGgGGGGGGGGGGgGY",
        ".GgG00000000GgG.",
        ".GgG0GGGGGG0GgG.",
        "YGgG0GWGGWG0GgGY",
        ".GgG0GGGGGG0GgG.",
        ".GgG00000000GgG.",
        "YGgGGGGGGGGGGgGY",
        ".GGggggggggggGG.",
        "..GGGGGGGGGGGG..",
        "....Y..Y..Y.....",
        "....Y..Y..Y.....",
        "................",
    ]),

    # Exposed Trap (revealed by SCAN): crimson spike mine
    "trap": _check_grid("trap", [
        ".......RR.......",
        ".......RR.......",
        "..R....rr....R..",
        "...R..RRRR..R...",
        "....RRRRRRRR....",
        "....RRWWWWWR....",
        "...RRRWRRWRRR...",
        "RRRRRRWRRWRRRRRR",
        "RRRRRRRRRRRRRRRR",
        "...RRRRRRRRRR...",
        "....RRRRRRRR....",
        "...R..RRRR..R...",
        "..R....rr....R..",
        ".......RR.......",
        ".......RR.......",
        "................",
    ]),

    # Sector Exit / Deck Core Uplink: cyan/violet warp portal
    "exit": _check_grid("exit", [
        "....CCCCCCCC....",
        "..CCBBBBBBBBCC..",
        ".CBBVVVVVVVVBBC.",
        ".CBVVCCCCCCVVBC.",
        "CBVVCWWWWWWCVVBC",
        "CBVVCWCCCCWCVVBC",
        "CBVVCWCWWCWCVVBC",
        "CBVVCWCWWCWCVVBC",
        "CBVVCWCCCCWCVVBC",
        "CBVVCWWWWWWCVVBC",
        ".CBVVCCCCCCVVBC.",
        ".CBBVVVVVVVVBBC.",
        "..CCBBBBBBBBCC..",
        "....CCCCCCCC....",
        "................",
        "................",
    ]),
}


def render_sprite_symbol(sprite_name: str, pixel_size: int = 2) -> str:
    """
    Build a reusable <g id="spr-..."> definition where each palette color is a single
    merged <path> of horizontal pixel runs, keeping the generated SVG under ~25 KB.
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


def render_all_sprite_defs(pixel_size: int = 2) -> str:
    return "\n".join(render_sprite_symbol(name, pixel_size=pixel_size) for name in SPRITES)


def use_sprite(sprite_name: str, x: int, y: int) -> str:
    return f'  <use href="#spr-{sprite_name}" x="{x}" y="{y}"/>'
