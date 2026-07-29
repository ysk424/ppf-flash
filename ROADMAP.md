# Roadmap

## Phase A — Paper and defaults (this folder)

- [x] Charter, NOTICE, fatigue note, scope  
- [ ] Pick facade vs slim-binary for first code drop  
- [ ] Default fabric + STATIC numbers written as a single TOML/JSON  
- [ ] Blender panel sketch (Mark Body / Mark Cloth / Run / Status)

## Phase B — Facade on full server

- [ ] Thin add-on (or Yohsai/Seizu operator) that only emits SHELL + STATIC  
- [ ] Auto group creation; hide type enum on happy path  
- [ ] One-click local server start (reuse build-win-native or system install)  
- [ ] End-to-end: body + cloth → cache without manual group editing  

**Exit criterion:** a tired user can still finish one drape.

## Phase C — Product glue

- [ ] Seizu / Housei “Send to ppf-light”  
- [ ] Units / axis / scale checklist automated  
- [ ] Document failure modes in plain language (scale, normals, non-manifold)

## Phase D — Optional true slim

- [ ] Feature-flag unused object types in encoder / UI  
- [ ] Evaluate solver binary size and startup if types are compiled out  
- [ ] Only if facade UX is already good

## Non-roadmap

- Replacing interactive Kitsuke  
- Shipping CC character assets  
- Public branding with “ZOZO” in the repo name  
