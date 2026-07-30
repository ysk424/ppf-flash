# SPDX-License-Identifier: MIT
"""Talking to the solver: our own wire client, pure Python.

The upstream add-on speaks this protocol from pure Python, which is the proof
that ppf-flash can too (ROADMAP.md). One connection per request, three frame
shapes, and nothing else:

* **TCMD** — `b"TCMD"`, a big-endian `u32` length, then an `--key value` argument
  string. `--request build | start | resume | terminate | delete | cancel_build |
  save_and_quit`. With no `--request` it is a ping that still returns the full
  status, which is how progress is polled.
* **JSON** — `b"JSON"`, then one newline-terminated JSON document whose `request`
  field picks the handler: `upload_atomic`, `upload_notify`, `data_send`,
  `data_receive`.
* Every reply is a single newline-terminated JSON line. `data_receive` answers
  with `{"size": N}` and then N raw bytes.

The length prefix on TCMD is not decoration: an earlier upstream version read
until EOF and relied on a half-close, which hangs on Windows. This is the shape
that works here.
"""

from __future__ import annotations

import json
import socket
from dataclasses import dataclass

HEADER_TCMD = b"TCMD"
HEADER_JSON = b"JSON"

# Status strings the server reports (`ServerState::status_string`).
STATUS_BUILDING = "BUILDING"
STATUS_BUSY = "BUSY"
STATUS_NO_DATA = "NO_DATA"
STATUS_NO_BUILD = "NO_BUILD"
STATUS_FAILED = "FAILED"
STATUS_READY = "READY"
STATUS_RESUMABLE = "RESUMABLE"
STATUS_SAVING = "SAVE_AND_QUIT"


class SolverError(RuntimeError):
    """The solver refused something. The message is its own words, verbatim."""


@dataclass
class Client:
    host: str = "127.0.0.1"
    port: int = 9090
    timeout: float = 120.0

    # -- framing ----------------------------------------------------------

    def _connect(self) -> socket.socket:
        sock = socket.create_connection((self.host, self.port), timeout=self.timeout)
        sock.settimeout(self.timeout)
        return sock

    @staticmethod
    def _read_line(sock: socket.socket) -> dict:
        """One newline-terminated reply.

        Most handlers answer with a JSON object, but not all of them:
        `upload_atomic` answers with the literal bytes `OK\\n`. A client that
        insists on JSON everywhere fails on a *successful* upload, which is a
        confusing way to learn this.
        """
        chunks: list[bytes] = []
        while True:
            byte = sock.recv(1)
            if not byte:
                raise SolverError("the solver closed the connection mid-reply")
            if byte == b"\n":
                break
            chunks.append(byte)
        text = b"".join(chunks).decode("utf-8", errors="replace").strip()

        try:
            reply = json.loads(text)
        except json.JSONDecodeError:
            # A bare word. "OK" is success; anything else is worth keeping.
            return {"ok": text.upper() == "OK", "raw": text}
        if isinstance(reply, dict):
            if reply.get("error"):
                raise SolverError(str(reply["error"]))
            return reply
        return {"ok": True, "raw": reply}

    @staticmethod
    def _read_exactly(sock: socket.socket, count: int) -> bytes:
        buffer = bytearray()
        while len(buffer) < count:
            chunk = sock.recv(min(65536, count - len(buffer)))
            if not chunk:
                raise SolverError(
                    f"transfer truncated: {len(buffer)} of {count} bytes"
                )
            buffer.extend(chunk)
        return bytes(buffer)

    # -- requests ---------------------------------------------------------

    def command(self, name: str, request: str | None = None, **extra) -> dict:
        """A TCMD request, or a ping when `request` is None."""
        args = [f"--name {name}"]
        if request is not None:
            args.append(f"--request {request}")
        for key, value in extra.items():
            args.append(f"--{key} {value}")
        payload = " ".join(args).encode("utf-8")

        with self._connect() as sock:
            sock.sendall(HEADER_TCMD + len(payload).to_bytes(4, "big") + payload)
            return self._read_line(sock)

    def status(self, name: str) -> dict:
        return self.command(name)

    def upload(
        self,
        name: str,
        data: bytes,
        param: bytes,
        data_hash: str = "",
        param_hash: str = "",
    ) -> dict:
        """`upload_atomic`: the scene and the parameters, in one shot.

        The server writes both to temporary files and renames them into place, so
        a half-sent scene never becomes the project's data.
        """
        request = {
            "request": "upload_atomic",
            # Accepted for protocol compatibility and ignored: the server
            # decides where project data lives and reports it back as `root`.
            "path": "",
            "name": name,
            "data_size": len(data),
            "param_size": len(param),
            "data_hash": data_hash,
            "param_hash": param_hash,
        }
        line = (json.dumps(request) + "\n").encode("utf-8")
        with self._connect() as sock:
            sock.sendall(HEADER_JSON + line)
            if data:
                sock.sendall(data)
            if param:
                sock.sendall(param)
            return self._read_line(sock)

    def fetch(self, name: str, path: str) -> bytes:
        """`data_receive`: read one file out of the project root."""
        request = {"request": "data_receive", "name": name, "path": path}
        line = (json.dumps(request) + "\n").encode("utf-8")
        with self._connect() as sock:
            sock.sendall(HEADER_JSON + line)
            header = self._read_line(sock)
            size = int(header.get("size", 0))
            return self._read_exactly(sock, size) if size else b""
