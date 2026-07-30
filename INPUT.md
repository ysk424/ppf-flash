# What ppf-flash accepts

ppf-flash is a separate extension. It does not import Yohsai, does not know Yohsai's
classes, and must keep working if Yohsai's internals change. What it consumes is **Blender
data** — objects, meshes, and published custom properties.

---

## 1. The two inputs

| Input | What it is | Upstream role |
| --- | --- | --- |
| **Garment** | Finished cloth geometry. From Yohsai this is the ordered panel objects; from anywhere else it is whatever mesh the user marks. | `SHELL` |
| **Body** | The collider. **Armature-driven and animated.** | `STATIC`, deforming |

Nothing else is an input. No invisible colliders, no pin rigs beyond an optional vertex
group, no scene profile.

---

## 2. Reading a Yohsai garment without importing Yohsai

Yohsai writes its Kitsuke state to the clothes collection as ordinary custom properties.
Any extension can read them with plain `bpy`:

| Key | Type | Meaning |
| --- | --- | --- |
| `yohsai_kitsuke_parts` | list of names | The ordered panel objects. **Order is authoritative.** |
| `yohsai_kitsuke_seams` | flat int list | Reshape to `(-1, 2)`. Sewn vertex pairs. |
| `yohsai_kitsuke_seam_rest` | flat float list | Seam rest state |
| `yohsai_kitsuke_revision` | int | `> 0` means a completed step exists |
| `yohsai_kitsuke_epoch` | string | Identifies the Yohsai runtime that wrote it |

The collection itself carries `yohsai_role == "clothes"`.

**Seam indices are into the concatenation of the parts in `yohsai_kitsuke_parts` order.**
Vertex `i` of part `k` becomes index `sum(len(parts[0..k-1].data.vertices)) + i`. Rebuilding
that order any other way — sorting by name, using collection order, using selection order —
silently produces a garment sewn to the wrong places.

Validate before trusting: the list must be non-empty and even; every index in
`[0, total_vertex_count)`; no pair joining a vertex to itself. If any check fails, say so in
plain words and ask for one more GRAVITY press. Do not repair it.

This is the entire coupling. Published data, zero imported code, no GPL entanglement, and
nothing breaks when Yohsai refactors.

---

## 3. Why the geometry needs work before the solver will take it

The solver is penetration-free. It **rejects a scene that starts in an intersecting state**.
A finished garment is not automatically an admissible scene, and three things stand between
them. These are solver admissibility requirements, not vendor ceremony — skipping them
means the run fails at session creation.

| Requirement | Value Yohsai uses | Why |
| --- | --- | --- |
| Sewn vertex pairs pushed apart | `1.1 × (2 × gap) + 1e-5` ≈ **2.21 mm** | Coincident stitch vertices read as contact at zero distance |
| Self-intersections resolved | clearance **1 mm**, below the stitch opening | Cloth folded through itself is inadmissible |
| Vertices inside the body pushed out | `1.1 × gap` = **1.1 mm** | A vertex inside the collider cannot be resolved outward later |

Yohsai's `Prepare for ZOZO` performs all three. **ppf-flash must perform them itself,
silently, as part of the one button** — because "open the ZOZO panel" is precisely the step
this project exists to delete, and a separate Prepare press is the same failure in smaller
clothing.

Reference numbers, all metres, from Yohsai's hand-off code:

| Parameter | Value |
| --- | --- |
| Contact gap (cloth and body) | `0.001` |
| Stitch opening | `≈ 0.00221` |
| Pinch-point seam distance | `0.01` |
| Self-intersection clearance | `0.001` |
| Body clearance | `0.0011` |
| Step size | `0.005` |
| Gravity | `[0, 0, -9.81]` |
| Inactive momentum frames | `5` |
| Cloth deformation damping | `0.005` |
| Cloth bending damping | `0.002` |
| Bend rest angle source | `FROM_GEOMETRY` |
| Contact offset | `0.0` |
| Body capture timeout | `300 s` |

These are ppf-flash's v0 defaults. They come from a pipeline that already works; inventing
a second set of numbers is how two tools start disagreeing about the same garment.

**The pinch-point distance is not a rejection threshold.** An earlier draft of this table
called it *"max acceptable input seam distance"*, which reads as *"refuse the garment"* — and
that reading is wrong. Matched sewing closes every seam except a few isolated places —
shoulder, underarm — where the body sits between the two sides and holds them apart.
Upstream excludes those pairs from the stitch-opening step and **welds them shut**
afterwards (`../yohsai/zozo_handoff.py`, the `residual` path). Garments that simulate
perfectly well arrive with a handful of them: the reference garment `CLOTHES_001` has one at
11.5 mm. Report them as a fact, never as a fault. The real failure condition is the one
upstream actually raises — a seam prep cannot open to a positive contact gap.

---

## 4. The animated body

The collider has an armature and deforms over the frame range. Handling it:

1. Detect that the body object is animated — do not ask.
2. Capture the deformation per frame before solving.
3. Report progress. Capture can take minutes; silence reads as a hang.
4. Only then run the cloth solve against the captured sequence.

Upstream exposes this as static-deformation capture with a status query, a capture call,
and a poll for `has_cache` plus `frame_count`. The 300 s timeout is a real timeout, not a
formality — a long range on a dense body reaches it.

A body that does **not** move is the same path with a trivial capture. One code path.

---

## 5. What ppf-flash must not assume

**The garment is not welded.** Panels stay separate islands joined by loose stitch edges.
Manifold, duplicate-face and orientation checks **do not apply** and would reject every
valid input. Yohsai deliberately removed those checks when it removed its welded
`Finished Garment` output, and lost no guarantee by doing so. Do not reintroduce them here
as "sanity checks".

**The garment may still self-intersect after resolution.** Yohsai's resolver caps at 40
smoothing passes, computes how much remains — and the caller discards the result
(`../yohsai/PPF_OPEN_ISSUES.md` item 1). Consequences:

- Session-creation failure is a **normal expected outcome**, not a bug in our code.
- No warning reaches the user beforehand. Our message is the first they see, so it carries
  the whole explanation.
- Whatever ppf-flash resolves itself, it should **keep and report the verdict** rather than
  repeat that mistake. The count of vertices involved in intersections is not the count of
  intersections; do not conflate them (item 2), and record how many passes were used so a
  garment that barely converged does not look identical to one that converged instantly
  (item 4).

**Do not silently modify the user's geometry.** Work on copies. If the garment needs
changes to become admissible, do them on ppf-flash's own copy and say what was done. The
original stays untouched.

**Report the solver's verdict verbatim somewhere.** Plain language on the surface, exact
solver text one click away. Rejection messages are the only ground truth, and hiding them
makes every later bug unfixable.

---

## 6. Input that did not come from Yohsai

A garment with no `yohsai_kitsuke_*` properties is still valid input: the user marks a mesh
as cloth and a mesh as body, and ppf-flash simulates them. There are simply no stitches to
open, so that step is skipped. Same panel, same button, same defaults.
