# SPDX-License-Identifier: MIT
"""Capturing the body as it moves.

The collider is a rigged, animated mesh, and the garment is simulated against a
body that *moves*. That is the normal case here, not an edge case, and it must be
invisible: detect that the body is animated, capture it, show honest progress,
continue (README).

There is **no capture request on the wire.** `capture_static_deformation` exists
only in upstream's Blender-side code, never in the solver crates: capturing means
stepping the frames ourselves, sampling the depsgraph, and shipping the resulting
per-frame positions with the scene. So the whole cost is ours, and so are the
numbers to report while it runs.

Two conventions that are silent when wrong:

* **Solver space is Y-up**; Blender is Z-up. A position converts as
  `(x, y, z) → (x, z, -y)`. A garment simulated lying on its face is this
  conversion and nothing else.
* **Row 0 is the pose at the start frame**, and row *i* is frame offset *i*.
  There is no time array on the wire, so the rows cannot desync from the frame
  rate by construction — but they can be off by one if row 0 is anything else.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field

import bpy
import numpy as np

from . import i18n


@dataclass
class Capture:
    """The body's motion, in solver space, plus what it cost to get it."""

    vert_frames: list[np.ndarray] = field(default_factory=list)
    tris: np.ndarray | None = None
    verts: int = 0
    seconds: float = 0.0
    problems: list[str] = field(default_factory=list)

    @property
    def frames(self) -> int:
        return len(self.vert_frames)

    @property
    def ok(self) -> bool:
        return bool(self.vert_frames) and not self.problems


def _solver_positions(evaluated, mesh) -> np.ndarray:
    """Absolute vertex positions of an evaluated mesh, in solver (Y-up) space."""
    count = len(mesh.vertices)
    local = np.empty(count * 3, dtype=np.float64)
    mesh.vertices.foreach_get("co", local)
    local = local.reshape(count, 3)

    matrix = np.array(evaluated.matrix_world, dtype=np.float64)
    world = local @ matrix[:3, :3].T + matrix[:3, 3]
    # Z-up (Blender) -> Y-up (solver): (x, y, z) -> (x, z, -y)
    return np.column_stack((world[:, 0], world[:, 2], -world[:, 1])).astype(np.float32)


def _triangles(mesh) -> np.ndarray:
    mesh.calc_loop_triangles()
    tris = np.empty(len(mesh.loop_triangles) * 3, dtype=np.int32)
    mesh.loop_triangles.foreach_get("vertices", tris)
    return tris.reshape(-1, 3)


def run(
    context,
    body: bpy.types.Object,
    frame_start: int,
    frame_end: int,
    on_progress=None,
) -> Capture:
    """Step the frame range and record the body's deformation.

    The scene's current frame is restored afterwards: the user's timeline
    position is not ours to move, even temporarily.
    """
    result = Capture()
    scene = context.scene
    saved_frame = scene.frame_current
    started = time.perf_counter()
    total = frame_end - frame_start + 1

    try:
        for index, frame in enumerate(range(frame_start, frame_end + 1)):
            scene.frame_set(frame)
            evaluated = body.evaluated_get(context.evaluated_depsgraph_get())
            mesh = evaluated.to_mesh()
            if mesh is None:
                result.problems.append(
                    i18n.t(i18n.MSG_CAPTURE_NO_MESH, name=body.name, frame=frame)
                )
                return result
            try:
                positions = _solver_positions(evaluated, mesh)
                if result.tris is None:
                    result.tris = _triangles(mesh)
                    result.verts = positions.shape[0]
                elif positions.shape[0] != result.verts:
                    # Topology that changes mid-range cannot be a single collider:
                    # every frame has to index the same vertices.
                    result.problems.append(
                        i18n.t(
                            i18n.MSG_CAPTURE_TOPOLOGY_CHANGED,
                            name=body.name,
                            frame=frame,
                            was=result.verts,
                            now=positions.shape[0],
                        )
                    )
                    return result
                result.vert_frames.append(positions)
            finally:
                evaluated.to_mesh_clear()

            if on_progress is not None:
                on_progress(index + 1, total)
    finally:
        scene.frame_set(saved_frame)
        result.seconds = time.perf_counter() - started

    return result


def summary(result: Capture) -> list[str]:
    if not result.vert_frames:
        return result.problems
    positions = result.frames * result.verts
    return [
        i18n.t(
            i18n.MSG_CAPTURE_DONE,
            frames=result.frames,
            verts=result.verts,
            millions=f"{positions / 1e6:.1f}",
            seconds=f"{result.seconds:.1f}",
        ),
        *result.problems,
    ]
