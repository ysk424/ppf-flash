# SPDX-License-Identifier: MIT
"""Making the garment admissible, on a copy, without being asked.

The solver is penetration-free: it refuses a scene that starts in an intersecting
state. A finished garment is not automatically an admissible scene, and three
things stand between them (INPUT.md §3):

1. sewn vertex pairs pushed apart, or coincident stitches read as contact at zero
   distance;
2. self-intersections resolved, or cloth folded through itself is inadmissible;
3. vertices inside the body pushed out, since a vertex inside the collider cannot
   be resolved outward later.

All three happen here, silently, as part of the one button — "open the ZOZO
panel" is precisely the step this project exists to delete, and a separate
Prepare press is the same failure in smaller clothing.

**The verdict is kept.** The existing pipeline computes how much
self-intersection remains and then discards it (`../yohsai/PPF_OPEN_ISSUES.md`
item 1), so a garment that barely converged looks identical to one that converged
instantly. Everything measured here is returned and reported: passes used,
vertices left involved, seams welded, vertices pushed out. The count of vertices
involved in intersections is *not* the count of intersections, and is never
labelled as one.

The algorithm follows Yohsai's `zozo_handoff.py`, which produces scenes this
solver already accepts. It is reimplemented rather than imported — ppf-flash is a
separate extension and shares no code with Yohsai — and the numbers come from
`defaults.toml`, so there is one place they can disagree from.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from . import defaults, i18n

PREP_ROLE_KEY = "ppf_flash_role"
PREP_ROLE_CLOTH = "prep_cloth"
PREP_SOURCE_KEY = "ppf_flash_source_collection"


@dataclass
class Prepared:
    """The admissible copy, and the whole truth about how it got that way."""

    cloth: bpy.types.Object | None = None
    verts: int = 0
    faces: int = 0
    seam_pairs: int = 0
    welded_pinch_points: int = 0
    max_seam_before: float = 0.0
    min_seam_gap: float = 0.0
    smoothing_passes_used: int = 0
    smoothing_passes_max: int = 0
    verts_in_intersections: int = 0
    verts_pushed_out_of_body: int = 0
    has_pattern_uv: bool = False
    smoothing_timed_out: bool = False
    problems: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.cloth is not None and not self.problems


# --------------------------------------------------------------------------
# The body, as a surface to measure against
# --------------------------------------------------------------------------


def body_surface(
    body: bpy.types.Object, depsgraph
) -> tuple[BVHTree, np.ndarray] | tuple[None, None]:
    """A world-space BVH of the body as it is posed right now, and its centroid.

    Evaluated, not raw: the collider is armature-driven, and prep has to clear the
    pose the garment actually starts on.
    """
    evaluated = body.evaluated_get(depsgraph)
    mesh = evaluated.to_mesh()
    if mesh is None:
        return None, None
    try:
        matrix = evaluated.matrix_world
        points = [matrix @ v.co for v in mesh.vertices]
        mesh.calc_loop_triangles()
        tris = [tuple(t.vertices) for t in mesh.loop_triangles]
        if not points or not tris:
            return None, None
        tree = BVHTree.FromPolygons(points, tris, all_triangles=True, epsilon=0.0)
        centroid = np.mean(np.array([tuple(p) for p in points], dtype=np.float64), axis=0)
        return tree, centroid
    finally:
        evaluated.to_mesh_clear()


# --------------------------------------------------------------------------
# The garment, flattened into one array set
# --------------------------------------------------------------------------


PATTERN_ATTRIBUTE = "yohsai_pattern_position"
PATTERN_UV_NAME = "ppf-flash pattern"


def _pattern_coords(obj: bpy.types.Object) -> np.ndarray | None:
    """The panel's flat pattern coordinates, if it carries them.

    These matter more than they look: the solver's default cloth model is
    anisotropic, and it reads warp and weft out of the UV layout. A garment sent
    without one gets a rest shape of zero-area triangles, and the solver dies in
    its first step with no message at all — which is a long way from "check the
    UVs". Yohsai publishes the real pattern coordinates per vertex, so cloth
    stretches along the fabric grain rather than along an invented direction.
    """
    mesh = obj.data
    attribute = mesh.attributes.get(PATTERN_ATTRIBUTE)
    if (
        attribute is None
        or attribute.domain != "POINT"
        or attribute.data_type != "FLOAT_VECTOR"
        or len(attribute.data) != len(mesh.vertices)
    ):
        return None
    flat = np.empty(len(mesh.vertices) * 3, dtype=np.float64)
    attribute.data.foreach_get("vector", flat)
    return flat.reshape(-1, 3)[:, :2]


def _gather(parts: list[bpy.types.Object]) -> tuple[np.ndarray, list, list, list]:
    """World-space vertices, triangles, panel edges and per-vertex panel index.

    Concatenated in the order the caller passes the parts — which is
    `yohsai_kitsuke_parts` order, because seam indices point into exactly that
    (INPUT.md §2). Nothing here may re-sort it.
    """
    positions: list[tuple[float, float, float]] = []
    tris: list[tuple[int, int, int]] = []
    edges: list[tuple[int, int]] = []
    panel_of_vertex: list[int] = []
    patterns: list[np.ndarray] = []
    have_pattern = True

    offset = 0
    for panel_index, obj in enumerate(parts):
        mesh = obj.data
        matrix = obj.matrix_world
        positions.extend(tuple(matrix @ v.co) for v in mesh.vertices)
        panel_of_vertex.extend([panel_index] * len(mesh.vertices))
        edges.extend(
            (int(e.vertices[0]) + offset, int(e.vertices[1]) + offset) for e in mesh.edges
        )
        mesh.calc_loop_triangles()
        tris.extend(
            tuple(int(i) + offset for i in t.vertices) for t in mesh.loop_triangles
        )
        coords = _pattern_coords(obj)
        if coords is None:
            have_pattern = False
        else:
            patterns.append(coords)
        offset += len(mesh.vertices)

    # All panels or none: a garment with pattern coordinates on half its panels
    # would get a rest shape that is right in places, which is worse than plainly
    # falling back to the isotropic model.
    pattern = np.vstack(patterns) if have_pattern and patterns else None

    return (
        np.array(positions, dtype=np.float64),
        tris,
        edges,
        panel_of_vertex,
        pattern,
    )


# --------------------------------------------------------------------------
# 1. Opening the stitches
# --------------------------------------------------------------------------


def _seam_components(seams: np.ndarray) -> tuple[dict[int, set[int]], list[list[int]]]:
    """Connected groups of sewn vertices, so each stitch cluster is opened once."""
    adjacency: dict[int, set[int]] = {}
    for a_value, b_value in seams:
        a, b = int(a_value), int(b_value)
        adjacency.setdefault(a, set()).add(b)
        adjacency.setdefault(b, set()).add(a)

    components: list[list[int]] = []
    remaining = set(adjacency)
    while remaining:
        start = min(remaining)
        stack = [start]
        remaining.discard(start)
        component: list[int] = []
        while stack:
            vertex = stack.pop()
            component.append(vertex)
            for neighbour in sorted(adjacency[vertex], reverse=True):
                if neighbour in remaining:
                    remaining.discard(neighbour)
                    stack.append(neighbour)
        components.append(sorted(component))
    return adjacency, components


def _layer_colours(adjacency: dict[int, set[int]], component: list[int]) -> dict[int, int]:
    """Which layer each sewn vertex goes onto, so every stitch gets a real gap.

    Two vertices joined by a stitch must not land on the same layer or the gap
    between them stays zero. Highest-degree vertices are coloured first, which
    keeps the common case at two layers and still copes with a three-way junction.
    """
    colours: dict[int, int] = {}
    for vertex in sorted(component, key=lambda item: (-len(adjacency[item]), item)):
        used = {colours[n] for n in adjacency[vertex] if n in colours}
        colour = 0
        while colour in used:
            colour += 1
        colours[vertex] = colour
    return colours


def _component_normal(
    tree: BVHTree, centroid: np.ndarray, coords: np.ndarray, component: list[int]
) -> tuple[np.ndarray, float]:
    """Which way is 'away from the body' for this stitch cluster, and how close it is."""
    centre = np.mean(coords[component], axis=0)
    normal = None
    nearest = tree.find_nearest(Vector(centre))
    if nearest is not None and nearest[1] is not None:
        location, surface_normal = nearest[0], nearest[1]
        candidate = np.asarray(tuple(surface_normal), dtype=np.float64)
        length = float(np.linalg.norm(candidate))
        if length > 1.0e-10:
            candidate /= length
            outward = centre - np.asarray(tuple(location), dtype=np.float64)
            if float(np.dot(outward, candidate)) < 0.0:
                candidate *= -1.0
            normal = candidate
    if normal is None:
        normal = centre - centroid
    length = float(np.linalg.norm(normal))
    normal = np.array((0.0, 0.0, 1.0)) if length <= 1.0e-10 else normal / length

    closest = float("inf")
    for vertex in component:
        hit = tree.find_nearest(Vector(coords[vertex]))
        if hit is not None and hit[3] is not None:
            closest = min(closest, float(hit[3]))
    return normal, closest


def _open_stitches(
    coords: np.ndarray,
    seams: np.ndarray,
    tree: BVHTree,
    centroid: np.ndarray,
    result: Prepared,
) -> np.ndarray:
    """Push every sewn pair apart to the stitch opening, and weld the pinch points.

    Pinch points — the isolated places where the body sits between the two sides
    and holds them apart — are excluded from the opening and welded shut instead.
    They are a normal feature of a sewn garment, not a fault (INPUT.md §3).
    """
    opening = defaults.get("contact", "stitch_opening")
    body_clearance = defaults.get("contact", "body_clearance")
    pinch_threshold = defaults.get("input", "pinch_point_distance")

    before = np.linalg.norm(coords[seams[:, 0]] - coords[seams[:, 1]], axis=1)
    result.max_seam_before = float(np.max(before)) if before.size else 0.0

    pinch = np.nonzero(before > pinch_threshold)[0]
    open_seams = np.delete(seams, pinch, axis=0)
    result.welded_pinch_points = int(pinch.size)

    coords = coords.copy()
    adjacency, components = _seam_components(open_seams)
    for component in components:
        normal, closest = _component_normal(tree, centroid, coords, component)
        colours = _layer_colours(adjacency, component)
        members = set(component)
        # How far the pair is already separated along the push direction — the
        # layer spacing has to exceed it, or opening the cluster closes a pair.
        projections = [
            abs(float(np.dot(coords[int(b)] - coords[int(a)], normal)))
            for a, b in open_seams
            if int(a) in members
        ]
        spacing = opening + max(projections, default=0.0)
        clearance = (
            max(0.0, body_clearance - closest) if np.isfinite(closest) else 0.0
        )
        for vertex in component:
            coords[vertex] += normal * (clearance + colours[vertex] * spacing)

    # A pinch pair is filled by welding both ends onto whichever one sits further
    # outside the body, so neighbouring triangles stretch across the gap instead
    # of being driven inward.
    for index in pinch:
        first, second = int(seams[index, 0]), int(seams[index, 1])
        near_first = tree.find_nearest(Vector(coords[first]))
        near_second = tree.find_nearest(Vector(coords[second]))
        distance_first = float(near_first[3] or 0.0) if near_first else 0.0
        distance_second = float(near_second[3] or 0.0) if near_second else 0.0
        anchor = first if distance_first >= distance_second else second
        coords[first] = coords[anchor]
        coords[second] = coords[anchor]

    if open_seams.size:
        after = np.linalg.norm(coords[open_seams[:, 0]] - coords[open_seams[:, 1]], axis=1)
        result.min_seam_gap = float(np.min(after))
        if result.min_seam_gap + 1.0e-8 < opening:
            result.problems.append(
                i18n.t(
                    i18n.MSG_PREP_NO_GAP,
                    mm=f"{result.min_seam_gap * 1000:.3f}",
                    want=f"{opening * 1000:.2f}",
                )
            )
    else:
        result.min_seam_gap = opening
    return coords


# --------------------------------------------------------------------------
# 2. Resolving self-intersections
# --------------------------------------------------------------------------


def _intersecting_vertices(
    coords: np.ndarray, tris: list, face_verts: list[set[int]], edges: list
) -> set[int]:
    """Vertices caught up in a self-intersection, by two trees at once.

    The solver decides with exact predicates, which a float ray test cannot
    mirror. A strict tree and a 1 mm-inflated tree do not even nest, so the union
    of both is used: the strict tree catches real piercings, the inflated tree
    catches near-touches and coplanar overlaps. Smoothing until neither reports a
    hit leaves the exact test a clearance below the stitch openings, so the
    intentional loose stitches are never mistaken for folds.
    """
    clearance = defaults.get("contact", "self_intersection_clearance")
    points = [Vector(p) for p in coords]
    strict = BVHTree.FromPolygons(points, tris, all_triangles=True, epsilon=0.0)
    inflated = BVHTree.FromPolygons(points, tris, all_triangles=True, epsilon=clearance)

    hits: set[int] = set()
    for a, b in inflated.overlap(inflated):
        if a < b and not (face_verts[a] & face_verts[b]):
            hits.update(tris[a])
            hits.update(tris[b])

    for tree in (strict, inflated):
        for a, b in edges:
            start = Vector(coords[a])
            direction = Vector(coords[b]) - start
            length = direction.length
            if length < 1.0e-9:
                continue
            direction = direction / length
            hit = tree.ray_cast(start + direction * 1.0e-8, direction, length - 2.0e-8)
            if hit and hit[0] is not None and hit[2] is not None:
                face = hit[2]
                if a not in tris[face] and b not in tris[face]:
                    hits.add(a)
                    hits.add(b)
                    hits.update(tris[face])
    return hits


def _resolve_self_intersections(
    coords: np.ndarray, tris: list, edges: list, result: Prepared, on_pass=None
) -> np.ndarray:
    """Unfold folded regions by smoothing them, and report what it cost.

    Pushing folds apart cascades and never converges, so each intersecting
    cluster and its two-ring neighbourhood is strongly smoothed instead, which
    unfolds the crumple. The folds sit outside the body, so flattening them does
    not drive cloth inward.

    Bounded by passes *and* by time. On a garment that starts deeply inside the
    body, every pass finds thousands of vertices and the pass cap alone is not a
    bound anyone would wait for. `on_pass` is called after each pass so a caller
    driving this from a timer can report progress and stay interruptible.
    """
    max_passes = int(defaults.get("prep", "max_smoothing_passes"))
    budget = float(defaults.get("prep", "max_smoothing_seconds"))
    result.smoothing_passes_max = max_passes
    started = time.perf_counter()

    face_verts = [set(t) for t in tris]
    neighbours: list[list[int]] = [[] for _ in range(len(coords))]
    seen: list[set[int]] = [set() for _ in range(len(coords))]
    for a, b in edges:
        if b not in seen[a]:
            neighbours[a].append(b)
            seen[a].add(b)
        if a not in seen[b]:
            neighbours[b].append(a)
            seen[b].add(a)

    coords = coords.copy()
    involved: set[int] = set()
    used = 0
    for _pass in range(max_passes):
        involved = _intersecting_vertices(coords, tris, face_verts, edges)
        if not involved:
            break
        if time.perf_counter() - started > budget:
            result.smoothing_timed_out = True
            break
        used += 1
        # Smooth the neighbourhood around each hit, not just the hit itself.
        for _ring in range(2):
            grown = set(involved)
            for vertex in involved:
                grown.update(neighbours[vertex])
            involved = grown
        for _sub in range(4):
            updates = {
                vertex: coords[neighbours[vertex]].mean(axis=0)
                for vertex in involved
                if neighbours[vertex]
            }
            for vertex, target in updates.items():
                coords[vertex] = 0.6 * target + 0.4 * coords[vertex]
        result.smoothing_passes_used = used
        if on_pass is not None:
            on_pass(used, len(involved))

    result.smoothing_passes_used = used
    result.verts_in_intersections = len(
        _intersecting_vertices(coords, tris, face_verts, edges)
    )
    return coords


# --------------------------------------------------------------------------
# 3. Clearing the body
# --------------------------------------------------------------------------


def _push_out_of_body(
    coords: np.ndarray, tree: BVHTree, result: Prepared
) -> np.ndarray:
    """Move any vertex that ended up inside the collider back onto its surface."""
    clearance = defaults.get("contact", "body_clearance")
    coords = coords.copy()
    pushed = 0
    for index in range(len(coords)):
        hit = tree.find_nearest(Vector(coords[index]))
        if hit is None or hit[0] is None:
            continue
        location, normal = hit[0], hit[1]
        if (Vector(coords[index]) - location).dot(normal) < 0.0:
            coords[index] = np.array(location + normal * clearance)
            pushed += 1
    result.verts_pushed_out_of_body = pushed
    return coords


# --------------------------------------------------------------------------
# Building the copy
# --------------------------------------------------------------------------


def _prep_collection(
    context, source: bpy.types.Collection
) -> bpy.types.Collection:
    """Where ppf-flash keeps its own copies. The user's garment is never touched."""
    name = f"{source.name}_FLASH"
    for collection in bpy.data.collections:
        if (
            collection.get(PREP_ROLE_KEY) == PREP_ROLE_CLOTH
            and collection.get(PREP_SOURCE_KEY) == source.name
        ):
            for obj in list(collection.objects):
                mesh = obj.data if obj.type == "MESH" else None
                bpy.data.objects.remove(obj, do_unlink=True)
                if mesh is not None and mesh.users == 0:
                    bpy.data.meshes.remove(mesh)
            return collection

    collection = bpy.data.collections.new(name)
    collection[PREP_ROLE_KEY] = PREP_ROLE_CLOTH
    collection[PREP_SOURCE_KEY] = source.name
    context.scene.collection.children.link(collection)
    return collection


def _write_pattern_uv(mesh: bpy.types.Mesh, pattern: np.ndarray) -> None:
    """Put the pattern coordinates on the mesh as its UV layer.

    A real UV layer rather than a private array: it is what the solver reads, and
    it is something the user can open the UV editor and look at.
    """
    layer = mesh.uv_layers.new(name=PATTERN_UV_NAME, do_init=False)
    corner_verts = np.empty(len(mesh.loops), dtype=np.int32)
    mesh.loops.foreach_get("vertex_index", corner_verts)
    per_loop = pattern[corner_verts].astype(np.float32)
    target = getattr(layer, "uv", None)
    if target is not None:
        target.foreach_set("vector", per_loop.ravel())
    else:  # older data API
        layer.data.foreach_set("uv", per_loop.ravel())


def _build_object(
    context,
    source: bpy.types.Collection,
    coords: np.ndarray,
    tris: list,
    edges: list,
    seams: np.ndarray,
    panel_of_vertex: list[int],
    pattern: np.ndarray | None,
) -> bpy.types.Object:
    """One mesh, panels as separate islands, seams as loose edges.

    The garment is deliberately **not** welded: the solver reads a loose edge
    between two islands as a stitch, which is what holds the panels together
    while it drapes. Manifold and duplicate-face checks do not apply to this and
    would reject every valid garment (INPUT.md §5).
    """
    collection = _prep_collection(context, source)
    name = f"{source.name}_FLASH_CLOTH"

    stitch_edges = [(int(a), int(b)) for a, b in seams if int(a) != int(b)]
    mesh = bpy.data.meshes.new(name)
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    mesh.from_pydata([tuple(p) for p in coords], list(edges) + stitch_edges, list(tris))
    mesh.update(calc_edges=True, calc_edges_loose=True)

    panel = mesh.attributes.new(name="ppf_flash_panel", type="INT", domain="POINT")
    for item, value in zip(panel.data, panel_of_vertex):
        item.value = value

    if pattern is not None:
        _write_pattern_uv(mesh, pattern)

    obj[PREP_ROLE_KEY] = PREP_ROLE_CLOTH
    obj[PREP_SOURCE_KEY] = source.name
    return obj


def run(context, garment, body: bpy.types.Object, frame: int | None = None, on_pass=None) -> Prepared:
    """Everything between a finished garment and a scene the solver will accept.

    `frame` is the frame the solve starts on, and it matters more than it looks.
    Prep measures the garment against the body **as it is posed on that frame** —
    the pose the solve actually begins from. Using whatever frame happens to be
    current instead can hand the resolver a garment buried inside a body in a
    completely different pose (a start frame outside the armature's action leaves
    it at its rest pose), and then unfolding grinds for minutes against a state
    the solve will never see.
    """
    result = Prepared()
    scene = context.scene
    saved_frame = scene.frame_current
    if frame is not None and frame != saved_frame:
        scene.frame_set(frame)

    try:
        depsgraph = context.evaluated_depsgraph_get()
        tree, centroid = body_surface(body, depsgraph)
    finally:
        if frame is not None and frame != saved_frame:
            scene.frame_set(saved_frame)

    if tree is None:
        result.problems.append(i18n.t(i18n.MSG_PREP_NO_BODY_SURFACE, name=body.name))
        return result

    coords, tris, edges, panel_of_vertex, pattern = _gather(garment.parts)
    result.has_pattern_uv = pattern is not None
    seams = (
        np.array(garment.seams, dtype=np.int64)
        if garment.seams
        else np.zeros((0, 2), dtype=np.int64)
    )
    result.verts = len(coords)
    result.faces = len(tris)
    result.seam_pairs = int(seams.shape[0])

    if seams.size:
        coords = _open_stitches(coords, seams, tree, centroid, result)
    coords = _resolve_self_intersections(coords, tris, edges, result, on_pass=on_pass)
    coords = _push_out_of_body(coords, tree, result)

    result.cloth = _build_object(
        context, garment.collection, coords, tris, edges, seams, panel_of_vertex, pattern
    )
    return result


def summary(result: Prepared) -> list[str]:
    """What prep did, in the order it did it."""
    if result.cloth is None:
        return result.problems
    lines = [
        i18n.t(
            i18n.MSG_PREP_DONE,
            verts=result.verts,
            faces=result.faces,
            seams=result.seam_pairs,
        )
    ]
    if result.seam_pairs:
        lines.append(
            i18n.t(i18n.MSG_PREP_GAP, mm=f"{result.min_seam_gap * 1000:.2f}")
        )
    if result.welded_pinch_points:
        lines.append(
            i18n.t(i18n.MSG_PREP_WELDED, count=result.welded_pinch_points)
        )
    lines.append(
        i18n.t(
            i18n.MSG_PREP_SMOOTHING_TIMEOUT
            if result.smoothing_timed_out
            else i18n.MSG_PREP_SMOOTHING,
            used=result.smoothing_passes_used,
            cap=result.smoothing_passes_max,
            seconds=f"{defaults.get('prep', 'max_smoothing_seconds'):.0f}",
        )
    )
    if result.verts_in_intersections:
        lines.append(
            i18n.t(i18n.MSG_PREP_STILL_FOLDED, verts=result.verts_in_intersections)
        )
    else:
        lines.append(i18n.t(i18n.MSG_PREP_CLEAR))
    if result.verts_pushed_out_of_body:
        lines.append(
            i18n.t(i18n.MSG_PREP_PUSHED_OUT, count=result.verts_pushed_out_of_body)
        )
    lines.append(
        i18n.t(i18n.MSG_PREP_PATTERN_UV if result.has_pattern_uv else i18n.MSG_PREP_NO_PATTERN)
    )
    lines.extend(result.problems)
    return lines
