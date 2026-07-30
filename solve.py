# SPDX-License-Identifier: MIT
"""Handing the scene over, running it, and bringing the cloth back.

The whole hand-off, in the order it happens:

1. spawn `ppf-cts-server.exe` on a port the OS says is free, wait for
   `SERVER_READY` in its progress file;
2. `upload_atomic` the Scene and Param payloads together;
3. `build`, then poll — the build is where the solver decides the scene is
   admissible, so this is where a rejection appears;
4. `start`, then poll the frame counter;
5. read `vert_N.bin` out of the project's output directory and write it back into
   Blender as a point cache the garment plays through.

The solver process is spawned, never configured, and stopped when we are done.
There is no Connect button because there is nothing to connect to yet when the
user presses Run, and nothing left to disconnect from afterwards.

**The solver's own words are kept.** A rejection here is a normal, expected
outcome (INPUT.md §5) and our message is the first the user sees, so the exact
text is stored alongside the plain-language one rather than being summarised away.
"""

from __future__ import annotations

import struct
import time
from dataclasses import dataclass, field
from pathlib import Path

import bpy
import numpy as np

from . import client as client_mod
from . import i18n, payload, server

RESULT_SUFFIX = "_FLASH_RESULT"
POLL_SECONDS = 0.25


@dataclass
class Solved:
    project: str = ""
    root: str = ""
    frames_written: int = 0
    result: bpy.types.Object | None = None
    cache_path: str = ""
    seconds: float = 0.0
    # Set when the solve stopped before the end but left usable frames behind.
    stopped_at: int = 0
    stop_reason: str = ""
    solver_text: list[str] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.result is not None and not self.problems

    @property
    def partial(self) -> bool:
        return self.result is not None and bool(self.stopped_at)


def project_name(collection_name: str) -> str:
    """A project name the server can use as a directory name."""
    safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in collection_name)
    return f"ppf_flash_{safe}" or "ppf_flash"


def _record(result: Solved, status: dict) -> None:
    """Keep the solver's own text: its status, its error, its violations.

    Line by line, because the solver's error carries its last 32 log lines with
    it. Those belong under Details; a status line is one sentence.
    """
    lines: list[str] = []
    error = str(status.get("error") or "").strip()
    if error:
        lines.extend(error.splitlines())
    for violation in status.get("violations") or []:
        lines.extend(str(violation).splitlines())
    for line in lines:
        if line and line not in result.solver_text:
            result.solver_text.append(line)


# --------------------------------------------------------------------------
# Bringing the result back
# --------------------------------------------------------------------------


def _output_dir(root: str) -> Path:
    return Path(root) / "session" / "output"


def _vertex_map(root: str, uuid: str, verts: int) -> np.ndarray | None:
    """Where this object's vertices live in the solver's flat vertex array.

    The build reorders vertices — for colouring and matrix blocking — so the
    output arrays are in *solver* order, not the order they were sent in. The
    session's `map.pickle` records, per object uuid, the solver index of each of
    that object's vertices. Reading the leading rows instead of applying this map
    returns the right positions attached to the wrong vertices, which looks like
    a garment shredded into needles and nothing like an obvious indexing bug.
    """
    path = Path(root) / "session" / "map.pickle"
    if not path.is_file():
        return None
    try:
        envelope = payload._cbor2().loads(path.read_bytes())
        table = envelope.get("payload", envelope) if isinstance(envelope, dict) else None
        raw = table.get(uuid) if isinstance(table, dict) else None
        if raw is None:
            return None
        indices = np.asarray(raw, dtype=np.int64)
    except Exception:
        return None
    return indices if indices.size == verts else None


def _read_frames(root: str, uuid: str, verts: int) -> list[np.ndarray]:
    """The positions to play back, one array per solver frame.

    **`vert_0.bin` counts.** It is the pose at simulated time zero — the garment
    as it was handed over — and solver frame *n* plays on Blender frame
    *n + start*. So `vert_0` belongs on the start frame and `vert_1` on the frame
    after it. Skipping it (it is not a *simulated* step, and upstream leaves it out
    of its progress count for that reason) slides the whole animation one frame
    early and throws away the pose the user set up. A frame range of 1–25 has 25
    frames to show and 24 steps to compute; both numbers are right, for different
    questions.

    Each file is raw float32 xyz for the whole scene, in solver vertex order, so
    the garment's own rows are gathered through the session's vertex map.
    """
    directory = _output_dir(root)
    first = 0 if (directory / "vert_0.bin").is_file() else 1
    index_map = _vertex_map(root, uuid, verts)

    frames: list[np.ndarray] = []
    index = first
    while True:
        path = directory / f"vert_{index}.bin"
        if not path.is_file():
            break
        raw = np.frombuffer(path.read_bytes(), dtype=np.float32).reshape(-1, 3)
        if index_map is None:
            # Without the map we cannot say which row belongs to which vertex.
            # Guessing produces a plausible-looking, silently wrong garment.
            return []
        frames.append(np.ascontiguousarray(raw[index_map]))
        index += 1
    return frames


def _write_pc2(path: Path, frames: list[np.ndarray], start_frame: int) -> None:
    """A PC2 point cache Blender can play through a Mesh Cache modifier.

    Positions come back in solver space, so they are converted on the way in:
    solver `(x, y, z)` → Blender `(x, -z, y)`.
    """
    points = frames[0].shape[0]
    with path.open("wb") as handle:
        handle.write(b"POINTCACHE2\0")
        handle.write(struct.pack("<iiffi", 1, points, float(start_frame), 1.0, len(frames)))
        for frame in frames:
            blender = np.column_stack(
                (frame[:, 0], -frame[:, 2], frame[:, 1])
            ).astype(np.float32)
            handle.write(blender.tobytes())


def _cache_directory() -> Path:
    """Next to the .blend when it is saved, in the temp directory when it is not."""
    if bpy.data.filepath:
        return Path(bpy.data.filepath).parent
    return Path(bpy.app.tempdir)


def _result_object(cloth: bpy.types.Object, cache: Path, start_frame: int):
    """A copy of the garment that plays the cache back.

    A Mesh Cache modifier rather than baked shape keys: it is the same mechanism
    upstream uses, it costs one file, and the result stays editable.
    """
    name = cloth.name.replace("_FLASH_CLOTH", "") + RESULT_SUFFIX
    existing = bpy.data.objects.get(name)
    if existing is not None:
        mesh = existing.data
        bpy.data.objects.remove(existing, do_unlink=True)
        if mesh is not None and mesh.users == 0:
            bpy.data.meshes.remove(mesh)

    mesh = cloth.data.copy()
    mesh.name = name
    obj = bpy.data.objects.new(name, mesh)
    for collection in cloth.users_collection:
        collection.objects.link(obj)

    modifier = obj.modifiers.new(name="ppf-flash cache", type="MESH_CACHE")
    modifier.cache_format = "PC2"
    modifier.filepath = str(cache)
    modifier.play_mode = "SCENE"
    modifier.frame_start = float(start_frame)
    modifier.frame_scale = 1.0

    # Our own working copy sits in the same place as the result and turns the
    # drape into a mess of coincident surfaces. It stays in the file — the
    # verdict lives on it — but it gets out of the way.
    cloth.hide_viewport = True
    return obj


# --------------------------------------------------------------------------
# The hand-off
# --------------------------------------------------------------------------


# Stages, in the order they happen.
STAGE_SENDING = "SENDING"
STAGE_BUILDING = "BUILDING"
STAGE_RUNNING = "RUNNING"
STAGE_DONE = "DONE"
STAGE_FAILED = "FAILED"

# A build that has not finished in this long is not going to. The solve gets an
# hour; the user can stop it at any point, which is the real answer to a long run.
BUILD_TIMEOUT = 900.0
SOLVE_TIMEOUT = 3600.0


class Session:
    """One hand-off, advanced one step at a time.

    Stepped rather than blocking, because the caller is Blender's main thread: a
    loop that waits here freezes the interface, and a frozen interface reads as a
    hang no matter what the status line says. `start()` gets as far as dispatching
    the build; every `step()` is one status round-trip.
    """

    def __init__(
        self,
        garment_collection: bpy.types.Collection,
        cloth: bpy.types.Object,
        body: bpy.types.Object,
        captured,
        frame_start: int,
        frame_count: int,
        fps: float,
    ) -> None:
        self.result = Solved(project=project_name(garment_collection.name))
        self.stage = STAGE_SENDING
        self.label = i18n.t(i18n.MSG_SOLVE_SENDING)
        self.frame = 0
        self.total_frames = frame_count

        self._cloth = cloth
        self._body = body
        self._captured = captured
        self._frame_start = frame_start
        self._frame_count = frame_count
        self._fps = fps
        self._process: server.Process | None = None
        self._client: client_mod.Client | None = None
        self._started = time.perf_counter()
        self._deadline = self._started + BUILD_TIMEOUT

    # -- lifecycle --------------------------------------------------------

    def start(self) -> bool:
        """Spawn the solver, send the scene, and ask it to build."""
        scene_bytes = payload.dumps(
            payload.KIND_SCENE, payload.scene(self._cloth, self._body, self._captured)
        )
        param_bytes = payload.dumps(
            payload.KIND_PARAM,
            payload.param(self._cloth, self._body, self._frame_count, self._fps),
        )

        self._process = server.spawn()
        if self._process is None:
            return self._fail(i18n.t(i18n.MSG_SOLVER_NOT_FOUND))
        if not server.wait_ready(self._process):
            return self._fail(i18n.t(i18n.MSG_SOLVE_NO_READY))

        self._client = client_mod.Client(port=self._process.port)
        try:
            self._client.upload(
                self.result.project,
                scene_bytes,
                param_bytes,
                payload.digest(scene_bytes),
                payload.digest(param_bytes),
            )
            status = self._client.command(self.result.project, "build")
        except client_mod.SolverError as exc:
            return self._fail(str(exc))

        _record(self.result, status)
        self.result.root = str(status.get("root", ""))
        self.stage = STAGE_BUILDING
        self.label = i18n.t(i18n.MSG_SOLVE_BUILDING)
        return True

    def step(self) -> str:
        """One status round-trip. Returns the current stage."""
        if self.stage in (STAGE_DONE, STAGE_FAILED) or self._client is None:
            return self.stage

        if time.perf_counter() > self._deadline:
            self._fail(i18n.t(i18n.MSG_SOLVE_TIMEOUT, label=self.label))
            return self.stage

        try:
            status = self._client.status(self.result.project)
        except client_mod.SolverError as exc:
            self._fail(str(exc))
            return self.stage

        _record(self.result, status)
        state = str(status.get("status", ""))
        if status.get("root"):
            self.result.root = str(status["root"])
        self.frame = int(status.get("frame") or 0)

        if state == client_mod.STATUS_FAILED:
            if self.stage == STAGE_BUILDING:
                self._fail(i18n.t(i18n.MSG_SOLVE_REFUSED))
                return self.stage
            # A solve that stopped partway still simulated everything before the
            # frame it stopped on, and those frames are worth having. Throwing
            # them away because the last one failed is the opposite of honest.
            return self._finish(stopped_at=self.frame)

        if self.stage == STAGE_BUILDING:
            if state == client_mod.STATUS_BUILDING:
                info = str(status.get("info") or "").strip()
                self.label = info or i18n.t(i18n.MSG_SOLVE_BUILDING)
                return self.stage
            # Built. Off it goes.
            try:
                self._client.command(self.result.project, "start")
            except client_mod.SolverError as exc:
                self._fail(str(exc))
                return self.stage
            self.stage = STAGE_RUNNING
            self.label = i18n.t(i18n.MSG_SOLVE_RUNNING)
            self._deadline = time.perf_counter() + SOLVE_TIMEOUT
            return self.stage

        if self.stage == STAGE_RUNNING:
            if state in (client_mod.STATUS_BUSY, client_mod.STATUS_SAVING):
                return self.stage
            # The solver went quiet with frames on disk: fetch them.
            return self._finish()

        return self.stage

    def cancel(self) -> None:
        """Stop the solve and the process. Called on Esc, and on the way out."""
        if self.stage not in (STAGE_DONE, STAGE_FAILED):
            self.stage = STAGE_FAILED
        self._shutdown()

    # -- internals --------------------------------------------------------

    def _finish(self, stopped_at: int = 0) -> str:
        frames = _read_frames(
            self.result.root,
            payload.object_uuid(self._cloth),
            len(self._cloth.data.vertices),
        )
        if not frames:
            self._fail(
                i18n.t(i18n.MSG_SOLVE_FAILED)
                if stopped_at
                else i18n.t(i18n.MSG_SOLVE_NO_FRAMES, root=self.result.root)
            )
            return self.stage

        cache = _cache_directory() / f"{self.result.project}.pc2"
        _write_pc2(cache, frames, self._frame_start)
        self.result.cache_path = str(cache)
        self.result.frames_written = len(frames)
        self.result.result = _result_object(self._cloth, cache, self._frame_start)
        if stopped_at:
            self.result.stopped_at = stopped_at
            self.result.stop_reason = self._reason()
        self.stage = STAGE_DONE
        self._shutdown()
        return self.stage

    def _reason(self) -> str:
        """Why the solve stopped, in the user's vocabulary.

        A mid-solve self-intersection is the expected way a dense garment fails
        (INPUT.md §5), so it gets named rather than left as solver jargon.
        """
        for line in self.result.solver_text:
            if "ntersection detected" in line or "intersection_free=false" in line:
                return i18n.t(i18n.MSG_SOLVE_STOPPED_FOLDED)
        for line in self.result.solver_text:
            if line and not line.startswith(("*", ">", "-", "=", "[", "#")):
                return line
        return i18n.t(i18n.MSG_SOLVE_FAILED)

    def _fail(self, message: str) -> bool:
        """Record a failure as one sentence, with the rest kept under Details.

        The solver hands back its last 32 log lines attached to the error. Putting
        that whole block in the status line buries the sentence that matters under
        a wall of `asm_contact...50 msec`, both in the panel and in Blender's
        report banner. One line out front, everything kept behind it.
        """
        lines = [line for line in message.splitlines() if line.strip()]
        headline = lines[0] if lines else i18n.t(i18n.MSG_SOLVE_FAILED)
        for extra in lines[1:]:
            if extra not in self.result.solver_text:
                self.result.solver_text.append(extra)
        if headline not in self.result.problems:
            self.result.problems.append(headline)
        self.stage = STAGE_FAILED
        self._shutdown()
        return False

    def _shutdown(self) -> None:
        self.result.seconds = time.perf_counter() - self._started
        if self._process is None:
            return
        # Whatever it said last is the ground truth for a refusal.
        for line in self._process.tail():
            if line not in self.result.solver_text:
                self.result.solver_text.append(line)
        if self._client is not None:
            try:
                self._client.command(self.result.project, "terminate")
            except Exception:
                pass
        self._process.stop()
        self._process = None
        self._client = None


def summary(result: Solved) -> list[str]:
    if result.result is None:
        return result.problems
    headline = (
        i18n.t(
            i18n.MSG_SOLVE_PARTIAL,
            name=result.result.name,
            frames=result.frames_written,
            frame=result.stopped_at,
            reason=result.stop_reason,
        )
        if result.partial
        else i18n.t(
            i18n.MSG_SOLVE_DONE,
            name=result.result.name,
            frames=result.frames_written,
            seconds=f"{result.seconds:.1f}",
        )
    )
    return [
        headline,
        i18n.t(i18n.MSG_SOLVE_CACHE, path=result.cache_path),
        *result.problems,
    ]
