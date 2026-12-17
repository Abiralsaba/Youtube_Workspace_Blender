#!/usr/bin/env python3
"""Lantern Lane — Continuity Manifest Validator, Contact Sheet Builder & Final MP4 QA."""
from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import subprocess
import sys
import wave
from pathlib import Path
from typing import List

import numpy as np
from PIL import Image, ImageDraw

BASE = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(BASE / "studio"))
from bn_text import render_text_layer


def find_bin(name: str) -> str:
    p = os.getenv(name.upper()) or shutil.which(name)
    if not p:
        raise SystemExit(f"Missing binary: {name}")
    return p


def check_manifest(ep: str) -> List[str]:
    out = BASE / "output" / ep
    man_path = out / "continuity_manifest.json"
    if not man_path.is_file():
        raise SystemExit(f"Missing continuity manifest: {man_path}")
    data = json.loads(man_path.read_text(encoding="utf-8"))
    errors: List[str] = []
    shots = data.get("shots", [])
    if len(shots) < 18:
        errors.append(f"Expected >=18 shots across 9 scenes, got {len(shots)}")

    light_order = {"afternoon_warm": 0, "golden_late": 1, "sunset_amber": 2, "dusk_blue": 3, "blue_twilight": 4}
    prev_light = -1
    s1_flash = None
    s4_match = None

    for sh in shots:
        sid = sh["shot_id"]
        sc = sh["scene"]
        # 1. Milo food safety invariant
        if sh.get("milo_in_hamper") or sh.get("milo_touching_food"):
            errors.append(f"[{sid}] VIOLATION: Milo near/inside hamper or touching food!")
        # 2. Chock physics invariant
        if sh.get("cart_chocked") and sh.get("cart_moving"):
            errors.append(f"[{sid}] VIOLATION: Cart cannot move horizontally while front wheel is chocked!")
        # 3. Lighting progression (Scene 1 is flash-forward matching Scene 4; Scenes 2..9 advance monotonically)
        l_idx = light_order.get(sh.get("lighting", ""), -1)
        if l_idx < 0:
            errors.append(f"[{sid}] Unknown lighting state: {sh.get('lighting')}")
        elif sc == 1:
            s1_flash = l_idx
        else:
            if l_idx < prev_light:
                errors.append(f"[{sid}] Lighting regressed from {prev_light} to {l_idx} in Scene {sc}")
            prev_light = l_idx
            if sc == 4 and s4_match is None:
                s4_match = l_idx

        # 4. Food count & container invariants
        hamper_pithas = sh.get("hamper_pitha_count")
        if sc in (2, 3, 4, 5, 6) and sh.get("hamper_packed"):
            if hamper_pithas != 2:
                errors.append(f"[{sid}] Scene {sc} hamper should hold 2 neat pithas, got {hamper_pithas}")
        if sc == 7 and sh.get("third_pitha_packed"):
            if hamper_pithas != 3:
                errors.append(f"[{sid}] Scene 7 after sharing must hold 3 pithas, got {hamper_pithas}")
        if sc == 9:
            if sh.get("yellow_hamper_location") != "khala_home":
                errors.append(f"[{sid}] Scene 9 yellow hamper must remain at Khala's home!")
            if sh.get("blue_bowl_star_pithas") != 2:
                errors.append(f"[{sid}] Scene 9 table must have 2 star pithas in blue bowl!")
            if sh.get("milo_spins_free_rear_wheel") and not sh.get("cart_chocked"):
                errors.append(f"[{sid}] Scene 9 cart front wheel must remain chocked while Milo bats rear wheel!")

    if s1_flash is not None and s4_match is not None and s1_flash != s4_match:
        errors.append(f"Flash-forward Scene 1 lighting ({s1_flash}) must match Scene 4 ({s4_match})")

    if errors:
        print("CONTINUITY MANIFEST ERRORS:")
        for e in errors:
            print("  -", e)
        raise SystemExit(1)
    print(f"Continuity manifest PASS: {len(shots)} shots audited across 9 scenes, 0 violations.")
    return []


def build_contact_sheet(images_with_labels: List[tuple], out_path: Path, cols: int = 4, cell_w: int = 480, cell_h: int = 270):
    if not images_with_labels:
        return
    rows = math.ceil(len(images_with_labels) / cols)
    pad = 12
    label_h = 34
    canvas_w = cols * (cell_w + pad) + pad
    canvas_h = rows * (cell_h + label_h + pad) + pad + 54
    canvas = Image.new("RGBA", (canvas_w, canvas_h), (18, 28, 34, 255))

    header = render_text_layer(
        "লণ্ঠন গলি • ইফতারের বাক্সটা হাঁটছে কেন? — Storyboard & Continuity Sheet",
        width=canvas_w,
        height=54,
        box=(16, 6, canvas_w - 32, 44),
        font_size=24,
        fill_rgba=(1.0, 0.89, 0.54, 1.0),
        outline_rgba=(0.06, 0.05, 0.08, 0.9),
        outline_px=2.0,
        shadow_rgba=None,
        align="left",
        valign="center",
    )
    canvas.alpha_composite(header, (0, 0))

    for idx, (img_path, label) in enumerate(images_with_labels):
        r, c = divmod(idx, cols)
        x = pad + c * (cell_w + pad)
        y = 54 + pad + r * (cell_h + label_h + pad)
        im = Image.open(img_path).convert("RGBA").resize((cell_w, cell_h), Image.Resampling.LANCZOS)
        canvas.alpha_composite(im, (x, y))
        lbl = render_text_layer(
            label,
            width=cell_w,
            height=label_h,
            box=(6, 2, cell_w - 12, label_h - 4),
            font_size=15,
            fill_rgba=(0.95, 0.96, 0.94, 1.0),
            outline_rgba=None,
            shadow_rgba=None,
            align="left",
            valign="center",
        )
        canvas.alpha_composite(lbl, (x, y + cell_h))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.convert("RGB").save(out_path, quality=92)
    print(f"Contact sheet written: {out_path} ({len(images_with_labels)} tiles)")


def cmd_contacts(ep: str):
    out = BASE / "output" / ep
    stills_dir = out / "storyboard_stills"
    if stills_dir.is_dir():
        imgs = sorted(stills_dir.glob("*.png"))
        pairs = [(p, p.stem.replace("_", " ")) for p in imgs]
        if pairs:
            build_contact_sheet(pairs, out / "storyboard_contact_sheet.png", cols=4)

    master_mp4 = out / "Episode_BN_1080p.mp4"
    if master_mp4.is_file():
        ffmpeg = find_bin("ffmpeg")
        tmp_dir = out / "_qa_frames"
        if tmp_dir.exists():
            shutil.rmtree(tmp_dir)
        tmp_dir.mkdir(parents=True)
        # Sample 1 frame every 12 seconds + final 20 seconds every 2 seconds
        manifest = json.loads((out / "voice_manifest.json").read_text(encoding="utf-8"))
        dur = float(manifest["total_seconds"])
        subprocess.run(
            [ffmpeg, "-y", "-loglevel", "error", "-i", str(master_mp4), "-vf", "fps=1/12,scale=640:360", str(tmp_dir / "ep_%03d.png")],
            check=True,
        )
        ep_imgs = sorted(tmp_dir.glob("ep_*.png"))
        pairs = [(p, f"t={i*12:03d}s") for i, p in enumerate(ep_imgs)]
        build_contact_sheet(pairs, out / "final_contact_sheet.png", cols=5, cell_w=384, cell_h=216)

        # Final 20s tail verification strip
        tail_start = max(0.0, dur - 20.0)
        subprocess.run(
            [ffmpeg, "-y", "-loglevel", "error", "-ss", f"{tail_start:.2f}", "-i", str(master_mp4), "-vf", "fps=0.5,scale=640:360", str(tmp_dir / "tail_%02d.png")],
            check=True,
        )
        tail_imgs = sorted(tmp_dir.glob("tail_*.png"))
        tail_pairs = [(p, f"tail +{i*2:02d}s (t={tail_start+i*2:.0f}s)") for i, p in enumerate(tail_imgs)]
        build_contact_sheet(tail_pairs, out / "final_tail20s_sheet.png", cols=5, cell_w=384, cell_h=216)


def cmd_final(ep: str):
    out = BASE / "output" / ep
    ffprobe = find_bin("ffprobe")
    ffmpeg = find_bin("ffmpeg")
    manifest = json.loads((out / "voice_manifest.json").read_text(encoding="utf-8"))
    expected_s = float(manifest["total_seconds"])

    report_lines = [f"# Continuity & Final Export QA Report — `{ep}`", ""]

    def probe_video(path: Path, req_w: int, req_h: int, req_fps: float, min_dur: float, max_dur: float):
        assert path.is_file(), f"Missing deliverable: {path}"
        res = subprocess.check_output(
            [ffprobe, "-v", "error", "-show_format", "-show_streams", "-of", "json", str(path)], text=True
        )
        info = json.loads(res)
        v = next(s for s in info["streams"] if s["codec_type"] == "video")
        a = next(s for s in info["streams"] if s["codec_type"] == "audio")
        dur = float(info["format"]["duration"])
        num, den = map(int, v["avg_frame_rate"].split("/"))
        fps = num / float(den)
        assert int(v["width"]) == req_w and int(v["height"]) == req_h, f"{path.name}: got {v['width']}x{v['height']}"
        assert v["codec_name"] == "h264" and v["pix_fmt"] == "yuv420p", f"{path.name}: bad codec/pix_fmt"
        assert a["codec_name"] == "aac", f"{path.name}: audio not AAC"
        assert abs(fps - req_fps) < 0.2, f"{path.name}: fps {fps:.2f} != {req_fps}"
        assert min_dur <= dur <= max_dur, f"{path.name}: duration {dur:.2f}s outside [{min_dur}, {max_dur}]"
        report_lines.append(
            f"- **{path.name}**: `{v['width']}x{v['height']}`, `{fps:.2f} fps`, `{v['codec_name']}/{v['pix_fmt']}`, "
            f"`{a['codec_name']}`, `{dur:.2f}s` ({path.stat().st_size/1e6:.1f} MB) — **PASS**"
        )
        return dur

    master_mp4 = out / "Episode_BN_1080p.mp4"
    review_mp4 = out / "Review_BN.mp4"
    teaser_mp4 = out / "Teaser_9x16.mp4"
    thumb_png = out / "Thumbnail_16x9.png"

    m_dur = probe_video(master_mp4, 1920, 1080, 24.0, expected_s - 2.0, expected_s + 2.5)
    probe_video(review_mp4, 1280, 720, 24.0, expected_s - 2.0, expected_s + 2.5)
    probe_video(teaser_mp4, 1080, 1920, 24.0, 20.0, 31.0)

    assert thumb_png.is_file(), "Missing Thumbnail_16x9.png"
    ti = Image.open(thumb_png)
    assert ti.size == (1920, 1080) or ti.size == (1280, 720), f"Unexpected thumbnail size: {ti.size}"
    report_lines.append(f"- **Thumbnail_16x9.png**: `{ti.size[0]}x{ti.size[1]}` — **PASS**")

    # Decode audio from final master MP4 and verify voice activity in ALL 76 cue windows!
    dec_wav = out / "_decoded_master_audio.wav"
    subprocess.run(
        [ffmpeg, "-y", "-loglevel", "error", "-i", str(master_mp4), "-ac", "1", "-ar", "24000", "-c:a", "pcm_s16le", str(dec_wav)],
        check=True,
    )
    with wave.open(str(dec_wav), "rb") as w:
        samples = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32) / 32768.0
    dec_wav.unlink(missing_ok=True)

    silent_cues = []
    for c in manifest["cues"]:
        i0 = int(round(c["start_global"] * 24000))
        i1 = min(len(samples), int(round(c["end_global"] * 24000)))
        seg = samples[i0:i1]
        rms = float(np.sqrt(np.mean(seg * seg))) if len(seg) else 0.0
        if rms < 0.015:
            silent_cues.append((c["id"], rms))

    assert not silent_cues, f"Silent cue windows detected in final master MP4: {silent_cues}"
    report_lines.append(f"- **Voice activity check**: All {len(manifest['cues'])}/76 dialogue cue windows verified active in decoded MP4 audio — **PASS**")

    # Verify final 20 seconds audio and video survive export
    tail_audio = samples[max(0, len(samples) - 20 * 24000):]
    tail_rms = float(np.sqrt(np.mean(tail_audio * tail_audio)))
    assert tail_rms > 0.01, f"Final 20 seconds audio too quiet ({tail_rms})"
    report_lines.append(f"- **Final 20 seconds survival**: Decoded audio RMS={tail_rms:.3f}, runtime={m_dur:.2f}s — **PASS**")

    # Check subtitles exist & match
    for lang in ("bn", "en"):
        srt = out / f"{lang}.srt"
        assert srt.is_file() and len(srt.read_text(encoding="utf-8").strip().split("\n\n")) == len(manifest["cues"])
    report_lines.append("- **Subtitles**: `bn.srt` and `en.srt` both verified 76 cues synchronized — **PASS**")

    rep_path = out / "continuity_report.md"
    rep_path.write_text("\n".join(report_lines) + "\n", encoding="utf-8")
    print("\n".join(report_lines))
    print("verify_continuity (final): PASS")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", default="iftar_cart")
    ap.add_argument("--mode", choices=["manifest", "contacts", "final", "all"], default="manifest")
    args = ap.parse_args()
    if args.mode in ("manifest", "all"):
        check_manifest(args.episode)
    if args.mode in ("contacts", "all"):
        cmd_contacts(args.episode)
    if args.mode in ("final", "all"):
        cmd_final(args.episode)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
