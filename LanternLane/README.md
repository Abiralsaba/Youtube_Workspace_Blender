# Lantern Lane • Operator handbook

The standalone .blend and GLB models open without the authoring scripts. Rebuilds use Python 3.10+, Blender and FFmpeg with H.264, AAC and mov_text. The tested Blender version is **4.3.2** on Linux CPU. On Apple silicon, use native builds. Try the same Blender release first if a newer build changes an API. Download apps from [Blender](https://www.blender.org/download/), [Python](https://www.python.org/downloads/) and [FFmpeg](https://ffmpeg.org/download.html). On a Mac with Homebrew, `brew install ffmpeg` installs the encoder. This kit does not install anything.

## Local commands

Run inside LanternLane using Terminal or the Antigravity terminal. Replace python3 with python on Windows if necessary.

```sh
python3 lantern.py doctor
python3 lantern.py check wallet
python3 lantern.py build wallet
python3 lantern.py render wallet --quality draft
```

The default Blender path on macOS is detected automatically. For a custom location, use a full path in the environment, for example `export BLENDER="/Applications/Blender.app/Contents/MacOS/Blender"`. Set FFMPEG similarly if needed. No pip packages are required.

| Task | Output |
|---|---|
| `python3 lantern.py sound wallet` | Cue sheet, two subtitle files, energy envelope, WAV stems and mix |
| `python3 lantern.py build wallet` | Sound outputs and editable 24 fps Episode.blend |
| `python3 lantern.py still wallet --frame 355` | One 1920 × 1080 PNG for review, after rebuilding |
| `python3 lantern.py render wallet --quality draft` | 8 fps, 576 × 324 preview rendered at 4 samples, filtered to 960 × 540 |
| `python3 lantern.py render wallet --quality hd` | 12 fps, 1440 × 810, 24 samples |
| `python3 lantern.py render wallet --quality full` | 24 fps, 1920 × 1080, 64 samples |
| `python3 lantern.py encode wallet --quality full` | Reassemble existing full frames with current mix and subtitle files |
| `python3 lantern.py assets` | Regenerate Courtyard.blend, four GLBs and cast portrait from code |

Use `--no-music` on sound, build or render for an effects-and-voices version. `--threads 4` caps Blender threads. The generator uses CPU Cycles by default. Speed depends on your hardware. Test one frame before starting full quality. The pilot has 1,152 full frames. Keep several gigabytes free. For longer episodes, render in short sequences and cut them together in your editor.

### How the project stays editable

* **Generated workflow** — change the JSON and Python, then rebuild. Scripts regenerate the cast from world.py each time. Editing Courtyard.blend alone will not change a generated episode. Output files like Mix.wav and Episode.blend are replaceable.
* **Manual workflow** — save your edited scene as `output/wallet/Manual.blend`. Keep the same duration and frame rate. Run `python3 lantern.py render wallet --manual --quality hd`. It uses the existing mix, SRTs and Manual.blend. It skips generation, including any changes in the voices folder. Run sound separately for audio-only adjustments. Automated mouth keyframes won't update in a manual file.
* **Resume** — repeat a render command with identical inputs. Completed PNGs are skipped. When geometry, animation or voice timing changes, archive the old frames folder under another name, then render again. If a crash left an incomplete PNG, remove that frame before resuming. Encode only after checking your frames against the current episode.
* **If the image is grainy** — preview mode uses minimal samples. For full quality, use a Blender distribution with OpenImageDenoise support or raise samples. The automatic renderer enables denoising where the build reports support. For manual rendering in Blender check the denoise box under Render Properties if available.

### Voices and subtitles

`record.html` runs locally. Grant mic access only when recording. If opening the file directly blocks the mic, run `python3 -m http.server 8765 --bind 127.0.0.1` from this folder, open http://127.0.0.1:8765/record.html and stop the server with Control+C afterward. The preview player is for the supplied pilot. Save each file before switching cues. Keep your own backups. On a retake, remove browser suffixes such as “(1)” and replace the intended WAV.

Alternatively record each performance in an audio editor. Example conversion for line 1:

```sh
ffmpeg -i take.m4a -ac 1 -ar 24000 -c:a pcm_s16le voices/wallet/001.wav
```

Use 24 kHz mono 16-bit PCM WAV, numbered by line, with duration at or below each cue length. Start close to the cue onset. Silent or overlong takes are rejected. Keep line order stable after recording. Missing files produce silent dialogue and estimated mouth motion so you can plan shots. Recorded files drive mouth opening from loudness, with no phoneme recognition. Listen for clipping, retake if needed, and check mouth timing at normal speed. The 13 pilot lines fit tight windows. Extend the shots and timings for slower delivery.

The default MP4 has two switchable caption tracks. Some players ignore these or lack a Bangla font. Upload the corresponding bn.srt or en.srt as separate caption files in YouTube Studio. To burn in Bangla locally with a libass-enabled FFmpeg and an installed Noto Sans Bengali font, run from the project root:

```sh
ffmpeg -i output/wallet/full.mp4 -vf "subtitles=output/wallet/bn.srt:force_style='Fontname=Noto Sans Bengali,Fontsize=16,Outline=1.4,MarginV=12'" -sn -c:v libx264 -crf 17 -c:a copy output/wallet/bangla.mp4
```

The audio mix and synthesized effects are local. There is no cloud voice account, auto-upload, scheduling, paid asset library or automatic YouTube approval. Check each export before publishing.
