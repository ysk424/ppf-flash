# Licensing posture

**ppf-flash is MIT.** Short file, short reasoning, and one thing that has to stay true.

This is an engineering note, not legal advice.

---

## 1. Why MIT is available here

| Question | Answer |
| --- | --- |
| Is a Blender add-on required to be GPL? | It has to be **GPL-compatible**. MIT is, one-way — a permissive licence combines into a GPL work, so distributing an MIT add-on is fine and common. |
| Does this repo contain solver code? | No. `ppf-cts-server.exe` is **spawned**, never vendored. Apache-2.0 obligations attach to distributing their code; we distribute none of it. |
| Does it import Yohsai? | No. It reads Yohsai's published custom properties, and reading data creates no licence relationship. |
| Anything bundled? | One `cbor2` wheel (MIT), unmodified, credited in [`NOTICE`](./NOTICE). |

Every source file carries `# SPDX-License-Identifier: MIT`, and the manifest says
`license = ["SPDX:MIT"]`. Those three places agree; keep it that way.

> Earlier drafts of this repo were GPL-3.0-or-later, on the reasoning that matching Yohsai
> would let the two exchange code freely. That reasoning was about convenience, not
> obligation. Retracted.

---

## 2. The one thing that has to stay true

[`prep.py`](./prep.py) reimplements the admissibility work — opening stitches, layering the
sewn clusters, welding pinch points, unfolding self-intersections — **following the
algorithm in Yohsai's `zozo_handoff.py`**, which is GPL-3.0-or-later. It is a reimplementation
with the same numbers, not a copy, and the numbers themselves are facts about what the
solver accepts rather than anyone's expression.

Releasing that as MIT is the author's to decide **because the author of ppf-flash is the
author of Yohsai**. If Yohsai ever acquires another copyright holder, or if code is copied
in from it verbatim, that is the moment this stops being a one-person decision: copied code
keeps its own header and copyright line, and a GPL file in an MIT tree makes the tree GPL.

Rewriting a header does not change what a file is.

---

## 3. The upstream solver

| | |
| --- | --- |
| Project | PPF Contact Solver |
| Upstream | <https://github.com/st-tech/ppf-contact-solver> |
| Licence | Apache License, Version 2.0 |
| Copyright | 2025 Ryoichi Ando (ZOZO, Inc.) |
| Relationship | Installed separately; ppf-flash spawns the shipped binary and talks to its socket |

Recorded in [`NOTICE`](./NOTICE) because it is accurate. Apache-2.0 §6 grants no trademark
rights, and a code licence is not a naming licence: **no vendor name in the repository name,
the extension `id`, or any panel label.** Factual reference is fine —

> "Drives the PPF Contact Solver by ZOZO, Inc. (Apache-2.0). Not affiliated with, sponsored
> by, or endorsed by ZOZO, Inc."

— and that is exactly how it is worded in the README.

On our own name: `ppf-` is descriptive of the solver family this targets, `flash` is the
ordinary fast-tier product word. Don't invent an expansion for "PPF" in the docs — upstream
never spells it out, and a confident wrong gloss is worse than none.

---

## 4. Assets

Apache-2.0 covers upstream's **code**, not their teaser images, gallery videos, or papers.
Link, don't mirror. Character Creator meshes and other licensed character assets stay out of
this tree — including out of screenshots committed to it.

---

## 5. Checklist, now that this is public

- [x] `LICENSE` is MIT, with a copyright line
- [x] `license = ["SPDX:MIT"]` in `blender_manifest.toml`
- [x] `SPDX-License-Identifier: MIT` on every `.py`
- [x] `NOTICE` credits the bundled `cbor2` wheel and the solver this drives
- [x] No vendor name in the repo name, extension id, or UI; disclaimer in the README
- [x] No solver source vendored, no upstream media mirrored, no character assets
- [ ] If Yohsai code is ever copied in verbatim: it keeps its GPL header, and §2 applies
