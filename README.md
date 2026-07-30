# ppf-flash

**An independent Blender extension that simulates a finished garment on an animated body.
Two roles, one button.**

Not affiliated with, sponsored by, or endorsed by ZOZO, Inc. or the maintainers of the
upstream PPF Contact Solver. See [`NOTICE`](./NOTICE) and [`LICENSING.md`](./LICENSING.md).

**State:** wired end to end. One press detects the garment, the body and the frame range,
prepares an admissible copy, captures the moving body, spawns the solver, sends the scene
and its parameters, runs it, and binds the result back as a point cache — modal, so Blender
stays usable, with Esc to stop.

Verified against `CLOTHES_001` (4 panels, 6563 verts, 220 seams) on the animated
`CC_Base_Body` (225k verts, frames 1–25): prep opens every stitch to 2.21 mm and leaves no
folds, capture reads 5.6 M vertex positions in ~1 s, and the solve returns **24 frames in
125 s** with the drape playing back in Blender.

Getting the first drape needed the local solver binaries rebuilt: they were older than their
own CUDA backend DLL, and every scene — down to a 121-vertex grid — died in its first step.
That is diagnosed in [`ROADMAP.md`](./ROADMAP.md#the-local-solver-build-was-mismatched--fixed-2026-07-30),
because the next person to hit it should not have to bisect it again.

---

## What this is not

**ppf-flash is not part of Yohsai.** It is a separate extension with its own repository,
its own manifest, and its own panel. It imports no Yohsai code. Yohsai is simply the tool
that usually produces the garment it eats — one known producer, not a dependency.

*(Earlier drafts in this repo described it as a Yohsai module or a Yohsai panel button.
Those drafts were wrong and have been corrected.)*

---

## The moment this exists for

You finish the garment in Yohsai. It fits, it hangs, the panels are sewn. You think:

> *"good — now let's simulate it."*

You open the ZOZO Contact Solver panel, and your will to continue evaporates on contact.

That reaction is not a character flaw. Counted from the source, the upstream add-on
registers **216 operators** and **103 properties in `ui/state.py` alone**. Before you reach
`Run`, the panel offers you: Connect · Open / Save / Reload / Clear Profile · Start Server
on Remote · Stop Server on Remote · Install cbor2 · Install Paramiko · Install Docker-Py ·
Git Pull · Compile · Build · Remove Isolated Vertices · Transfer.

Every one of those is legitimate for a general research engine serving shells, solids,
rods, rigid bodies and sand across local, remote, Docker and cloud backends. None of it is
what a person who has just finished a dress needs to see.

**ppf-flash is the panel you open instead.**

---

## Why "flash"

The industry settled on a naming convention for exactly this shape of product: a capable
family ships a **Pro** tier and a **Flash** tier — same lineage, fewer knobs, fast enough
that you actually press the button. Google and Microsoft both use it, so the word already
means the right thing.

| Tier | Here |
| --- | --- |
| Pro | Upstream PPF Contact Solver — every object type, every backend, research fidelity |
| **Flash** | **ppf-flash — SHELL + STATIC, fixed defaults, one press** |

The name claims **time-to-first-result**, not solver quality. The physics is the same
solver. Flash is what we remove from the path to it.

---

## The job

```
Yohsai: garment finished, panels sewn, drape settled
            │
            │   ← the ZOZO panel goes here today. This is where people stop.
            ▼
        ppf-flash          one panel, one button
            │              SHELL = the garment · STATIC = the animated body
            ▼
   PPF contact solver      unmodified upstream, separate process
            │
            ▼
        cloth cache back in Blender
```

**Input:** a finished garment, and a body that has an armature and animates.
**Output:** the garment simulated against that moving body, cached back.
**Interaction budget:** pick cloth, pick body, confirm the frame range, press Run.

---

## The body deforms — this is not an edge case

The collider is a rigged, animated mesh. The garment is simulated against a body that
**moves**, not against a mannequin standing still.

In upstream terms this is a STATIC group whose object is deforming, which requires a
per-frame capture pass before the solve. Upstream supports it, and Yohsai's MCP client
already drives it (`get_static_deformation_status` → `capture_static_deformation` → poll
until cached, 300 s timeout).

For ppf-flash this is a **v0 requirement, not a v1 nicety**, and it must be invisible:
detect that the body is animated, capture it, show honest progress, continue. Never ask the
user whether they would like a static deformation capture.

---

## Only SHELL and STATIC

| Role | Upstream type | What it is |
| --- | --- | --- |
| **Cloth** | `SHELL` | The finished garment |
| **Body** | `STATIC` | The animated collider |

That is the entire type system. No SOLID, no ROD, no PDRD, no SAND — not hidden behind an
advanced toggle, not in an enum, not in the code path. Anything that exists only to serve
those types is surface area this project does not carry.

---

## Product promise

| Promise | Detail |
| --- | --- |
| **Two roles only** | SHELL and STATIC. No type enum on any panel. |
| **No connection ceremony** | No profiles, no remote server management, no dependency installers, no git pull, no compile step in the user's face. |
| **Deforming body handled silently** | Armature-driven collider captured automatically. |
| **Sensible fixed defaults** | One cloth preset, one collider preset. No empty parameter forest. |
| **Local GPU** | Windows x64 + NVIDIA. Cloud and Docker are not on the path at all. |
| **Honest failure** | A rejected garment says what to change, in the user's vocabulary. |
| **Honest progress** | A GPU solve with no feedback reads as a hang. |

Success metric: **the panel never causes the reaction that made this project necessary.**

---

## Input contract

ppf-flash reads Blender data, not another add-on's internals. Yohsai persists its sewing
state as ordinary custom properties on the clothes collection — `yohsai_kitsuke_seams`,
`yohsai_kitsuke_parts`, and friends — which any extension can read with plain `bpy`.

That is the whole coupling: **published data, zero imported code.** Details, numbers and
the traps in [`INPUT.md`](./INPUT.md).

---

## Architecture

UI and solver are separate processes, and the solver is **used exactly as shipped**.
`ppf-cts-server.exe` is already built in `../ppf-contact-solver/target/release/`; ppf-flash
spawns it, waits for `SERVER_READY` in `progress.log`, and talks to it over its wire
protocol — TCP, a 4-byte header, a JSON request line, CBOR payloads. Pure Python, one
bundled `cbor2` wheel, no upstream add-on involved.

Local GPU only. There is no remote backend, so there are no profiles, no SSH, no Docker,
and none of the buttons that exist to manage them.

The panel is four controls: **Cloth · Body · Start frame · End frame**, then **Run**.
See [`ROADMAP.md`](./ROADMAP.md#the-panel).

---

## Docs

| File | Purpose |
| --- | --- |
| [`README.md`](./README.md) | This charter |
| [`INPUT.md`](./INPUT.md) | What ppf-flash accepts, and what it must not assume |
| [`SETUP_FATIGUE.md`](./SETUP_FATIGUE.md) | The panel problem, measured |
| [`SCOPE.md`](./SCOPE.md) | Keep / drop matrix |
| [`ROADMAP.md`](./ROADMAP.md) | Order of work and the open decision |
| [`LICENSING.md`](./LICENSING.md) | Licence posture, and the one thing that has to stay true |
| [`NOTICE`](./NOTICE) | Attribution |
| [`LICENSE`](./LICENSE) | MIT |

## Code

| File | Purpose |
| --- | --- |
| `blender_manifest.toml` | Extension id `ppf_flash`, one bundled `cbor2` wheel |
| `__init__.py` | The four properties, and detection that pre-fills them |
| `panel.py` | The panel: Cloth · Body · Frames · Run · status |
| `garment.py` | Reading and validating the garment as published Blender data |
| `server.py` | Locating the stock solver and checking its protocol version |
| `ops.py` | Run |
| `i18n.py` | Every sentence ppf-flash writes, and its Japanese |
| `defaults.toml` · `defaults.py` | Every number, in one place ([`INPUT.md`](./INPUT.md) §3) |

Installed for development as a directory junction into Blender's `user_default` extensions
folder, so the working copy *is* the installed extension.

---

## Local neighbours

| Path | Role |
| --- | --- |
| `../yohsai` | Produces the finished garment. Separate extension, separate repo. |
| `../ppf-contact-solver` | Upstream solver, third party, symlinked into `user_default`. Read it; do not vendor it. |
| `../build_windows_Release_x64_vc17_Release/bin/blender.exe` | The Blender 5.2 build this targets |

---

## Written with an LLM

**This extension was written by Claude Opus** — the code, and the documents around it — in
one session, working against a live Blender scene and the upstream solver's source rather
than from a specification.

**If you want to change it, point an LLM at the repository.** That is the intended way to
work on it, and the docs are shaped for it. Start with
[**Landmines: everything that was silent when wrong**](./ROADMAP.md#landmines-everything-that-was-silent-when-wrong)
— ten traps, each with the symptom, what it actually is, and the one-line check that
settles it. Every one was hit for real here, and in every case the symptom pointed
somewhere else: a garment shredded into needles is a vertex-order bug, not a material
setting; a solver that dies on a 121-vertex grid is a stale build, not your scene. A model
reading that table starts where this one finished; a model reading only the code starts
where it began.

## License, in one line

**MIT.** No solver code is vendored — the shipped binary is spawned — and the one bundled
dependency (`cbor2`) is MIT too. Two rules survive anyway: keep files honestly attributed,
never imply endorsement. See [`LICENSING.md`](./LICENSING.md).
