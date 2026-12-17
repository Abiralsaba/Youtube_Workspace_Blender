---
name: lantern-blender
description: >-
  Construct and upgrade the Lantern Lane 3D cast, props, and village courtyard in Blender;
  stage performances, constrain props, manage shot cameras, render test stills, and run
  recoverable multi-sequence renders and master assembly on Apple Silicon or CPU.
---

# Lantern Lane — Blender 3D Production Skill

Use this skill whenever building, upgrading, staging, lighting, testing, or rendering Lantern Lane 3D scenes and episodes (`hello`, `wallet`, `iftar_cart`, or future episodes).

## Triggers
- Upgrading character faces, rigs, acting gestures, Milo behaviors, props, or courtyard sets.
- Staging cameras, lighting progression, or prop constraints across scenes.
- Testing single stills, benchmarking render engines (EEVEE Next vs Cycles Metal), rendering recoverable image sequences, or resuming interrupted renders.

## Workflow
1. **Verify Blender & regression checks** before editing shared modules:
   ```sh
   python3 .agents/skills/lantern-blender/scripts/verify_blender.py
   ```
2. **Preserve existing episodes**: keep `episodes/hello.json` and `episodes/wallet.json` valid and buildable. Place new episode geometry, props, and enhanced facial/acting controls in versioned studio modules (`studio/world_v2.py`, `studio/build_v2.py`, `studio/render.py`) rather than breaking legacy `world.py` / `build.py` signatures.
3. **Scene-by-scene production**: split multi-minute episodes into independently rebuildable sequence JSONs (`episodes/iftar_cart_01.json` .. `episodes/iftar_cart_09.json`) plus a master manifest (`episodes/iftar_cart_master.json`), each with local time `0` and camera markers.
4. **Test before long renders**:
   - Render before/after facial and acting test stills.
   - Render at least one keyframe per shot (plus before/after key prop transfers) and build a storyboard contact sheet.
   - Verify engine quality and frame time on Apple Silicon (`BLENDER_EEVEE_NEXT` vs `CYCLES` Metal) before committing to full sequence renders.
5. **Render & resume**:
   ```sh
   .venv/bin/python .agents/skills/lantern-blender/scripts/render_episode.py iftar_cart --mode review
   .venv/bin/python .agents/skills/lantern-blender/scripts/render_episode.py iftar_cart --mode master
   ```
   Completed PNG frames are skipped automatically if the sequence fingerprint is unchanged.

## Verification
```sh
python3 .agents/skills/lantern-blender/scripts/verify_blender.py --episode iftar_cart
```
Confirms Blender binary & version, Metal/EEVEE Next availability, `hello` & `wallet` regression checks, and valid sequence JSONs for the target episode.
