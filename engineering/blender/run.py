"""Finds Blender and has it build the scene (``build_scene.py``), in the background.

Blender is a full program that runs Python, so the rules are those of the DWG console
(``backends/dwg_read.py``): only this package's own script runs, with factory settings and with
scripts inside files off; nothing of the caller's reaches the command line but paths this module
made; the files are written in a private staging folder and moved to their names once they are
there; an overrun kills the whole process tree.
"""

from __future__ import annotations

import json
import logging
import os
import re
import shutil
import subprocess
import sys
import time
import uuid
from collections.abc import Callable
from pathlib import Path

import config
from backends.capability import UnsupportedCapabilityError
from backends.dwg_read import _kill_tree, _remove_staging

log = logging.getLogger(__name__)

__all__ = [
    "BlenderError",
    "blender_capability",
    "blender_exe",
    "build_blend",
    "refusal",
    "staging_folder",
]

SCRIPT = Path(__file__).with_name("build_scene.py")
_DISABLED = frozenset({"off", "none", "false", "0", "no"})
_LOG_LINES = 15


class BlenderError(RuntimeError):
    """Blender ran and made no scene; no file of the caller's was touched."""

    kind = "blender_failed"

    def __init__(self, message: str, details: dict):
        super().__init__(message)
        self.details = dict(details)


def blender_exe() -> tuple[str | None, str]:
    """``(path, "")``, or ``(None, why)``: ``BLENDER_PATH``, the newest install, or the PATH."""
    raw = config.settings.blender_path
    if raw.lower() in _DISABLED:
        return None, "disabled by BLENDER_PATH=off"
    if raw:
        return (raw, "") if Path(raw).is_file() else (None, f"BLENDER_PATH={raw} is not a file")
    if sys.platform == "win32":
        root = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Blender Foundation"
        found = [exe for exe in root.glob("Blender*/blender.exe") if exe.is_file()]
        if found:
            newest = max(found, key=lambda e: [int(n) for n in re.findall(r"\d+", e.parent.name)])
            return str(newest), ""
    on_path = shutil.which("blender")
    return (on_path, "") if on_path else (None, "Blender is not installed here")


def blender_capability():
    """What ``system_capabilities`` says of it. No process is started."""
    from backends.base import FeatureCapability

    exe, why = blender_exe()
    if exe:
        return FeatureCapability(True, "background_process")
    return FeatureCapability(False, reason=f"blender_not_found:{why}")


def refusal(why: str) -> UnsupportedCapabilityError:
    return UnsupportedCapabilityError(
        "blender",
        f"{why}. Install it from blender.org or set BLENDER_PATH, or give an output ending in "
        ".json to get the scene data without Blender",
    )


def staging_folder() -> Path:
    from backends.atomic_write import state_dir

    state = state_dir()
    if state is None:
        raise RuntimeError("ACADMCP_STATE_DIR is refused or unusable (see system_status)")
    folder = Path(state) / "blender" / uuid.uuid4().hex[:12]
    folder.mkdir(parents=True)
    return folder


def _argv(exe: str, files: list[str]) -> list[str]:
    flags = ["-b", "--factory-startup", "--disable-autoexec", "--python-exit-code", "3"]
    return [exe, *flags, "-P", str(SCRIPT), "--", *files]


def build_blend(
    scene: dict,
    blend: str,
    preview: str | None = None,
    *,
    cancelled: Callable[[], bool] = lambda: False,
    program: str | None = None,
) -> dict:
    """Have Blender build ``scene`` into ``blend`` (and render ``preview``). Blocking.

    ``program`` is the Blender to use, so that the open one can read what it writes.
    """
    exe, why = (program, "") if program else blender_exe()
    if exe is None:
        raise refusal(why)
    folder = staging_folder()
    timeout = config.settings.blender_timeout_s
    started = time.monotonic()
    try:
        data, made, picture = folder / "scene.json", folder / "scene.blend", folder / "preview.png"
        data.write_text(json.dumps(scene), encoding="utf-8")
        argv = _argv(exe, [str(data), str(made), *([str(picture)] if preview else [])])
        log_path = folder / "blender.log"
        overrun = None
        with open(log_path, "wb") as stream:
            proc = subprocess.Popen(
                argv,
                cwd=str(folder),
                stdin=subprocess.DEVNULL,
                stdout=stream,
                stderr=subprocess.STDOUT,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                start_new_session=sys.platform != "win32",
            )
            while proc.poll() is None:
                if cancelled():
                    overrun = "the request was cancelled"
                elif time.monotonic() - started > timeout:
                    overrun = f"it ran longer than BLENDER_TIMEOUT_S={timeout:g}"
                if overrun:
                    _kill_tree(proc)
                    break
                time.sleep(0.1)
        lines = log_path.read_text(encoding="utf-8", errors="replace").splitlines()
        told = next((line[6:] for line in lines if line.startswith("SCENE ")), None)
        missing = [p.name for p in [made, *([picture] if preview else [])] if not p.is_file()]
        if overrun or told is None or missing or proc.returncode:
            reason = overrun or f"exit code {proc.returncode}"
            raise BlenderError(
                f"Blender made no scene ({reason}); nothing was written",
                {"exit_code": proc.returncode, "log": lines[-_LOG_LINES:]},
            )
        _move(made, Path(blend))
        if preview:
            _move(picture, Path(preview))
        return {**json.loads(told), "seconds": round(time.monotonic() - started, 1)}
    finally:
        _remove_staging(folder)


def _move(source: Path, target: Path) -> None:
    """To the caller's name in one step: a half-copied file never carries it."""
    waiting = target.with_name(f"{target.name}.acadmcp-{os.getpid()}.tmp")
    try:
        shutil.copyfile(source, waiting)
        os.replace(waiting, target)
    finally:
        waiting.unlink(missing_ok=True)
