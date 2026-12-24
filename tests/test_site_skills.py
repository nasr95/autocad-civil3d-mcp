"""The subdivision, grading and plan review guides: one text in two places, and every tool and parameter they name exists."""

from __future__ import annotations

import inspect
import json
import re
from pathlib import Path

import pytest

from civil3d import catalog, com_tools, skills_lib

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ("land-subdivision", "site-grading", "site-plan-review")


def _tools() -> dict[str, set[str]]:
    """Every tool name with its parameters."""
    found = {t.name: set(t.parameters["properties"]) for t in catalog.build()}
    found |= {t.name: set(inspect.signature(t.run).parameters) - {"c"} for t in com_tools.TOOLS}
    core = json.loads((ROOT / "docs" / "tool-inventory.json").read_text(encoding="utf-8"))
    return found | {t["name"]: set() for t in core["tools"]}


@pytest.mark.parametrize("name", SKILLS)
def test_the_claude_plugin_ships_the_same_text(name):
    ours = ROOT / "civil3d" / "skills" / "workflows" / f"{name.replace('-', '_')}.skill.md"
    theirs = ROOT / "plugin" / "skills" / name / "SKILL.md"
    assert ours.read_text(encoding="utf-8") == theirs.read_text(encoding="utf-8")


@pytest.mark.parametrize("name", SKILLS)
def test_every_tool_named_exists(name):
    named = set(re.findall(r"`((?:c3d|civil|entity)_[a-z0-9_]+)`", skills_lib.read(name)))
    assert len(named) > 5
    assert named <= set(_tools())


def test_the_parameters_named_exist():
    tools = _tools()
    assert {
        "block", "front_point", "count", "width", "area", "rows", "depth", "remainder", "start_number",
    } <= tools["c3d_subdivision_split"]  # fmt: skip
    assert "block" in tools["c3d_subdivision_report"]
    assert {"front_lines", "front", "side", "rear"} <= tools["c3d_subdivision_setbacks"]
    assert "lang" in tools["c3d_subdivision_tables"]
    assert "front_lines" in tools["c3d_grading_plot_levels"]
    assert "op" in tools["c3d_surface_edit"]
    assert {"base", "comparison"} <= tools["c3d_surface_volume"]


@pytest.mark.parametrize(
    ("query", "name"),
    [
        ("subdivide land into plots", "land-subdivision"),
        ("تقسيم الأراضي", "land-subdivision"),
        ("site grading levels", "site-grading"),
        ("مناسيب", "site-grading"),
        ("review a site plan", "site-plan-review"),
        ("تدقيق مخطط", "site-plan-review"),
    ],
)
def test_they_are_found_by_search(query, name):
    assert skills_lib.search(query)[0]["name"] == name
