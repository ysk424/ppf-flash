# Scope matrix

## v0 — must support

| Feature | Notes |
| --- | --- |
| SHELL cloth meshes | Tri mesh, mm-scale rest, stretch bounds |
| STATIC body / mannequin | Fixed or armature-captured deformation later |
| Gravity + short settle | Default duration, not a film length |
| Optional pin groups | Named VG or selection → pin |
| Local Windows + NVIDIA | Same class of machines as Yohsai-RTX |
| Result cache | PC2 / mesh sequence / simple bake back |

## v0 — explicitly out

| Feature | Why out |
| --- | --- |
| SOLID FEM | Setup + tet pipeline; not dress-up default |
| ROD / hair / rope | Separate product moment |
| PDRD rigid stacks | Domino demos, not kitsuke |
| SAND | Unrelated |
| Invisible collider zoo | Body mesh is the collider |
| Full material calibration UI | Ship one preset; advanced later |
| Cloud / vast.ai primary path | Optional later |
| MCP surface for every tool | Optional later |

## v1 — consider

- Armature-driven STATIC capture (PPF already has patterns for this)  
- Multiple cloth shells (layers) with same defaults  
- Import of a few calibrated fabric presets  
- “Open in full PPF” escape hatch with exported scene package  

## Encoding rule of thumb

If a parameter is not needed for:

1. mark body  
2. mark cloth  
3. run  

…it does not appear on the main panel.
