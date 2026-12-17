---
name: lantern-continuity
description: >-
  Track and audit Lantern Lane episode continuity across all scenes and shots: character costumes,
  lighting progression, prop positions, wheel/chock/sail physics, food item counts and transfers,
  Milo food-safety invariants, contact sheet generation, and final MP4 ffprobe/audio verification.
---

# Lantern Lane — Continuity & Quality Assurance Skill

Use this skill whenever designing shot lists, checking prop and food transfers, reviewing rendered frames, generating storyboard contact sheets, or validating final video deliverables.

## Triggers
- Maintaining the per-shot object-state sheet (`continuity_manifest.json`).
- Checking physical invariants (cart chocked vs rolling, blue wheel mark visible only when intended, sail folded/unfolded, hamper skirt/lid/ribbon states).
- Auditing food counts and transfers (2 neat date pithas + 1 lopsided Ryan pitha -> 3rd pitha enters hamper only in Scene 7; separate blue bowl with 2 star pithas arrives in Scene 8; Milo never enters hamper or touches food).
- Generating visual contact sheets with readable labels and checking phone-size framing.
- Running final `ffprobe` + audio activity + tail-20s validation on exported MP4s.

## Workflow
1. Validate object-state continuity rules across all scenes:
   ```sh
   .venv/bin/python .agents/skills/lantern-continuity/scripts/verify_continuity.py --mode manifest
   ```
2. Generate visual storyboard / shot contact sheets after rendering test stills or review cuts:
   ```sh
   .venv/bin/python .agents/skills/lantern-continuity/scripts/verify_continuity.py --mode contacts
   ```
3. Validate final MP4 exports (`Episode_BN_1080p.mp4`, `Review_BN.mp4`, teaser, SRTs, final 20 seconds, voice activity per cue):
   ```sh
   .venv/bin/python .agents/skills/lantern-continuity/scripts/verify_continuity.py --mode final
   ```

## Verification
```sh
.venv/bin/python .agents/skills/lantern-continuity/scripts/verify_continuity.py --mode all
```
Outputs a pass/fail continuity report, updates `output/iftar_cart/continuity_report.md`, and fails non-zero if any required deliverable, cue region, or physical invariant breaks.
