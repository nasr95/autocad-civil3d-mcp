"""The add-on as the zip Blender installs: ``urban-cad-civil3d-mcp blender-addon [--out DIR]``."""

from __future__ import annotations

import argparse
import sys
import zipfile
from pathlib import Path

ADDON = Path(__file__).with_name("addon")
FILES = ("__init__.py", "commands.py", "link.py", "blender_manifest.toml")
NOTICE = """Urban Cad_Civil3D link, MIT License, Copyright (c) 2026 Mohamed Mahmoud Nasrallah

Based on MCP for Blender 2.3.4, whose licence follows.

"""


def write_zip(folder: Path, version: str) -> Path:
    """The same files give the same zip, byte for byte."""
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"blender-addon-{version}.zip"
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as pack:
        content = {name: (ADDON / name).read_text(encoding="utf-8") for name in FILES}
        content["LICENSE.txt"] = NOTICE + (ADDON / "LICENSE-MCP-for-Blender.txt").read_text(
            encoding="utf-8"
        )
        for name, text in sorted(content.items()):
            entry = zipfile.ZipInfo(f"urban_cad_civil_link/{name}", (2026, 1, 1, 0, 0, 0))
            entry.external_attr = 0o644 << 16
            pack.writestr(entry, text.replace("\r\n", "\n"), zipfile.ZIP_DEFLATED)
    return target


def main(argv: list[str]) -> int:
    from version import __version__

    parser = argparse.ArgumentParser(
        prog="urban-cad-civil3d-mcp blender-addon",
        description="Write the Blender add-on's zip, to install in Blender yourself.",
    )
    parser.add_argument("--out", type=Path, default=Path.cwd(), help="folder (default: this one)")
    try:
        wanted = parser.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code or 0)
    path = write_zip(wanted.out, __version__)
    print(
        f"{path}\nIn Blender: Edit > Preferences > Add-ons > Install from Disk, and pick this file."
    )
    print("Then in the 3D View press N: the tab 'CAD link' shows it is on.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
