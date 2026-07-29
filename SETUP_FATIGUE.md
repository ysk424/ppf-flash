# Setup fatigue (why ppf-light exists)

## The full-PPF session shape

A typical first contact with the full Blender add-on looks like:

```
install / start server / pick profile
  → create object groups
  → set each group type (SHELL, SOLID, ROD, PDRD, STATIC, SAND, …)
  → assign objects into groups
  → open material UI and pick or invent fabrics
  → pins, stitches, invisible colliders, scene profiles
  → transfer geometry
  → wait for GPU
  → discover one wrong type or unit scale
  → start over
```

None of that is “wrong” for a general contact engine.  
It is **wrong as the default path** for:

- pattern-based clothing (Yohsai → Seizu)  
- one body + one or few garment meshes  
- “does this drape / collide sensibly?” questions  

By the time transfer succeeds, attention budget is often gone.  
Simulation quality never gets a fair trial.

## What actually burns time

| Step | Cost | Need for dress-up? |
| --- | --- | --- |
| Group typology | High cognitive load | Only two roles matter |
| Material matrix | High | One good default first |
| Server / Docker / remote | High on day one | Local GPU is enough to start |
| Pins / stitches | Medium | Optional after first drape |
| SOLID / ROD / SAND knobs | High | No for v0 |

## Design implication

**Collapse the graph to two stamps and one run button.**

```
[Body] ──Mark Body──► STATIC + default
[Cloth] ─Mark Cloth─► SHELL  + default
         [Run]  ──►  transfer + simulate + cache
```

Advanced panels may expand to full PPF power later.  
They must not block the first green checkmark.

## Relation to Yohsai Kitsuke

| Tool | Job |
| --- | --- |
| Yohsai / Seizu Kitsuke | Interactive place + sew + short gravity clicks |
| ppf-light | Offline, penetration-aware settle / quality pass |
| Full PPF | Final / research / multi-type scenes |

ppf-light must not require re-doing sewing as “groups and materials.”  
It should **accept** meshes that sewing already produced.
