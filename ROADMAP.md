# Roadmap

## Decided: stock server, own client, local only

**The solver is used exactly as shipped.** `ppf-cts-server.exe` is already built at
`../ppf-contact-solver/target/release/`. It is not forked, not rebuilt, not configured — it
is spawned. ppf-flash speaks to it directly and never involves the upstream Blender add-on.

Everything needed for that is already documented in upstream's own source:

| Fact | Where |
| --- | --- |
| Binary takes `--host` `--port` `--debug` `--progress-file` and nothing else | `crates/ppf-cts-server/src/main.rs` |
| Writes `SERVER_STARTING`, then `SERVER_READY` once bound — the launcher just greps | same, and `blender_addon/core/effect_runner.py` |
| Wire protocol: TCP, 4-byte header `TCMD` / `JSON` / `BDAT`; `JSON` is one newline-terminated document whose `request` field picks the handler | `crates/ppf-cts-server/src/protocol.rs` |
| Mesh and parameter payloads are CBOR | `blender_addon/core/encoder/cbor_encode.py` |
| `--version` reports protocol and schema version for a compatibility check | `main.rs::version_line` |

The upstream add-on speaks all of this from **pure Python**, which is the proof that
ppf-flash can too. The only third-party dependency is `cbor2`, and it ships as a wheel in
our manifest the way Yohsai ships pypdf — so the *Install cbor2* button never exists here.

**What this deletes outright, not hides:** Connect · Disconnect · Abort · Open / Save /
Reload / Clear Profile · Start / Stop Server on Remote · Install cbor2 · Install Paramiko ·
Install Docker-Py · Git Pull · Compile · Build. There is one backend, it is local, and
there is no money for a remote one — so the entire remote axis is out of the product, not
tucked behind a toggle.

**One risk, with its mitigation.** A hand-written client must track `PROTOCOL_VERSION`. The
server reports protocol and schema version via `--version`, so ppf-flash checks at spawn and
says *"this solver speaks protocol vN, I speak vM"* rather than failing somewhere obscure
later. Cheap, and it must exist from the first commit.

## The easier road not taken: driving the upstream add-on

Upstream's Blender add-on exposes an **MCP server**, and another tool can drive it: create
groups, assign objects, capture the deformation, press Run — all over a socket, without
writing a wire client, a CBOR encoder, prep, or a vertex-map reader. Yohsai already does
exactly this. It is unquestionably less code, and it was the obvious alternative.

It is not what ppf-flash does, for reasons that are the whole point of the project:

| | Driving the add-on | Spawning the solver (what we do) |
| --- | --- | --- |
| Requires the ZOZO add-on installed and configured | yes | no |
| The 216-operator panel still has to exist and hold correct state | yes | no |
| Failure modes | ours *plus* the add-on's UI state machine | the solver's, reported verbatim |
| What we own | a remote-control script | the whole hand-off |

The add-on's panel is not an implementation detail we can route around by scripting it — it
*is* the thing this project exists to delete. Driving it would mean the user still installs
it, still keeps its state valid, and still meets it the moment anything goes wrong.

The cost of the harder road was real: the wire protocol, the CBOR schema, the UV requirement,
the vertex map, the frame convention. Every one of them is written down in this file, and
each was a day's mistake exactly once. Anyone wanting the easier path can still take it —
it is a genuinely reasonable choice for a tool that is allowed to depend on the add-on.

## The panel

Four controls. That is the specification, not an aspiration.

```
┌─ ppf-flash ──────────────┐
│  Cloth   [ ▾ garment  ]  │
│  Body    [ ▾ collider ]  │
│  Frames  [ start ][ end ]│
│                          │
│        [    Run    ]     │
│  status: …               │
└──────────────────────────┘
```

Each one earns its place under the fixed-answer rule in [`SCOPE.md`](./SCOPE.md): the
answers genuinely differ every time. Frames default to the scene range, so in practice they
are usually already correct and the user only confirms.

**No groups.** Cloth and body are the groups. There is no group list, no type enum, no
create/assign step buried at the bottom of a long panel — that structure is the other half
of what makes the upstream panel exhausting, and it is not reproduced here in miniature.

The panel does not grow. Upstream's did not start at 216 operators either.

## Phase A — Paper and defaults (this folder)

- [x] Charter, scope, fatigue note
- [x] Licence posture settled and written down
- [x] Input contract written from the actual data, not from imported code
- [x] Confirmed ppf-flash reads Yohsai's published custom properties and imports nothing
- [x] Solver access decided: stock `ppf-cts-server.exe`, own pure-Python client, local only
- [x] Panel specified: Cloth · Body · Frames · Run · Status
- [x] Defaults from [`INPUT.md`](./INPUT.md) §3 collected into one TOML — `defaults.toml`
- [x] `cbor2` wheel pinned in the manifest
- [x] Extension registers and the panel exists: `blender_manifest.toml`, `__init__.py`,
      `panel.py`, `garment.py`, `server.py`, `ops.py`
- [x] Garment read and validated from published Yohsai properties, with the
      marked-mesh fallback — verified against `CLOTHES_001` (4 panels, 6563 verts,
      220 seams, kitsuke r6)
- [x] Cloth, body and frame range detected automatically, so the usual case opens
      pre-filled
- [x] Solver located and its protocol / schema version checked before anything is sent
- [x] Every sentence the extension writes lives in `i18n.py` with a Japanese
      translation, and the status text wraps instead of being cut off — a message the
      user cannot read is the same failure as a panel they cannot face

## Phase B — One press, end to end

The whole product in one drop. Finished garment plus animated body, one press, cloth back.

- [x] Spawn `ppf-cts-server.exe` on an OS-chosen free port, poll its progress file for
      `SERVER_READY`, check `--version` (`server.py`). The local binary reports
      `protocol v0.11, schema v1` and the status round-trip names the GPU (sm_120).
- [x] Wire client: `TCMD` (4-byte header, big-endian `u32` length, `--key value`
      args) and `JSON` (newline-terminated document), replies as one JSON line
      (`client.py`). Handlers are `start · build · resume · data_send ·
      data_receive · upload_atomic · upload_notify · terminate · delete ·
      cancel_build · save_and_quit` (`crates/ppf-cts-server/src/wire/mod.rs`)
- [x] CBOR payloads in the schema envelope `{version: 2, kind, payload}`: one SHELL
      group and one STATIC group (`payload.py`)
- [x] Read the garment: Yohsai custom properties, with the marked-mesh fallback
- [x] Admissibility prep on copies — open stitches, resolve self-intersections, clear the
      body. The verdict is kept and reported, not discarded (`prep.py`).
- [x] Capture the deforming body automatically (`capture.py`)
- [x] Run the solve, with progress — modal, stepped one status round-trip at a time,
      cancellable with Esc, so Blender never freezes (`solve.Session`, `ops.py`)
- [x] Bring the cache back into Blender — PC2 written and bound through a Mesh Cache
      modifier. Verified against known positions: frame 1 lands exactly on the
      prepared garment and the Y-up → Z-up conversion round-trips.
- [x] **The solve runs.** `CLOTHES_001` on the animated `CC_Base_Body`, frames 1–25:
      24 frames in 125 s, `Solver finished`, cloth back in Blender through the cache.
      Getting there needed the stale solver binaries rebuilt — see below.
- [x] A solve that stops partway keeps the frames it did produce and says where it
      stopped and why. Throwing away 20 good frames because the 21st failed is the
      opposite of honest.
- [x] Translate rejection into plain language; keep the solver's exact text reachable

**Exit criterion:** a finished garment produces a drape on a moving body, or an explanation
the user can act on — without the ZOZO panel being opened once.

### The local solver build was mismatched — fixed 2026-07-30

Every scene sent to the local solver dies in the first step, immediately after
`Dataset built successfully` — including a 121-vertex grid with no stitches, no
pins and no collider. A scene that small has nothing left to be wrong with it, so
the fault is not in what ppf-flash sends:

```
invalid argument in crates/ppf-cts-solver/src/cpp/main/mem.hpp at line 44
```

That line is the host→device `cudaMemcpy` inside `malloc_device`. The dates say
why:

| Artifact | Built |
| --- | --- |
| `target/release/ppf-contact-solver.exe` | 2026-07-17 |
| `target/release/ppf-cts-server.exe` | 2026-07-17 |
| `crates/ppf-cts-solver/src/cpp/build/lib/libsimbackend_cuda.dll` | **2026-07-27** |
| Last solve that actually advanced frames (`unnamed` project) | 2026-07-19 |

`HEAD` is `fec156e` (2026-07-26), *"exact Dirichlet fix pins, timing-free wire
payload, and structured stall diagnostics"* — and it changes
`crates/ppf-cts-solver/src/cpp` and `backend.rs`. So the CUDA backend DLL contains
that commit's changes and the Rust binaries do not. A stale executable calling a
newer backend gets its device allocations wrong, which is exactly the symptom and
exactly when it started.

**The fix was `cargo build --release` in `../ppf-contact-solver`, not a change here.**
Rebuilding a stale pair from the same commit is repair, not the fork
[Phase D](#phase-d--slim-solver-build-probably-never) rules out. There is no system Rust on
this machine; the repo carries a portable toolchain under `build-win-native\rust` and
`build-win-native\msvc`, which is what
`.github/workflows/scripts/win/build-ppf-cts-server.ps1` uses. 38 seconds, and the solve ran.

The rebuilt binary reports **protocol v0.13 / schema v2** where the stale one claimed v0.11
/ v1 — so `server.py`'s version check was not ceremony: it is the thing that names this
class of failure in one sentence instead of a segfault. Keep `PROTOCOL_EXPECTED` in step
with the binary.

### Two facts Phase B has to respect

Both were read out of upstream's source, and both are the kind of thing that costs a day
if it is assumed instead.

**Body capture is ours, not the server's.** There is no `capture_static_deformation`
request on the wire — the name appears only in upstream's Blender-side code
(`ui/dynamics/static_deform_ops.py`, `mcp/handlers/object_ops.py`), never in the Rust
crates. Capture means *we* step the frames, sample the depsgraph, and store the per-frame
absolute vertex positions as a PC2 sidecar that the encoder picks up on upload. It runs
modally on a timer so Blender's main thread stays responsive and the user can cancel a long
job. So ppf-flash owns the whole capture, which is good news for the progress requirement:
the numbers are ours to report.

**The solver's world is Y-up; Blender's is Z-up.** Upstream converts on the way out
(`core/transform.py::zup_to_yup`) for both meshes and captured deformation. A garment that
simulates lying on its face is this conversion, and nothing else.

### The output is in solver vertex order, not yours

The build reorders vertices for colouring and matrix blocking, so `vert_N.bin` is
in *solver* order. Each session writes `session/map.pickle` — a CBOR envelope
(`{version, kind: "VertexMap", payload}`) holding, per object uuid, the solver
index of each of that object's vertices. The garment's own positions are
`frame[map[uuid]]`.

Reading the leading rows instead — the garment *is* the first group, so the rows
are in the right *range* — returns correct positions attached to the wrong
vertices. It does not look like an indexing bug: it looks like a garment shredded
into needles, and the first instinct is to blame the material parameters. What
gives it away in one number is the mean edge length: 129 mm against a rest mesh of
10.6 mm, on the *start* frame, where `vert_0` must equal the prepared mesh
exactly. That equality is the cheapest possible check and it is worth making every
time the reader changes.

### Frames: two right answers to two different questions

A range of 1–25 means **25 frames to show** and **24 steps to compute**, and every place
that touches frames has to know which one it wants:

| Thing | Value for 1–25 |
| --- | --- |
| Param `frames` (steps the solver runs) | `count - 1` = 24 |
| Body capture rows | 25 — row 0 *is* the start frame |
| Output files | `vert_0` … `vert_24` = 25 |
| Cache samples written | 25, starting at the start frame |

`vert_0` is the pose at simulated time zero, and solver frame *n* plays on Blender frame
*n + start*. It is easy to drop, because upstream excludes it from its *progress count*
(`effect_runner.py`: "vert_0.bin is the rest pose and is excluded from the count") — and
dropping it slides the whole animation one frame early and loses the handed-over pose. This
project did exactly that on its first working run.

A related trap lives one repo over: `../ppf-frame-range-fix` patches upstream's capture,
which derived its range from the driving action's last keyframe and baked hundreds of frames
the solve never consumed. ppf-flash captures the panel's range and nothing else, so that
failure cannot occur here — but the underlying lesson is the same: the capture range and the
solve range are the same range, and anything that computes one of them separately will
eventually disagree.

## Landmines: everything that was silent when wrong

Every entry below was hit for real while building this, and not one of them announced
itself. They are collected here because the symptom never resembles the cause: each cost a
day of looking in the wrong place, and each is one line to check once you know.

| What you see | What it actually is | Cheapest check |
| --- | --- | --- |
| **Every** scene dies in its first step, right after `Dataset built successfully` — including a 121-vertex grid with no stitches, pins or collider. Access violation, or `invalid argument … mem.hpp:44` | The solver executable is older than `libsimbackend_cuda.dll`. They are built by separate steps and drift apart across any commit that touches the CUDA backend | Compare their file dates. ppf-flash's preflight prints both in Details ([detail](#the-local-solver-build-was-mismatched--fixed-2026-07-30)) |
| The solve dies at the first step on a *good* build, with nothing in any log | A SHELL was sent without `uv`. The default cloth model is **anisotropic** and reads warp and weft from the UV layout, so no UVs means a rest shape of zero-area triangles | `session/bin/uv.bin` is all zeros, and `param_summary.txt` says `model: (baraffwitkin: …)`. Send the pattern coordinates as UVs, or ask for `arap` |
| The garment comes back shredded into needles. It looks like a material-parameter problem | Output is in **solver** vertex order. The build reorders vertices, so the right positions land on the wrong vertices | Mean edge length on the *start* frame: 129 mm against a 10.6 mm rest mesh. `vert_0` must equal the prepared mesh **exactly** ([detail](#the-output-is-in-solver-vertex-order-not-yours)) |
| The animation is one frame early and the pose you handed over never appears | `vert_0.bin` was skipped. It is not a simulated step, but it *is* the start frame | 25 frames to show, 24 steps to compute ([detail](#frames-two-right-answers-to-two-different-questions)) |
| Blender freezes for minutes and no solver process ever starts | Prep is unfolding something it should not: the body posed on a frame the garment was never fitted to, or a *body merged in as a garment panel* | Prep uses the pose on the start frame; the body and hand-off objects are excluded from the garment; unfolding is bounded in seconds as well as passes |
| Picking the `*_ZOZO` collection as Cloth produces a garment with 231k vertices | That is the hand-off copy: welded cloth with a body copied in beside it | Refused by name now, pointing at the collection it was made from |
| A *successful* upload raises a parse error | `upload_atomic` replies with the literal bytes `OK\n`. Most other handlers reply with JSON | Accept a bare word as a reply |
| The solver stops mid-build with high CPU and no diagnosis | Its stdout was a pipe nobody was reading. The buffer fills and blocks the writer — and reading a live pipe to "see what it said" blocks the reader until the process exits | Log to a file, never to an unread pipe |
| The build fails naming a missing Python package | The solver spawns `frontend/build_worker.py`, which needs an interpreter with the upstream frontend stack (numpy, scipy, pythreejs) | `PPF_CTS_BUILD_PYTHON`, found automatically rather than configured |
| The garment simulates lying on its face | Solver space is Y-up, Blender is Z-up | `(x, y, z) → (x, z, -y)` on the way out, `(x, -z, y)` on the way back |

Two of these are worth stating as rules rather than entries. **Prefer a check that cannot be
argued with**: `vert_0` equalling the prepared mesh, or an edge length against the rest
mesh, settles in one number what a screenshot cannot. And **a bound on passes is not a bound
on time** — anything iterative that runs on the main thread needs a clock as well as a
counter.

## Phase C — Make it unremarkable

- [ ] Solver process starts on demand; the user never manages it
- [ ] Units / axis / scale checked automatically, reported in the user's terms
- [ ] Failure modes documented in plain language (scale, normals, self-intersection,
      capture timeout)
- [ ] Works from a plain body + cloth pair with no Yohsai involvement

## Phase D — Slim solver build: probably never

Licence-free for a personal tool ([`LICENSING.md`](./LICENSING.md) §2), so this was always
allowed. It is still a bad trade, for three reasons that have only got stronger:

> **It would not speed up the solve.** Cutting SOLID / ROD / PDRD / SAND removes dispatch
> branches, not per-step work. What shrinks is binary size, build time and startup. Real
> solve time lives in contact culling, iteration counts, frame count and the size of the
> captured body sequence.
>
> **The shipped binary already works on this GPU** — sm_120, locally, today. Rebuilding
> risks breaking a working CUDA build in exchange for a saving that is not solve time.
>
> **The stock binary costs nothing to keep.** It is spawned, not configured. Its surface to
> ppf-flash is four CLI flags and a socket.

If performance ever needs work:

- [ ] **Measure first.** Where does the time actually go — body capture, transfer, or solve?
- [ ] Attack what the measurement points at. It will not be object types.
- [ ] Revisit forking only if a measurement, not an intuition, asks for it

## Non-roadmap

- Becoming part of Yohsai
- Reimplementing garment construction or sewing
- Fixing Yohsai's self-intersection resolver from this side
- Remote, Docker, or cloud backends
- Any vendor name in the repository name, extension id, or UI
