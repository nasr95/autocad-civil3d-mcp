"""Tools the MCP server answers itself: starting Civil 3D, and ramp and stair sizes."""

from __future__ import annotations

import glob
import json
import math
import os
import subprocess
from pathlib import Path

from . import bridge


def _launch_record() -> dict:
    """How Civil 3D was last started, written by the plugin."""
    try:
        return json.loads((bridge._token_dir() / "launch.json").read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return {}


def _program_files() -> Path:
    return Path(
        os.environ.get("ProgramW6432") or os.environ.get("ProgramFiles") or r"C:\Program Files"
    )


def launch_command(path: str | None = None) -> list[str]:
    """The command line that starts Civil 3D. Only acad.exe under Program Files\\Autodesk is ever started."""
    root = (_program_files() / "Autodesk").resolve()
    record = _launch_record()
    exe = Path(record.get("exe") or "")
    recorded = [str(a) for a in record.get("args") or []]
    switches = []  # only the start-up switches the plugin records, each with its value (never a script)
    for flag, value in zip(recorded, recorded[1:], strict=False):
        if flag.lower() in ("/ld", "/p", "/product", "/language"):
            switches += [flag, value]
    ok = exe.name.lower() == "acad.exe" and exe.is_file() and root in exe.resolve().parents
    if not ok:
        found = sorted(glob.glob(str(root / "AutoCAD 20*" / "acad.exe")), reverse=True)
        found = [Path(f) for f in found if (Path(f).parent / "C3D").is_dir()]
        if not found:
            raise ValueError(
                "Civil 3D (acad.exe with a C3D folder) was not found under Program Files\\Autodesk. "
                "Start it once by hand; after that it can be started from here."
            )
        exe = found[0]
        switches = [
            "/ld",
            str(exe.parent / "AecBase.dbx"),
            "/p",
            "<<C3D_Metric>>",
            "/product",
            "C3D",
        ]
    cmd = [str(exe), *switches]
    if path:
        file = Path(path)
        if (
            not file.is_absolute()
            or file.suffix.lower() not in (".dwg", ".dwt")
            or not file.is_file()
        ):
            raise ValueError("path must be the full path of an existing .dwg or .dwt file.")
        cmd.append(str(file))
    return cmd


def launch(path: str | None = None) -> dict:
    running = bridge.instances()
    if running:
        raise ValueError("Civil 3D is already running; use doc_open to open the file in it.")
    cmd = launch_command(path)
    flags = 0
    if os.name == "nt":
        flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    options = {
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
        "close_fds": True,
        "cwd": str(Path(cmd[0]).parent),
    }
    try:  # leave the client's process group, so closing Claude does not close Civil 3D
        subprocess.Popen(
            cmd,
            creationflags=flags | getattr(subprocess, "CREATE_BREAKAWAY_FROM_JOB", 0),
            **options,
        )
    except PermissionError:
        subprocess.Popen(cmd, creationflags=flags, **options)
    return {
        "started": cmd[0],
        "opening": path,
        "note": "Civil 3D takes a minute or so to start; then call system_ping and doc_info. "
        "If it shows a dialog, the user has to answer it.",
    }


def ramp(
    rise: float, slope: float = 8.33, max_run_rise: float = 0.76, landing: float = 1.5
) -> dict:
    rise = abs(float(rise))
    if rise <= 0 or slope <= 0 or max_run_rise <= 0:
        raise ValueError("rise, slope and max_run_rise must be positive.")
    runs = max(1, math.ceil(rise / max_run_rise - 1e-9))
    sloped = rise / (slope / 100)
    return {
        "runs": runs,
        "rise_per_run": round(rise / runs, 3),
        "slope_percent": slope,
        "ratio": f"1:{100 / slope:.1f}",
        "sloped_length": round(sloped, 2),
        "length_per_run": round(sloped / runs, 2),
        "intermediate_landings": runs - 1,
        "total_length_with_end_landings": round(sloped + (runs + 1) * landing, 2),
        "note": "Geometry only. Confirm limits against the Saudi Building Code / municipal rules.",
    }


def stairs(
    rise: float,
    max_riser: float = 0.15,
    tread: float | None = None,
    risers_per_flight: int = 12,
    landing: float = 1.5,
) -> dict:
    rise = abs(float(rise))
    if rise <= 0 or max_riser <= 0 or risers_per_flight < 2:
        raise ValueError("rise and max_riser must be positive, risers_per_flight at least 2.")
    n = max(1, math.ceil(rise / max_riser - 1e-9))
    riser = rise / n
    tread = float(tread) if tread else round(min(0.40, max(0.28, 0.63 - 2 * riser)), 3)
    flights = math.ceil(n / risers_per_flight)
    run = (n - flights) * tread + (flights - 1) * landing
    return {
        "risers": n,
        "riser": round(riser, 4),
        "tread": tread,
        "two_r_plus_t": round(2 * riser + tread, 3),
        "flights": flights,
        "horizontal_length": round(run, 2),
        "note": "Each flight ends on a landing or the top level, which replaces its last tread. "
        "Confirm limits against the Saudi Building Code.",
    }


def call(tool: str, args: dict) -> dict:
    if tool == "app.launch":
        return launch(args.get("path"))
    if tool == "grading.ramp":
        return ramp(
            args["rise"],
            float(args.get("slope", 8.33)),
            float(args.get("max_run_rise", 0.76)),
            float(args.get("landing", 1.5)),
        )
    return stairs(
        args["rise"],
        float(args.get("max_riser", 0.15)),
        args.get("tread"),
        int(args.get("risers_per_flight", 12)),
        float(args.get("landing", 1.5)),
    )


TOOLS = {"app.launch", "grading.ramp", "grading.stairs"}
