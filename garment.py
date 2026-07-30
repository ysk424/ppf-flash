# SPDX-License-Identifier: MIT
"""Reading the garment and the body out of the scene as published Blender data.

Nothing here imports Yohsai. Yohsai persists its Kitsuke state as ordinary
custom properties on the clothes collection, and those properties are the entire
coupling (INPUT.md §2). A garment with no Yohsai properties is still valid input:
it is simply a collection of meshes with no stitches to open.

The rules that are easy to get wrong and expensive to get wrong:

* `yohsai_kitsuke_parts` order is authoritative. Seam indices point into the
  concatenation of the parts *in that order*. Rebuilding the order by name, by
  collection order, or by selection order sews the garment to the wrong places
  and nothing complains.
* Validate before trusting. A bad seam list is reported in plain words and left
  alone — repairing someone else's sewing state is not this tool's job.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import bpy

from . import defaults, i18n

# Published Yohsai keys. Read-only, every one of them.
ROLE = "yohsai_role"
KEY_PARTS = "yohsai_kitsuke_parts"
KEY_SEAMS = "yohsai_kitsuke_seams"
KEY_SEAM_REST = "yohsai_kitsuke_seam_rest"
KEY_REVISION = "yohsai_kitsuke_revision"
KEY_EPOCH = "yohsai_kitsuke_epoch"

ROLE_CLOTHES = "clothes"
# Collections and objects Yohsai produced for the ZOZO panel hand-off. ppf-flash
# exists so that path is not taken, so its leftovers are never our input.
HANDOFF_ROLES = {"zozo_handoff", "zozo_cloth", "zozo_body"}


# --------------------------------------------------------------------------
# Detection
# --------------------------------------------------------------------------


def _collections_in(scene: bpy.types.Scene) -> list[bpy.types.Collection]:
    """Every collection reachable from the scene, parents before children."""
    out: list[bpy.types.Collection] = []
    stack = [scene.collection]
    while stack:
        current = stack.pop(0)
        out.append(current)
        stack.extend(current.children)
    return out


def find_cloth(scene: bpy.types.Scene) -> bpy.types.Collection | None:
    """The garment collection, or None if the scene does not obviously have one.

    A Yohsai clothes collection wins. Ties are broken by Kitsuke revision, so a
    scene holding several garments offers the most recently sewn one.
    """
    candidates = [
        c
        for c in _collections_in(scene)
        if c.get(ROLE) == ROLE_CLOTHES and c.get(ROLE) not in HANDOFF_ROLES
    ]
    if not candidates:
        return None
    candidates.sort(key=lambda c: (int(c.get(KEY_REVISION, 0)), c.name), reverse=True)
    return candidates[0]


def _is_handoff(obj: bpy.types.Object) -> bool:
    return obj.get(ROLE) in HANDOFF_ROLES


def find_body(
    scene: bpy.types.Scene, cloth: bpy.types.Collection | None = None
) -> bpy.types.Object | None:
    """The collider: the biggest armature-driven mesh that is not the garment.

    Deliberately a rule and not a guess at intent — the user can always
    override it in the panel, and an override that is wrong is visible.
    """
    excluded = set()
    if cloth is not None:
        excluded.update(o.name for o in cloth.all_objects)

    candidates = []
    for obj in scene.objects:
        if obj.type != "MESH" or obj.name in excluded or _is_handoff(obj):
            continue
        if not any(m.type == "ARMATURE" for m in obj.modifiers):
            continue
        candidates.append(obj)
    if not candidates:
        return None
    candidates.sort(key=lambda o: (len(o.data.vertices), o.name), reverse=True)
    return candidates[0]


def is_animated(obj: bpy.types.Object | None) -> bool:
    """True when the collider actually deforms over the frame range.

    Detected, never asked (README: 'The body deforms — this is not an edge
    case'). A body that does not move takes the same path with a trivial
    capture.
    """
    if obj is None:
        return False
    for mod in obj.modifiers:
        if mod.type == "ARMATURE" and mod.object is not None:
            arm = mod.object
            if arm.animation_data and arm.animation_data.action:
                return True
            if arm.animation_data and arm.animation_data.nla_tracks:
                return True
    return bool(obj.animation_data and obj.animation_data.action)


def frame_range(obj: bpy.types.Object | None) -> tuple[int, int] | None:
    """The frame range the collider is animated over, if it declares one."""
    if obj is None:
        return None
    for mod in obj.modifiers:
        if mod.type == "ARMATURE" and mod.object is not None:
            anim = mod.object.animation_data
            if anim and anim.action:
                start, end = anim.action.frame_range
                return int(round(start)), int(round(end))
    return None


# --------------------------------------------------------------------------
# Reading and validation
# --------------------------------------------------------------------------


@dataclass
class Garment:
    """What ppf-flash found, and what is wrong with it.

    `problems` are reasons the solver would refuse the scene, phrased for the
    person who built the garment. `notes` are facts worth showing that are not
    faults.
    """

    collection: bpy.types.Collection | None = None
    source: str = "none"  # "yohsai" | "marked" | "none"
    parts: list[bpy.types.Object] = field(default_factory=list)
    seams: list[tuple[int, int]] = field(default_factory=list)
    total_verts: int = 0
    revision: int = 0
    epoch: str = ""
    max_seam_distance: float = 0.0
    residual_seams: int = 0
    problems: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.collection is not None and not self.problems


def _read_parts_in_yohsai_order(
    collection: bpy.types.Collection, garment: Garment
) -> list[bpy.types.Object]:
    """Resolve `yohsai_kitsuke_parts` to objects, keeping its order exactly."""
    names = [str(n) for n in collection[KEY_PARTS]]
    parts: list[bpy.types.Object] = []
    for name in names:
        obj = collection.all_objects.get(name) or bpy.data.objects.get(name)
        if obj is None or obj.type != "MESH":
            garment.problems.append(i18n.t(i18n.MSG_PANEL_MISSING, name=name))
            continue
        parts.append(obj)
    return parts


def _validate_seams(garment: Garment, raw: list[int]) -> None:
    """Check the seam list the way INPUT.md §2 requires, and refuse to repair it."""
    if len(raw) == 0:
        garment.problems.append(i18n.t(i18n.MSG_NO_SEAMS))
        return
    if len(raw) % 2 != 0:
        garment.problems.append(i18n.t(i18n.MSG_ODD_SEAMS, count=len(raw)))
        return

    total = garment.total_verts
    pairs: list[tuple[int, int]] = []
    out_of_range = 0
    self_pairs = 0
    for i in range(0, len(raw), 2):
        a, b = int(raw[i]), int(raw[i + 1])
        if not (0 <= a < total and 0 <= b < total):
            out_of_range += 1
            continue
        if a == b:
            self_pairs += 1
            continue
        pairs.append((a, b))

    if out_of_range:
        garment.problems.append(
            i18n.t(i18n.MSG_SEAMS_OUT_OF_RANGE, count=out_of_range, total=total)
        )
    if self_pairs:
        garment.problems.append(i18n.t(i18n.MSG_SELF_PAIRS, count=self_pairs))
    garment.seams = pairs


def _measure_seams(garment: Garment) -> None:
    """How far apart the sewn pairs actually are, in world space.

    Pairs wider than the pinch-point threshold are *not* a fault. Matched sewing
    closes every seam except a few isolated places — shoulder, underarm — where
    the body sits between the two sides and holds them apart. Prep welds those
    shut and leaves them out of the stitch-opening step. Reporting them as
    failures would refuse a garment that already simulates.

    The real failure condition is a seam that prep cannot open to a positive
    contact gap, and that is prep's own check, not a guess made here.
    """
    if not garment.seams:
        return

    coords: list = []
    for part in garment.parts:
        matrix = part.matrix_world
        coords.extend(matrix @ v.co for v in part.data.vertices)

    worst = 0.0
    threshold = defaults.get("input", "pinch_point_distance")
    residual = 0
    for a, b in garment.seams:
        d = (coords[a] - coords[b]).length
        if d > worst:
            worst = d
        if d > threshold:
            residual += 1
    garment.max_seam_distance = worst
    garment.residual_seams = residual

    if residual:
        garment.notes.append(
            i18n.t(
                i18n.MSG_PINCH_POINTS,
                count=residual,
                total=len(garment.seams),
                mm=f"{threshold * 1000:.0f}",
            )
        )


def read(
    collection: bpy.types.Collection | None,
    body: bpy.types.Object | None = None,
) -> Garment:
    """Everything ppf-flash knows about a candidate garment, faults included.

    `body` is excluded from the garment. Without that, a collection holding both
    a cloth and a collider — which the ZOZO hand-off collection does — gets the
    body merged in as another panel, and prep spends minutes trying to unfold a
    human as if it were fabric.
    """
    garment = Garment(collection=collection)
    if collection is None:
        garment.problems.append(i18n.t(i18n.MSG_NO_GARMENT))
        return garment

    # The hand-off collection is the path this project exists to replace, and its
    # cloth is welded with the body copied in beside it. Naming the real garment
    # is far more use than trying to make sense of the copy.
    if collection.get(ROLE) in HANDOFF_ROLES:
        source = str(collection.get("yohsai_source_collection", "") or "")
        garment.problems.append(
            i18n.t(i18n.MSG_GARMENT_IS_HANDOFF, name=collection.name, source=source)
            if source
            else i18n.t(i18n.MSG_GARMENT_IS_HANDOFF_NO_SOURCE, name=collection.name)
        )
        return garment

    if KEY_PARTS in collection.keys():
        garment.source = "yohsai"
        garment.revision = int(collection.get(KEY_REVISION, 0))
        garment.epoch = str(collection.get(KEY_EPOCH, ""))
        garment.parts = _read_parts_in_yohsai_order(collection, garment)
    else:
        garment.source = "marked"
        garment.parts = [
            o
            for o in collection.all_objects
            if o.type == "MESH" and o is not body and not _is_handoff(o)
        ]
        garment.notes.append(i18n.t(i18n.MSG_MARKED_MESHES))

    if not garment.parts:
        garment.problems.append(i18n.t(i18n.MSG_NO_MESHES))
        return garment

    garment.total_verts = sum(len(p.data.vertices) for p in garment.parts)

    if garment.source == "yohsai":
        if garment.revision <= 0:
            garment.problems.append(i18n.t(i18n.MSG_NO_KITSUKE))
        raw = collection.get(KEY_SEAMS)
        _validate_seams(garment, list(raw) if raw is not None else [])
        _measure_seams(garment)

    return garment


def summary(garment: Garment) -> list[str]:
    """Short lines for the panel. Facts first, then faults."""
    if garment.collection is None:
        return [i18n.t(i18n.MSG_PICK_GARMENT)]

    line = i18n.t(
        i18n.MSG_GARMENT_LINE, panels=len(garment.parts), verts=garment.total_verts
    )
    if garment.seams:
        line += i18n.t(i18n.MSG_GARMENT_SEAMS, seams=len(garment.seams))
    if garment.source == "yohsai":
        line += i18n.t(i18n.MSG_GARMENT_KITSUKE, revision=garment.revision)
    lines = [line]
    if garment.max_seam_distance:
        lines.append(
            i18n.t(i18n.MSG_WIDEST_SEAM, mm=f"{garment.max_seam_distance * 1000:.1f}")
        )
    lines.extend(garment.notes)
    lines.extend(garment.problems)
    return lines
