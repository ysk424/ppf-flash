# The panel problem

## Where people actually stop

Not at installation. Not at the solve. Here:

> The garment is finished. It fits, the panels are sewn, the drape has settled.
> You think *"good — now let's simulate it."*
> You open the ZOZO Contact Solver panel.
> The will to continue is gone before you have read half of it.

The energy is spent at the worst possible moment — **after** all the creative work, when
the remaining task felt like pressing a button. Nothing has moved yet, and the session is
already over.

## Measured, not guessed

Counted from `../ppf-contact-solver/blender_addon`:

| | |
| --- | --- |
| Registered operators | **216** |
| Properties in `ui/state.py` alone | **103** |
| Material presets to choose between | 11 |

Buttons the panel offers on the way to `Run`:

```
Connect · Cancel · Disconnect · Abort
Open Profile · Save Profile · Reload Profile · Clear Profile
Start Server on Remote · Stop Server on Remote · Start MCP Server
Install cbor2 · Install Paramiko · Install Docker-Py
Git Pull · Git Pull (Local) · Compile · Build
Remove Isolated Vertices · Transfer · Run · Resume
Update Params on Remote · Export · Open URL · Delete
```

Plus the object-group layer: create groups, choose a type per group from SHELL / SOLID /
ROD / PDRD / STATIC / SAND, assign objects, pick materials, wire pins and stitches and
invisible colliders and scene profiles.

**None of this is wrong.** It is a general research engine covering five object families
across local, remote, Docker and cloud backends, and every control earns its place there.
It is only wrong *as the screen a person sees after finishing a dress.*

## The actual requirement

For this pipeline the answer set is fixed before the panel opens:

- The type is always SHELL for the garment and STATIC for the body. Always. Two values.
- The backend is always the local GPU. There is no remote, no Docker, no cloud, no profile.
- The dependencies are either installed or the tool says so. They are not a user decision.
- The material is one cloth preset and one collider preset.
- The numbers are already known — they exist in a pipeline that works today.

Every control on that panel whose answer is fixed is not configuration. It is an obstacle
wearing configuration's clothes.

## Design implication

**One panel. Ideally one button.**

```
[Cloth] [Body]  →  [Run]  →  progress  →  cache
```

Two stamps only if the roles genuinely cannot be inferred. Everything else — capture the
deforming body, open the stitches, resolve self-intersections, start the solver, transfer,
run, fetch — happens without being mentioned.

An advanced panel may appear later. It must never stand between a finished garment and the
first result.

## Fatigue is not only the panel

Two more places a session dies, both of which ppf-flash owns:

- **Silence during the run.** A GPU solve with no progress reads as a hang, and a hang
  reads as "this tool is broken". Body capture makes this worse: it can take minutes before
  the cloth solve even starts.
- **A rejection you cannot act on.** The garment may still self-intersect
  ([`INPUT.md`](./INPUT.md) §5), and the solver's refusal is the first the user hears of it.
  A message naming what to change is worth more than a faster solve.

## Division of labour

| Tool | Job |
| --- | --- |
| Yohsai | Pattern → panels → placement → sewing → finished garment |
| **ppf-flash** | **Finished garment + animated body → simulated cloth. One button.** |
| Full PPF | Research, multi-type scenes, remote and cloud, final quality passes |

ppf-flash never re-asks for what garment construction already answered.
