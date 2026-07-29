# ppf-light

**A thin contact path for cloth (SHELL) + STATIC colliders.**

Not affiliated with or endorsed by ZOZO, Inc.  
Derived in spirit from ZOZO’s open-source [PPF Contact Solver](https://github.com/st-tech/ppf-contact-solver) (Apache-2.0). Attribution lives in [`NOTICE`](./NOTICE).

This directory is a **design home**, not yet a full fork. It exists so Seizu / Housei / Yohsai work can aim at a product that is usable **before** you are exhausted by setup.

---

## The problem we are solving

Full PPF is an extraordinary offline solver. For a dress-up pipeline it is often **too much surface area**:

1. Make groups  
2. Assign object types (SHELL / SOLID / ROD / PDRD / STATIC / SAND…)  
3. Tune material stacks and presets  
4. Wire pins, stitches, profiles, colliders  
5. Connect server / Docker / GPU path  
6. **Only then** press simulate  

By step 5 many sessions already feel like work is done — and no cloth has moved.

**ppf-light** assumes the real product moment is:

> *Body is STATIC (or armature-driven STATIC). Garment is SHELL. Press once.*

Everything else is either deferred or out of scope.

---

## Product promise

| Promise | Detail |
| --- | --- |
| **Two roles only** | `CLOTH` (= SHELL) and `BODY` (= STATIC). No ROD / SOLID / SAND / PDRD in the default UI. |
| **One-click-ish setup** | Import or pick Body + Clothes → defaults applied → Transfer → Run. |
| **Sensible defaults** | One cotton-like cloth preset; one sticky STATIC body; no empty param forest. |
| **Local GPU first** | Windows + NVIDIA path first. Cloud / Docker optional later, not required to start. |
| **Yohsai / Seizu friendly** | Accept meshes that already carry seams / panels from pattern tools; do not re-invent sewing UI. |

Success metric: **a user can get a first drape without reading a catalogue of object types.**

---

## Explicit non-goals (v0)

- Full fidelity with every PPF example scene  
- Rods, hair, yarn, sand, volumetric solids as first-class citizens  
- Remote macOS → cloud farm as the primary path  
- Replacing Yohsai’s interactive Kitsuke (that stays Seizu / Housei side)  
- Using **ZOZO** in the **product or repository name** (trademark / “official” confusion). Credit stays in NOTICE / README.

---

## Name

| Use | String |
| --- | --- |
| Public repo / Blender id | `ppf-light` / `ppf_light` |
| Private folders | fine either way |
| Marketing | “PPF-light (cloth + static)” |
| Attribution | “Based on ZOZO’s PPF Contact Solver (Apache-2.0)” |

---

## Relationship to the giant solver

```
ppf-contact-solver (upstream, full)
        │
        │  subset / facade / optional slim binary later
        ▼
   ppf-light  ──►  Seizu / Housei handoff  ──►  optional full PPF for final quality
```

Two viable implementation styles (decide later):

1. **Facade** — still spawn full `ppf-cts-server`, but Blender UI + encoder only speak SHELL + STATIC and apply fixed profiles.  
2. **True slim** — feature-flag or fork the solver/host to drop unused types (harder, smaller runtime).

**v0 should be the facade.** Setup is the fatigue; binary size is secondary until the UX works.

---

## Minimal operator flow (target UX)

```
1. Select Body mesh  →  [Mark Body]     →  STATIC + default collider material
2. Select Cloth mesh →  [Mark Cloth]    →  SHELL + default fabric
3. Optional pins     →  vertex group "pin" or selected verts
4. [Run]             →  ensure local solver → transfer → simulate → write PC2 / mesh cache
```

No group tree gardening for the happy path. Advanced panel can still expose full params later.

---

## Defaults (starting point — not sacred)

| Role | Type | Material idea |
| --- | --- | --- |
| Cloth | SHELL | Soft woven / cotton-like; stretch limit strict; moderate bending |
| Body | STATIC | High friction, zero thickness games; contact gap from Yohsai-scale (mm) |
| Gravity | on | World −Z, 9.81 |
| Duration | short | Enough for settle, not a fashion film |

Calibrated PPF fabric presets remain a **later** import, not a setup gate.

---

## Docs in this folder

| File | Purpose |
| --- | --- |
| [`README.md`](./README.md) | This charter |
| [`NOTICE`](./NOTICE) | Upstream attribution |
| [`SETUP_FATIGUE.md`](./SETUP_FATIGUE.md) | Why full PPF exhausts users before sim |
| [`SCOPE.md`](./SCOPE.md) | Keep / drop matrix |
| [`ROADMAP.md`](./ROADMAP.md) | Facade → optional slim binary |

---

## Nearby projects (local)

| Path | Role |
| --- | --- |
| `../ppf-contact-solver` | Full upstream (read, do not bloat) |
| `../yohsai` / `../yohsai-RTX` | Pattern → dress; hands off meshes |
| Future Seizu / Housei | Product split; ppf-light is the offline sim sink |

---

## License posture

- Prefer **Apache-2.0** for code that copies or wraps upstream.  
- Keep **NOTICE** accurate.  
- Do not imply ZOZO endorsement.  
- CC character meshes never ship; sample patterns may live with Seizu/Yohsai samples only.
