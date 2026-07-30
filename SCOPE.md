# Scope matrix

## v0 — must support

| Feature | Notes |
| --- | --- |
| Independent extension | Own repo, own manifest, own panel. Imports no Yohsai code. |
| Finished garment as input | Yohsai's panels via published custom properties, or any marked mesh |
| **Animated, armature-driven collider** | Deforming STATIC with automatic per-frame capture — the normal case, not an option |
| Silent admissibility prep | Open stitches, resolve self-intersections, push vertices out of the body — done for the user, on copies |
| Four controls and Run | Cloth · Body · Start frame · End frame. Frames default to the scene range. Nothing else on the panel. |
| Stock solver, spawned | `ppf-cts-server.exe` as shipped: spawn, wait for `SERVER_READY`, talk. Never configured by the user. |
| Own wire client | TCP + 4-byte header + JSON line + CBOR, pure Python, `cbor2` bundled as a wheel |
| Honest progress | Capture and solve both report; silence reads as a hang |
| Plain-language failure | Rejection translated once, exact solver text one click away |
| Local Windows x64 + NVIDIA | Against the Blender 5.2 build in `../build_windows_Release_x64_vc17_Release` |
| Result cache | Cloth animation back in Blender |

## v0 — explicitly out

| Feature | Why out |
| --- | --- |
| SOLID / ROD / PDRD / SAND | Not in the UI, not in the enum, not in the code path |
| Remote, Docker, cloud backends | Local GPU only. The connection ceremony is the problem, not a feature — and there is no budget for a remote one. |
| Connection profiles | There is one backend; a profile is a choice with one answer |
| Dependency installer buttons | Dependencies ship as wheels in the manifest, or the tool says what is missing |
| **Group creation** | Cloth and body *are* the groups. No group list, no type enum, no assign step at the bottom of a long panel. |
| Driving the upstream Blender add-on | ppf-flash talks to the server itself; the add-on is not a dependency |
| Forking or rebuilding the solver | The shipped binary already works here on sm_120. See [`ROADMAP.md`](./ROADMAP.md) Phase D. |
| Invisible colliders | The body mesh is the collider |
| Full material calibration UI | One cloth preset, one collider preset |
| Manifold / duplicate-face validation | The garment is not welded; these reject valid input |
| Silently editing the user's meshes | Work on copies and say what was done |
| Being part of Yohsai | Separate extension. Not negotiable. |
| Importing Yohsai code | Read published data instead |
| Reimplementing sewing | Garment construction is upstream's job |

## v1 — consider

- Multiple garment shells (layers) sharing the same defaults
- A few calibrated upstream fabric presets, imported not authored
- "Open in full PPF" escape hatch for a final quality pass

## Rules of thumb

**Panel rule.** If a parameter is not needed to mark cloth, mark body, and run, it does not
appear on the main panel.

**Fixed-answer rule.** If a control's answer is the same every single time, it is not
configuration — it is an obstacle. Remove it, do not default it.

**Numbers rule.** Every value ppf-flash needs already exists in a pipeline that works
([`INPUT.md`](./INPUT.md) §3). Inherit them. A number that lives in two places will
eventually disagree with itself about the same garment.
