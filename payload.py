# SPDX-License-Identifier: MIT
"""What actually goes up the wire: the scene, and the parameters.

Both are CBOR wrapped in the schema envelope the server's formats crate defines:
`{"version": 2, "kind": "Scene" | "Param", "payload": ...}`.

**Scene** is a list of object groups. ppf-flash sends exactly two, ever: one
SHELL holding the prepared garment, one STATIC holding the captured body. No
SOLID, no ROD, no PDRD, no SAND — not hidden behind a toggle, not in the code
path (SCOPE.md).

**Param** carries only what this pipeline actually decides. The solver starts from
its own full default table and the wire overrides individual keys, so sending a
subset is not a gap — it is the difference between inheriting a working default
and restating it in a second place where it can drift (SCOPE.md, numbers rule).

Two conventions, both silent when wrong:

* Vertices go up in **local** space with a `transform` the solver applies. The
  prepared garment already holds world positions and sits at the origin, so its
  transform is the plain Z-up → Y-up swap. The captured body is different: those
  positions are already absolute in solver space, so its transform is the
  identity and its rest `vert` is frame 0 of the capture.
* A stitch is not an edge pair. It is four indices and four weights —
  `(a, b, b, b)` with `(1, 1, 0, 0)` — which reads as "vertex `a` sewn to the
  point `b`". Sending a bare pair would be silently misread.
"""

from __future__ import annotations

import hashlib
import uuid as _uuid

import bpy
import numpy as np

from . import defaults

SCHEMA_VERSION = 2
KIND_SCENE = "Scene"
KIND_PARAM = "Param"

UUID_KEY = "ppf_flash_uuid"

# Z-up (Blender) → Y-up (solver): (x, y, z) → (x, z, -y).
ZUP_TO_YUP = np.array(
    [
        [1.0, 0.0, 0.0, 0.0],
        [0.0, 0.0, 1.0, 0.0],
        [0.0, -1.0, 0.0, 0.0],
        [0.0, 0.0, 0.0, 1.0],
    ],
    dtype=np.float64,
)


def _cbor2():
    """The bundled wheel. Imported late so a missing wheel names itself."""
    import cbor2

    return cbor2


def object_uuid(obj: bpy.types.Object) -> str:
    """A stable id for an object, minted once and kept on the object.

    The solver keys everything by uuid, and a fresh one on every press would make
    two runs of the same garment look like two different garments.
    """
    existing = obj.get(UUID_KEY)
    if existing:
        return str(existing)
    minted = str(_uuid.uuid4())
    obj[UUID_KEY] = minted
    return minted


def _numpy_default(encoder, value):
    if isinstance(value, np.ndarray):
        encoder.encode(value.tolist())
        return
    if isinstance(value, np.generic):
        encoder.encode(value.item())
        return
    raise TypeError(f"cannot encode {type(value).__name__} for the solver")


def dumps(kind: str, payload) -> bytes:
    """CBOR bytes in the schema envelope, ready for `upload_atomic`."""
    envelope = {"version": SCHEMA_VERSION, "kind": kind, "payload": payload}
    return _cbor2().dumps(envelope, default=_numpy_default)


def digest(blob: bytes) -> str:
    """A hash of the encoded bytes. The server stores and echoes it, so it only
    has to be stable for us, not to match anyone else's algorithm."""
    return hashlib.sha256(blob).hexdigest()[:32]


# --------------------------------------------------------------------------
# Geometry out of the prepared garment
# --------------------------------------------------------------------------


def _per_triangle_uv(mesh: bpy.types.Mesh, tri_count: int) -> np.ndarray | None:
    """The UV layout as the solver wants it: one (3, 2) corner block per triangle.

    Without this the solver's default anisotropic cloth model has a rest shape of
    zero-area triangles and dies in its first step with nothing written to any
    log. It is the least obvious required field on the wire.
    """
    layer = mesh.uv_layers.active
    if layer is None or not len(mesh.loops):
        return None

    per_loop = np.empty(len(mesh.loops) * 2, dtype=np.float32)
    target = getattr(layer, "uv", None)
    if target is not None:
        target.foreach_get("vector", per_loop)
    else:  # older data API
        layer.data.foreach_get("uv", per_loop)
    per_loop = per_loop.reshape(-1, 2)

    tri_loops = np.empty(tri_count * 3, dtype=np.int32)
    mesh.loop_triangles.foreach_get("loops", tri_loops)
    return per_loop[tri_loops.reshape(-1, 3)]


def mesh_arrays(
    obj: bpy.types.Object,
) -> tuple[np.ndarray, np.ndarray, tuple | None, np.ndarray | None]:
    """Vertices, triangles, stitches and UVs of the prepared garment.

    Stitches are the mesh's loose edges — the edges no face uses. That is exactly
    how the panels stay joined without being welded, so the detection has to agree
    with the solver's: an edge referenced by no loop is a stitch.
    """
    mesh = obj.data

    count = len(mesh.vertices)
    verts = np.empty(count * 3, dtype=np.float32)
    mesh.vertices.foreach_get("co", verts)
    verts = verts.reshape(count, 3)

    mesh.calc_loop_triangles()
    tris = np.empty(len(mesh.loop_triangles) * 3, dtype=np.uint32)
    mesh.loop_triangles.foreach_get("vertices", tris)
    tris = tris.reshape(-1, 3)

    edge_count = len(mesh.edges)
    stitch = None
    if edge_count:
        used = np.zeros(edge_count, dtype=bool)
        loop_count = len(mesh.loops)
        if loop_count:
            loop_edges = np.empty(loop_count, dtype=np.int32)
            mesh.loops.foreach_get("edge_index", loop_edges)
            used[loop_edges] = True

        loose = np.nonzero(~used)[0]
        if loose.size:
            edge_verts = np.empty(edge_count * 2, dtype=np.int32)
            mesh.edges.foreach_get("vertices", edge_verts)
            pairs = np.sort(edge_verts.reshape(edge_count, 2)[loose], axis=1)

            indices = np.empty((pairs.shape[0], 4), dtype=np.uint32)
            indices[:, 0] = pairs[:, 0]
            indices[:, 1] = pairs[:, 1]
            indices[:, 2] = pairs[:, 1]
            indices[:, 3] = pairs[:, 1]
            weights = np.tile(
                np.array([1.0, 1.0, 0.0, 0.0], dtype=np.float32), (pairs.shape[0], 1)
            )
            stitch = (indices, weights)

    return verts, tris, stitch, _per_triangle_uv(mesh, tris.shape[0])


# --------------------------------------------------------------------------
# The two payloads
# --------------------------------------------------------------------------


def scene(cloth: bpy.types.Object, body: bpy.types.Object, captured) -> list[dict]:
    """One SHELL group and one STATIC group. That is the entire type system."""
    verts, tris, stitch, uv = mesh_arrays(cloth)

    shell = {
        "name": str(cloth.name),
        "uuid": object_uuid(cloth),
        "vert": verts,
        "face": tris,
        # The prepared garment holds world positions at the origin, so the
        # transform is the axis swap and nothing else.
        "transform": ZUP_TO_YUP,
    }
    if stitch is not None:
        shell["stitch"] = stitch
    if uv is not None:
        shell["uv"] = uv

    static = {
        "name": str(body.name),
        "uuid": object_uuid(body),
        # Frame 0 of the capture IS the rest pose, already in solver space, so
        # the transform is the identity: transform @ local == vert_frames[0].
        "vert": captured.vert_frames[0],
        "face": captured.tris.astype(np.uint32),
        "transform": np.eye(4, dtype=np.float64),
        "static_deform_animation": {"vert_frames": captured.vert_frames},
    }

    return [
        {"type": "SHELL", "object": [shell]},
        {"type": "STATIC", "object": [static]},
    ]


def param(
    cloth: bpy.types.Object,
    body: bpy.types.Object,
    frame_count: int,
    fps: float,
) -> dict:
    """Scene parameters, plus one material for the cloth and one for the collider.

    Every number here is from `defaults.toml`. Anything absent stays at the
    solver's own default on purpose.
    """
    gap = defaults.get("contact", "gap")
    offset = defaults.get("contact", "offset")
    gravity = defaults.get("solve", "gravity")
    inactive_frames = int(defaults.get("solve", "inactive_momentum_frames"))

    scene_params = {
        "dt": float(defaults.get("solve", "step_size")),
        # (x, y, z) → (x, z, -y), the same swap the transform does for geometry.
        "gravity": [float(gravity[0]), float(gravity[2]), float(-gravity[1])],
        # A count, so the starting frame does not enter: the solve produces
        # solver frames 0..N-1, which playback places on the Blender range.
        "frames": int(frame_count) - 1,
        "fps": float(fps),
    }
    if inactive_frames > 0:
        # Frames of suppressed momentum, expressed in seconds as the solver wants.
        scene_params["inactive-momentum"] = float(inactive_frames) / float(fps)

    # The solver's default cloth model is anisotropic and reads the grain out of
    # the UVs. With the pattern UVs present that is exactly what a garment wants;
    # without them it would be a rest shape of zero-area triangles, so an
    # isotropic model is the only honest choice. One input, one right answer —
    # not a knob.
    has_uv = cloth.data.uv_layers.active is not None
    shell_params = {
        "model": "baraff-witkin" if has_uv else "arap",
        "contact-gap": float(gap),
        "contact-offset": float(offset),
        "deformation-damping": float(defaults.get("cloth", "deformation_damping")),
        "bending-damping": float(defaults.get("cloth", "bending_damping")),
        "bend-rest-from-geometry": (
            1.0 if defaults.get("cloth", "bend_rest_angle") == "FROM_GEOMETRY" else 0.0
        ),
    }
    static_params = {
        "contact-gap": float(gap),
        "contact-offset": float(offset),
    }

    return {
        "scene": scene_params,
        "time_scale": 1.0,
        "group": [
            [shell_params, [str(cloth.name)], [object_uuid(cloth)]],
            [static_params, [str(body.name)], [object_uuid(body)]],
        ],
        "pin_config": {},
    }
