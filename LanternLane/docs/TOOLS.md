# Lantern Lane — Tools, Models, Skills & Environment Inventory

Recorded during Episode 01 (`iftar_cart` — ইফতারের বাক্সটা হাঁটছে কেন?) production on macOS Apple Silicon (M4).

## System & Core Binaries

| Tool | Version | Path / Source | Licence | Purpose |
|---|---|---|---|---|
| Hardware / OS | Apple M4 (arm64, 8-core GPU, 16 GB RAM), macOS 27.2.1 (26B131) | Host machine | Apple macOS | Local offline animation, TTS, and encoding |
| Blender | 4.3.2 (macOS arm64, Metal + OpenMP + OIDN) | `LanternLane/.tools/Blender.app` (downloaded from `https://download.blender.org/release/Blender4.3/blender-4.3.2-macos-arm64.dmg`) | GNU GPL v3 | 3D scene construction, animation, EEVEE Next & Cycles Metal rendering |
| FFmpeg / ffprobe | 9.1 (Homebrew arm64, `libx264`, `aac`, `ebur128`, `loudnorm`) | `/opt/homebrew/bin/ffmpeg`, `/opt/homebrew/bin/ffprobe` | GNU GPL v3 | Video encoding, audio loudness normalization (`-16 LUFS`), media verification |
| Python (system) | 3.9.6 | `/usr/bin/python3` | PSF | Legacy `lantern.py` compatibility (`hello`, `wallet`) |
| Python (isolated `.venv`) | 3.11.18 (Homebrew) | `LanternLane/.venv/bin/python` | PSF | Isolated environment for TTS, CoreText Bangla rendering, continuity QA, and audio mixing |

## Isolated Python Packages (`LanternLane/.venv`)

| Package | Version | Licence | Purpose |
|---|---|---|---|
| `onnxruntime` | 1.32.0 | MIT | Local CPU inference for Bangla TTS ONNX graphs |
| `piper-tts` | 1.9.2 | MIT | Local multi-speaker `bn_BD` VITS ONNX inference |
| `numpy` | 2.4.6 | BSD-3-Clause | Procedural Foley synthesis, lip-sync envelope analysis, image compositing |
| `scipy` | 1.17.1 | BSD-3-Clause | Audio resampling (22.05 kHz -> 24 kHz), EQ/filtering for Foley & voice polish |
| `pillow` | 13.0.0 | MIT-CMU | Contact sheets, subtitle compositing, title cards, thumbnail, portrait reframing |
| `pyobjc-framework-CoreText` / `Quartz` / `Cocoa` | 13.1 | MIT | Native macOS CoreText Bangla shaping (accurate conjuncts & vowel marks) |
| `huggingface_hub` | 2.8.0 | Apache-2.0 | Reproducible download of open-licence TTS model checkpoints |

## Local Commercially Permitted Bangla TTS Models

| Model | Source | Licence & Attribution | Cast Role(s) |
|---|---|---|---|
| `sulabhkatiyar/indic-tiny-tts-bengali` (ONNX, 24 kHz) | `https://huggingface.co/sulabhkatiyar/indic-tiny-tts-bengali` -> `LanternLane/.tools/models/indic-tiny-tts-bengali` | Weights: **CC-BY-4.0** (trained on AI4Bharat Rasa, CC-BY-4.0; Varadhan et al., INTERSPEECH 2024). Vocos vocoder & code: **MIT**. | **Noor** (`female` / `bn_F`, `speed=1.00`), **Dadu** (`male` / `bn_M`, `speed=0.88`) |
| `rhasspy/piper-voices` — `bn/bn_BD/google/medium` (22.05 kHz, 16 `bn_BD` speakers) | `https://huggingface.co/rhasspy/piper-voices` -> `LanternLane/.tools/models/piper-bn-bd` | Dataset: OpenSLR 37 (**CC-BY-SA-4.0**) + CMU Indic (**CMU License**). Runtime: **MIT**. | **Ryan** (`speaker_id=11`, youthful Bangladeshi Bangla male voice, resampled to 24 kHz; pace varies from brisk `length_scale=0.90` to measured `1.04` during honest admission) |
| Original Procedural Foley & Cat Sound Engine | `LanternLane/.agents/skills/lantern-bangla-voice/scripts/voice_pipeline.py` | Original project material | **Milo** (chirps, purr, questioning trill, tiny meow, yawn) + wheel squeak, wooden gate knocks, bell jingle, paper flutter, wind gusts, ambience, optional light score |

## Typography

| Font | Location | Purpose |
|---|---|---|
| `Kohinoor Bangla` (Bold / Semibold / Regular) | `/System/Library/Fonts/KohinoorBangla.ttc` (macOS built-in) | Bangla captions (`Review_BN.mp4`), title/intertitle/end cards, contact sheets, and `বাক্সটা হাঁটে?` thumbnail text via CoreText shaping |

## Project-Local Antigravity Skills (`LanternLane/.agents/skills/`)

- `lantern-blender` — 3D cast/prop/set generation, staging, frame tests, engine selection, recoverable multi-sequence rendering and assembly.
- `lantern-bangla-voice` — UTF-8 script extraction, cast auditions, local TTS synthesis or take import, retiming, multi-shape lip-sync, broadcast stem mixing (`-16 LUFS`), and verified Bangla/English SRT export.
- `lantern-continuity` — Per-shot object-state sheet validation (wheel/chock/sail/hamper/food/Milo invariants), storyboard contact sheet generation, and final `ffprobe`/audio-activity QA.
