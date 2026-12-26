"""Sends one request to the add-on in Blender and waits for the answer. One JSON object per line."""

from __future__ import annotations

import importlib.util
import itertools
import json
import os
import socket
from pathlib import Path

from backends.capability import UnsupportedCapabilityError
from engineering.blender.run import BlenderError
from engineering.errors import InvalidArgsError

__all__ = ["call", "instances", "not_here"]

ADDON = Path(__file__).with_name("addon")


def _load_link():
    """The add-on's own ``link.py``. By its path: the add-on package imports ``bpy``."""
    spec = importlib.util.spec_from_file_location("blender_link._addon_link", ADDON / "link.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


link = _load_link()
_ids = itertools.count(1)


def _wanted_port() -> int | None:
    """``BLENDER_LINK_PORT``: one Blender of several. Unset, the only one that answers is used."""
    raw = os.environ.get("BLENDER_LINK_PORT", "").strip()
    return int(raw) if raw.isdigit() else None


def _send(port: int, command: str, args: dict, timeout: float) -> dict:
    token = link.token_file(port).read_text(encoding="ascii").strip()
    request = {"id": next(_ids), "token": token, "command": command, "args": args}
    with socket.create_connection((link.HOST, port), timeout=min(timeout, 3)) as wire:
        wire.settimeout(timeout)
        wire.sendall(json.dumps(request).encode("utf-8") + b"\n")
        answer = b""
        while not answer.endswith(b"\n"):
            part = wire.recv(1 << 20)
            if not part:
                raise ConnectionResetError("Blender closed the connection")
            answer += part
    return json.loads(answer.decode("utf-8"))


def _candidates() -> list[int]:
    port = _wanted_port()
    if port:
        return [port]
    return [
        p
        for p in range(link.BASE_PORT, link.BASE_PORT + link.PORT_COUNT)
        if link.token_file(p).exists()
    ]


def instances(timeout: float = 3.0) -> list[dict]:
    """Every open Blender whose add-on answers."""
    found = []
    for port in _candidates():
        try:
            answer = _send(port, "status", {}, timeout)
        except (OSError, ValueError):
            continue
        if answer.get("ok"):
            found.append({"port": port, **answer["result"]})
    return found


def not_here() -> UnsupportedCapabilityError:
    return UnsupportedCapabilityError(
        "blender",
        "no open Blender answers. Open Blender with the add-on 'Urban Cad_Civil3D link' on "
        "(3D View, sidebar N, CAD link). Not installed yet: the zip is on the project's releases "
        "page, and `urban-cad-civil3d-mcp blender-addon` writes it too. A saved "
        "Blender file needs none of this: drawing_export_blender",
    )


def _port() -> int:
    known = _candidates()
    if len(known) == 1:
        return known[0]
    found = instances() if known else []
    if not found:
        raise not_here()
    if len(found) > 1:
        listing = "; ".join(f"port {i['port']}: {i['file'] or 'unsaved scene'}" for i in found)
        raise InvalidArgsError(
            f"several Blenders are open ({listing}). Ask the user which one, then set "
            "BLENDER_LINK_PORT to its port. Nothing was run"
        )
    return found[0]["port"]


def call(command: str, args: dict | None = None, timeout: float = 60.0) -> dict:
    """The add-on's answer to ``command``. Blocking."""
    try:
        port = _port()
        answer = _send(port, command, args or {}, timeout)
    except TimeoutError as exc:
        raise BlenderError(
            f"Blender did not answer {command} in {timeout:g} s: it is busy, or a dialog is open. "
            "Look at the scene before sending a change again",
            {"command": command},
        ) from exc
    except ConnectionResetError as exc:
        raise BlenderError(
            f"Blender closed the connection during {command}; look at the scene before repeating it",
            {"command": command},
        ) from exc
    except OSError as exc:
        raise not_here() from exc
    if answer.get("ok"):
        return answer["result"]
    if answer.get("kind") == "args":
        raise InvalidArgsError(answer["error"])
    raise BlenderError(f"Blender refused {command}: {answer.get('error')}", {"command": command})
