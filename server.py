# SPDX-License-Identifier: MIT
"""Finding and identifying the solver process.

The solver is used exactly as shipped (ROADMAP.md): `ppf-cts-server.exe` is
located, spawned, and talked to. It is never forked, never rebuilt, and never
configured by the user — so there is no path setting on the panel unless the
binary cannot be found at all.

A hand-written client has to track the wire protocol, so the version check lives
here and runs before anything is sent. Saying *"this solver speaks protocol
v0.12, I speak v0.11"* is worth a great deal more than a truncated read three
requests later.
"""

from __future__ import annotations

import os
import re
import socket
import subprocess
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

from . import i18n

READY_MARKER = "SERVER_READY"

# What this client was written against, from `ppf-cts-server.exe --version`.
#
# These are not decoration. A stale `ppf-cts-server.exe` sitting next to a newer
# CUDA backend reported protocol v0.11 while its own sources were at v0.13, and
# every solve died in its first step with no usable message. This check is what
# turns that into one sentence naming the mismatch.
PROTOCOL_EXPECTED = "0.13"
SCHEMA_EXPECTED = "2"

_EXE = "ppf-cts-server.exe" if os.name == "nt" else "ppf-cts-server"

# Windows: keep the console window from flashing up on every probe.
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def candidates() -> list[Path]:
    """Where the binary is looked for, in order.

    `resolve()` matters: the extension is normally a link into the working copy,
    and the solver is found relative to the working copy, not to Blender's
    extensions directory.
    """
    here = Path(__file__).resolve().parent
    found = []
    override = os.environ.get("PPF_FLASH_SERVER")
    if override:
        found.append(Path(override))
    found.append(here.parent / "ppf-contact-solver" / "target" / "release" / _EXE)
    found.append(here / "bin" / _EXE)
    return found


def binary_path() -> Path | None:
    """The solver binary, or None if it is not where it should be."""
    for path in candidates():
        if path.is_file():
            return path
    return None


def _has_frontend_deps(python: Path) -> bool:
    """Whether this interpreter can import the solver's frontend packages.

    Checked by looking for `pythreejs` on disk rather than by running the
    interpreter: this is on the path to every Run, and spawning a Python just to
    ask costs a second every time.
    """
    roots = [python.parent / "Lib" / "site-packages"]
    roots.extend((python.parent.parent / "lib").glob("python*/site-packages"))
    return any((root / "pythreejs").is_dir() for root in roots)


def build_python() -> Path | None:
    """The interpreter the solver's own build step runs.

    The solver binary does not build a scene by itself: it spawns
    `frontend/build_worker.py`, which imports the upstream frontend stack
    (numpy, scipy, pythreejs, ...). If it cannot find an interpreter that has
    them, the build fails with a dependency error and nothing about the garment
    is wrong.

    So ppf-flash finds that interpreter and passes it as `PPF_CTS_BUILD_PYTHON`.
    It is not a setting on the panel: there is exactly one right answer per
    machine, and asking the user for it is the ceremony this project deletes.
    """
    override = os.environ.get("PPF_CTS_BUILD_PYTHON")
    if override and Path(override).is_file():
        return Path(override)

    binary = binary_path()
    if binary is None:
        return None
    repo = binary.parent.parent.parent  # <repo>/target/release/<exe>

    tried = [
        # Upstream's own convention (`blender_addon/debug/orchestrator.py`).
        repo / ".venv" / "Scripts" / "python.exe",
        repo / ".venv" / "bin" / "python",
        # What a Windows native build leaves behind, deps included.
        repo / "build-win-native" / "python" / "python.exe",
    ]
    for python in tried:
        if python.is_file() and _has_frontend_deps(python):
            return python
    for python in tried:
        if python.is_file():
            return python
    return None


@dataclass
class Version:
    raw: str = ""
    protocol: str = ""
    schema: str = ""

    @property
    def compatible(self) -> bool:
        return self.protocol == PROTOCOL_EXPECTED and self.schema == SCHEMA_EXPECTED

    def complaint(self) -> str:
        """Plain words for a mismatch, or an empty string when it matches."""
        if self.compatible:
            return ""
        return i18n.t(
            i18n.MSG_VERSION_MISMATCH,
            their_protocol=self.protocol,
            their_schema=self.schema,
            our_protocol=PROTOCOL_EXPECTED,
            our_schema=SCHEMA_EXPECTED,
        )


def build_skew(path: Path | None = None) -> tuple[Path, Path] | None:
    """The solver binary and its CUDA backend, when the backend is the newer one.

    The two are built by separate steps, and nothing stops them drifting apart.
    When the backend is rebuilt across a commit that changed it, a stale
    executable calling it gets its device allocations wrong and **every** scene
    dies in its first step — a 121-vertex grid included — with either an access
    violation or `invalid argument ... mem.hpp`. Nothing in that points at the
    build, so the hours go into the scene instead.

    Returned as a fact rather than a refusal: a newer backend is not proof of
    incompatibility, and blocking a run on a timestamp would be its own kind of
    wrong. It is worth saying out loud the moment a solve does fail.
    """
    path = path or binary_path()
    if path is None:
        return None
    repo = path.parent.parent.parent
    backends = [
        repo / "crates" / "ppf-cts-solver" / "src" / "cpp" / "build" / "lib"
        / "libsimbackend_cuda.dll",
        repo / "bin" / "libsimbackend_cuda.dll",
    ]
    for backend in backends:
        if backend.is_file() and backend.stat().st_mtime > path.stat().st_mtime:
            return path, backend
    return None


def version(path: Path | None = None, timeout: float = 15.0) -> Version | None:
    """Ask the binary what it is. None when it cannot be run at all."""
    path = path or binary_path()
    if path is None:
        return None
    try:
        done = subprocess.run(
            [str(path), "--version"],
            capture_output=True,
            text=True,
            timeout=timeout,
            creationflags=_NO_WINDOW,
        )
    except (OSError, subprocess.SubprocessError):
        return None

    raw = (done.stdout or done.stderr or "").strip()
    match = re.search(r"protocol v([0-9.]+).*schema v([0-9.]+)", raw)
    if not match:
        return Version(raw=raw)
    return Version(raw=raw, protocol=match.group(1), schema=match.group(2))


# --------------------------------------------------------------------------
# Running one
# --------------------------------------------------------------------------


def free_port() -> int:
    """A port the OS says is free.

    The solver's own default is 9090, which the upstream add-on also uses. Asking
    the OS instead means ppf-flash never fights another tool for a port, and
    there is no port setting to explain to anyone.
    """
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


@dataclass
class Process:
    popen: subprocess.Popen
    port: int
    progress_file: Path
    log_file: Path

    def stop(self) -> None:
        """Ask it to go away, then insist."""
        if self.popen.poll() is not None:
            return
        self.popen.terminate()
        try:
            self.popen.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self.popen.kill()

    def tail(self, lines: int = 40) -> list[str]:
        """The last things the solver said.

        Read from a **file**, never from the process's stdout pipe. Reading a
        live pipe blocks until the process exits, which turns "show me what the
        solver said" into a freeze — and an unread pipe eventually fills and
        blocks the solver itself. The file avoids both.
        """
        try:
            text = self.log_file.read_text(errors="replace")
        except OSError:
            return []
        return [line for line in text.splitlines() if line.strip()][-lines:]


def spawn(port: int | None = None, path: Path | None = None) -> Process | None:
    """Start the solver. The user never manages this process."""
    path = path or binary_path()
    if path is None:
        return None
    port = port or free_port()

    workdir = Path(tempfile.mkdtemp(prefix="ppf-flash-"))
    progress_file = workdir / "progress.log"
    log_file = workdir / "server.log"

    # The build worker's interpreter, found rather than configured.
    environment = os.environ.copy()
    python = build_python()
    if python is not None:
        environment["PPF_CTS_BUILD_PYTHON"] = str(python)

    # To a file, not a pipe: nobody is reading a pipe while the solve runs, and
    # a full pipe buffer stops the solver mid-build with no diagnosis available.
    handle = log_file.open("wb")
    try:
        popen = subprocess.Popen(
            [
                str(path),
                "--host",
                "127.0.0.1",
                "--port",
                str(port),
                "--progress-file",
                str(progress_file),
            ],
            cwd=str(workdir),
            stdout=handle,
            stderr=subprocess.STDOUT,
            env=environment,
            creationflags=_NO_WINDOW,
        )
    finally:
        handle.close()
    return Process(
        popen=popen, port=port, progress_file=progress_file, log_file=log_file
    )


def wait_ready(process: Process, timeout: float = 60.0) -> bool:
    """Poll the progress file for `SERVER_READY`, the way the launcher does.

    The marker appears once the socket is bound, so a client that waits for it
    never races the listener.
    """
    deadline = time.perf_counter() + timeout
    while time.perf_counter() < deadline:
        if process.popen.poll() is not None:
            return False
        try:
            if READY_MARKER in process.progress_file.read_text(errors="replace"):
                return True
        except OSError:
            pass
        time.sleep(0.05)
    return False
