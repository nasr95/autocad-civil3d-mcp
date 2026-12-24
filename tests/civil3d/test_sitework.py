"""Ramp and stair sizes and the command that starts Civil 3D (no Civil 3D needed)."""

import json
from pathlib import Path

from civil3d import sitework_lib


def refused(fn, *args):
    try:
        fn(*args)
    except ValueError:
        return True
    return False


def test_ramp_stairs_and_launch(monkeypatch, tmp_path):
    r = sitework_lib.ramp(1.0)
    assert r["runs"] == 2 and r["intermediate_landings"] == 1, r
    assert r["sloped_length"] == 12.0 and r["total_length_with_end_landings"] == 16.5, r
    assert refused(sitework_lib.ramp, 0)
    s = sitework_lib.stairs(1.5)
    assert s["risers"] == 10 and s["riser"] == 0.15 and s["tread"] == 0.33 and s["flights"] == 1, s
    assert s["horizontal_length"] == 2.97, s
    s = sitework_lib.stairs(3.0)
    assert s["risers"] == 20 and s["flights"] == 2 and s["horizontal_length"] == 7.44, s

    root = Path(tmp_path)
    acad = root / "Autodesk" / "AutoCAD 2026"
    (acad / "C3D").mkdir(parents=True)
    (acad / "acad.exe").write_bytes(b"")
    dwg = root / "a.dwg"
    dwg.write_bytes(b"")
    monkeypatch.setenv("ProgramW6432", str(root))
    monkeypatch.setenv("LOCALAPPDATA", str(root / "local"))
    cmd = sitework_lib.launch_command(str(dwg))
    assert cmd[0].endswith("acad.exe") and cmd[-1] == str(dwg) and "<<C3D_Metric>>" in cmd, cmd
    assert refused(sitework_lib.launch_command, str(root / "missing.dwg"))
    assert refused(sitework_lib.launch_command, str(acad / "acad.exe"))
    # A recorded program outside Program Files\Autodesk is never started.
    other = root / "elsewhere"
    other.mkdir()
    (other / "acad.exe").write_bytes(b"")
    (root / "local" / "Civil3DMcp").mkdir(parents=True)
    record = root / "local" / "Civil3DMcp" / "launch.json"
    record.write_text(json.dumps({"exe": (other / "acad.exe").as_posix(), "args": ["/x"]}))
    assert sitework_lib.launch_command()[0] == str((acad / "acad.exe").resolve())
    record.write_text(
        json.dumps(
            {"exe": (acad / "acad.exe").as_posix(), "args": ["/product", "C3D", "/b", "x.scr"]}
        )
    )
    assert sitework_lib.launch_command()[1:] == ["/product", "C3D"]
