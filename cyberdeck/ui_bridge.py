"""Python-to-Node bridge for the vendored cyberdeck/ui/render.mjs renderer."""
from __future__ import annotations

import json
import os
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from cyberdeck.engine import to_ui_state

RENDER_MJS = Path(__file__).resolve().parent / "ui" / "render.mjs"


def _run_node(args: list[str]) -> str:
    proc = subprocess.run(
        ["node", str(RENDER_MJS), *args],
        capture_output=True,
        encoding="utf-8",
    )
    if proc.returncode != 0:
        raise RuntimeError(f"node render failed ({proc.returncode}): {proc.stderr}")
    return proc.stdout


def render_board_and_alt(state: dict[str, Any], *, static: bool = False) -> tuple[str, str]:
    fd, tmp_json = tempfile.mkstemp(suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(to_ui_state(state), fh)
        svg_args = [tmp_json] + (["--static"] if static else [])
        svg = _run_node(svg_args)
        alt = _run_node([tmp_json, "--alt"])
        return svg, alt.strip()
    finally:
        try:
            os.unlink(tmp_json)
        except OSError:
            pass
