# Lantern Lane — Short Mac Production & Resume Guide (`iftar_cart`)

## Quick Overview
Everything runs 100% locally on Apple Silicon Mac using the project-local **Blender 4.3.2** (`.tools/Blender.app`), isolated Python 3.11 environment (`.venv/`), and Homebrew **FFmpeg 9.1**. Existing `hello` and `wallet` examples remain untouched and working.

## 1. Scrub Editable `.blend` Files with Synced Audio
- Open any scene file in `output/iftar_cart/blend/iftar_cart_01.blend` .. `iftar_cart_09.blend` (or `output/iftar_cart_01/Episode.blend`).
- Each scene has synced Bangla dialogue + Foley loaded on VSE Channel 1 (`//Mix.wav`), local frame 1 = 0.00s, and timeline camera markers.
- Press **Space** in Camera View (`Numpad 0`) with Material Preview (`Z -> Material Preview`) to scrub the performance.
- For manual edits, choose **File -> Save As -> `Manual.blend`** inside `output/iftar_cart_0X/` so automatic rebuilds never overwrite your custom tweaks.

## 2. Replace Any Bangla Voice Take (Human Recording)
```sh
cd "/Users/abiralsaba/Documents/YouTube Workspace/LanternLane"
python3 -m http.server 8765 --bind 127.0.0.1
```
Open `http://127.0.0.1:8765/record.html`, click **Load Episode 01 (iftar_cart)**, audition or retake any line, save into `voices/iftar_cart/`, or batch-import a folder of WAV/M4A takes (keeping originals untouched):
```sh
.venv/bin/python .agents/skills/lantern-bangla-voice/scripts/voice_pipeline.py import --dir /path/to/recorded_takes
.venv/bin/python .agents/skills/lantern-bangla-voice/scripts/voice_pipeline.py mix
.venv/bin/python .agents/skills/lantern-blender/scripts/generate_iftar_cart_scenes.py
```

## 3. Rebuild, Render & Resume (Single Command)
Completed PNG frames are skipped automatically if source files have not changed:
```sh
cd "/Users/abiralsaba/Documents/YouTube Workspace/LanternLane"
.venv/bin/python .agents/skills/lantern-blender/scripts/render_episode.py iftar_cart --mode build --workers 3
.venv/bin/python .agents/skills/lantern-blender/scripts/render_episode.py iftar_cart --mode master --workers 2 --spp 8
```
To re-render a single scene after an edit (without re-rendering the other 8 scenes):
```sh
export BLENDER="$PWD/.tools/Blender.app/Contents/MacOS/Blender"
python3 lantern.py build iftar_cart_04
.venv/bin/python .agents/skills/lantern-blender/scripts/render_episode.py iftar_cart --mode master --workers 2 --spp 8
```

## 4. Verify Everything (Skills QA Commands)
```sh
.venv/bin/python .agents/skills/lantern-blender/scripts/verify_blender.py --episode iftar_cart
.venv/bin/python .agents/skills/lantern-bangla-voice/scripts/verify_voices.py --episode iftar_cart
.venv/bin/python .agents/skills/lantern-continuity/scripts/verify_continuity.py --episode iftar_cart --mode all
```
