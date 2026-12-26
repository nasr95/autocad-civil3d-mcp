"""The add-on's listener: 127.0.0.1 only, a token per start, one JSON object per line.

No ``bpy`` here. A client's request waits in a queue until Blender's main thread takes it
(``Listener.drain``), because Blender's data may only be touched from there. That design, and
the care for a client that hung up, follow MCP for Blender 2.3.4 (MIT, Siddharth Ahuja).
"""

import hmac
import json
import os
import queue
import secrets
import select
import socket
import sys
import threading
from pathlib import Path

HOST = "127.0.0.1"
BASE_PORT, PORT_COUNT = 9877, 10
MAX_LINE = 8 * 1024 * 1024


def token_dir():
    if os.environ.get("URBAN_CAD_BLENDER_DIR"):
        return Path(os.environ["URBAN_CAD_BLENDER_DIR"])
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(base) / "UrbanCadCivil"
    base = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local" / "state")
    return Path(base) / "urban-cad-civil"


def token_file(port):
    return token_dir() / f"blender-token-{port}"


class CommandError(Exception):
    """What the caller can correct; its text goes back as it is."""


class Listener:
    def __init__(self, run):
        """``run(command, args)`` answers one request, on the main thread."""
        self.run = run
        self.port = None
        self.socket = None
        self.requests = queue.Queue()
        self.clients = set()
        self.lock = threading.Lock()
        self.token = ""

    @property
    def running(self):
        return self.socket is not None

    def start(self, port=None):
        """Listen on ``port``, or on the first free one of the ten. Returns it."""
        if self.running:
            return self.port
        ports = [port] if port else range(BASE_PORT, BASE_PORT + PORT_COUNT)
        for candidate in ports:
            made = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            if sys.platform == "win32":  # nobody else may bind the port beside us
                made.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            else:
                made.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                made.bind((HOST, candidate))
            except OSError:
                made.close()
                continue
            made.listen(5)
            break
        else:
            raise OSError(f"no free port among {list(ports)}")
        self.token = secrets.token_hex(32)
        path = token_file(candidate)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.unlink(missing_ok=True)
        handle = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(handle, "w", encoding="ascii") as stream:
            stream.write(self.token)
        self.port, self.socket = candidate, made
        threading.Thread(target=self._accept, args=(made,), daemon=True).start()
        return candidate

    def stop(self):
        listener, self.socket = self.socket, None
        if listener is None:
            return
        listener.close()
        try:
            path = token_file(self.port)
            if path.read_text(encoding="ascii") == self.token:
                path.unlink()
        except OSError:
            pass
        with self.lock:
            clients, self.clients = list(self.clients), set()
        for client in clients:
            client.close()
        while not self.requests.empty():
            self.requests.get_nowait()

    def _accept(self, listener):
        listener.settimeout(1.0)
        while self.socket is listener:
            try:
                client, _ = listener.accept()
            except TimeoutError:
                continue
            except OSError:
                return
            with self.lock:
                self.clients.add(client)
            threading.Thread(target=self._read, args=(client,), daemon=True).start()

    def _read(self, client):
        buffer = b""
        try:
            while self.running:
                data = client.recv(65536)
                if not data:
                    return
                buffer += data
                if len(buffer) > MAX_LINE:
                    self._reply(client, None, error="the request is too long")
                    return
                *lines, buffer = buffer.split(b"\n")
                for line in lines:
                    if not self._take(client, line):
                        return
        except OSError:
            return
        finally:
            with self.lock:
                self.clients.discard(client)
            client.close()

    def _take(self, client, line):
        try:
            request = json.loads(line.decode("utf-8"))
            token, command = str(request["token"]), str(request["command"])
            args = dict(request.get("args") or {})
        except (ValueError, KeyError, TypeError):
            self._reply(client, None, error="not a request")
            return False
        if not hmac.compare_digest(token.encode(), self.token.encode()):
            self._reply(client, request.get("id"), error="wrong token", kind="token")
            return False
        done = threading.Event()
        self.requests.put((client, request.get("id"), command, args, done))
        while not done.wait(1.0):
            if not self.running:
                return False
        return True

    @staticmethod
    def _gone(client):
        """The client hung up. Never blocks and reads nothing away."""
        try:
            readable, _, _ = select.select([client], [], [], 0)
            return bool(readable) and client.recv(1, socket.MSG_PEEK) == b""
        except (OSError, ValueError):
            return True

    @staticmethod
    def _reply(client, number, result=None, error=None, kind="failed"):
        body = {"id": number, "ok": error is None}
        body.update({"result": result} if error is None else {"error": error, "kind": kind})
        try:
            client.sendall(json.dumps(body).encode("utf-8") + b"\n")
        except OSError:
            pass

    def drain(self):
        """Run what waits. Called on Blender's main thread; returns how many ran."""
        ran = 0
        while True:
            try:
                client, number, command, args, done = self.requests.get_nowait()
            except queue.Empty:
                return ran
            try:
                if self._gone(client):  # it gave up waiting: do not change the scene for nobody
                    continue
                ran += 1
                try:
                    self._reply(client, number, self.run(command, args))
                except CommandError as exc:
                    self._reply(client, number, error=str(exc), kind="args")
                except BaseException as exc:  # a SystemExit here would close Blender
                    self._reply(client, number, error=f"{type(exc).__name__}: {exc}")
            finally:
                done.set()
