"""Checks that the cyberdeck workflow sets up Python and Node in the right order."""

import subprocess
from pathlib import Path

WORKFLOW = Path(__file__).resolve().parent.parent / ".github" / "workflows" / "cyberdeck.yml"


def test_workflow_steps_in_order():
    text = WORKFLOW.read_text(encoding="utf-8")
    markers = [
        "actions/setup-python@v5",
        "actions/setup-node@v4",
        'node-version: "20"',
        "--issue-title",
        "git add -A",
    ]
    pos = -1
    for marker in markers:
        idx = text.find(marker, pos + 1)
        assert idx != -1, f"{marker!r} missing or out of order"
        pos = idx


def test_node_available():
    result = subprocess.run(["node", "--version"], capture_output=True, text=True)
    assert result.returncode == 0
