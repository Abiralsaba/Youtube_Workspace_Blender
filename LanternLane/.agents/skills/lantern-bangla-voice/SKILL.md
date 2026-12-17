---
name: lantern-bangla-voice
description: >-
  Manage Bangladeshi Bangla voice production for Lantern Lane: extract UTF-8 dialogue cues,
  maintain stable cue IDs and voice casting, run pronunciation auditions, synthesize or import
  24 kHz mono PCM WAV takes, retime shots to real performance durations, drive multi-shape
  mouth animation, mix broadcast-level stems, and export verified Bangla/English SRT captions.
---

# Lantern Lane — Bangla Voice, Lip-Sync & Mix Skill

Use this skill whenever preparing dialogue scripts, casting or auditioning Bangla voices, generating or importing recordings, updating `record.html`, generating lip-sync tracks, mixing audio stems, or creating Bangla/English subtitles.

## Triggers
- Extracting dialogue from a screenplay into a UTF-8 cue manifest (`s01_001`, ...).
- Auditioning local commercially permitted Bangla TTS engines or importing recorded human takes.
- Retiming scene JSONs to match actual recorded WAV durations without clipping words.
- Computing mouth-shape / viseme animation (including bilabial closures for প, ব, ম).
- Mixing separate Dialogue, Effects, Ambience, and optional Score stems near -16 LUFS (<= -1 dBTP).
- Exporting synchronized `bn.srt` and `en.srt` and verifying Bengali text shaping.

## Rules
- Speak ONLY dialogue after the speaker separator (`—`). Never speak scene headers, square brackets, character labels, or English notes.
- Audition pronunciation of: `রায়ান, নূর, মিলো, আমানত, ইফতার, বিসমিল্লাহ, আলহামদুলিল্লাহ, আসসালামু আলাইকুম`.
- Never clone real people or real children; never send audio to unapproved or unconfigured paid services.
- Keep original takes untouched; convert working WAVs to **mono 24 kHz 16-bit PCM WAV** (`001.wav`, `002.wav`, ...) mapped via `voice_manifest.json`.
- Milo is nonverbal sound design only (chirps, purrs, questioning trills, sleepy yawn — never spoken "meow").
- Keep sacred words (`বিসমিল্লাহ`, `আলহামদুলিল্লাহ`, `আসসালামু আলাইকুম`) free of comic SFX.

## Workflow
1. Generate script, manifest & run voice auditions:
   ```sh
   .venv/bin/python .agents/skills/lantern-bangla-voice/scripts/voice_pipeline.py audition
   ```
2. Synthesize or import takes, measure real durations, and build retimed scene cues + lip-sync data:
   ```sh
   .venv/bin/python .agents/skills/lantern-bangla-voice/scripts/voice_pipeline.py synthesize
   .venv/bin/python .agents/skills/lantern-bangla-voice/scripts/voice_pipeline.py import --dir /path/to/takes
   ```
3. Build audio stems (`Dialogue.wav`, `Effects.wav`, `Ambience.wav`, optional `Score_Optional.wav`, `Mix.wav`) and SRTs:
   ```sh
   .venv/bin/python .agents/skills/lantern-bangla-voice/scripts/voice_pipeline.py mix
   ```

## Verification
```sh
.venv/bin/python .agents/skills/lantern-bangla-voice/scripts/verify_voices.py --episode iftar_cart
```
Validates UTF-8 script parity, 24 kHz mono 16-bit PCM format, zero missing/silent/clipped cues, non-overlapping timings, and FFmpeg EBU R128 loudness (`-16 LUFS` target, true peak `<= -1 dBTP`).
