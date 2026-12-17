#!/usr/bin/env python3
"""Lantern Lane v2 Multi-Sequence Build, Storyboard, Test, Review, 1080p Master & Extras Orchestrator.

Resumable per sequence (`iftar_cart_01`..`iftar_cart_09`). Re-renders only changed or missing frames.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import math
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
from PIL import Image

BASE = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(BASE / "studio"))
from bn_text import render_card_image, render_subtitle_overlay, render_text_layer


def find_blender() -> str:
    for c in (
        os.getenv("BLENDER"),
        str(BASE / ".tools" / "Blender.app" / "Contents" / "MacOS" / "Blender"),
        "/Applications/Blender.app/Contents/MacOS/Blender",
        shutil.which("blender"),
    ):
        if c and Path(c).is_file():
            return c
    raise SystemExit("Blender executable not found.")


def find_ffmpeg() -> str:
    p = os.getenv("FFMPEG") or shutil.which("ffmpeg")
    if not p:
        raise SystemExit("ffmpeg not found.")
    return p


def load_master(ep: str) -> dict:
    return json.loads((BASE / "episodes" / f"{ep}_master.json").read_text(encoding="utf-8"))


def build_sequence(seq_id: str, blender: str) -> str:
    ep_json = BASE / "episodes" / f"{seq_id}.json"
    t0 = time.time()
    subprocess.run(
        [blender, "-b", "--python-exit-code", "1", "-P", str(BASE / "studio" / "build_v2.py"), "--", str(ep_json)],
        cwd=BASE, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True,
    )
    # Also mirror editable .blend into output/iftar_cart/blend/
    dest_dir = BASE / "output" / "iftar_cart" / "blend"
    dest_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(BASE / "output" / seq_id / "Episode.blend", dest_dir / f"{seq_id}.blend")
    return f"{seq_id}: built in {time.time()-t0:.1f}s"


def cmd_build(ep: str, workers: int):
    master = load_master(ep)
    blender = find_blender()
    print(f"Building {len(master['sequences'])} editable .blend sequences (workers={workers})...")
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(build_sequence, sid, blender) for sid in master["sequences"]]
        for fut in concurrent.futures.as_completed(futs):
            print(" ", fut.result(), flush=True)


def render_storyboard_for_seq(seq_id: str, blender: str, stills_dir: Path) -> int:
    ep_data = json.loads((BASE / "episodes" / f"{seq_id}.json").read_text(encoding="utf-8"))
    blend = BASE / "output" / seq_id / "Episode.blend"
    sec = int(ep_data["seconds"])
    frames_req = []
    for i, sh in enumerate(ep_data["shots"]):
        t0 = sh[0]
        t1 = ep_data["shots"][i + 1][0] if i + 1 < len(ep_data["shots"]) else sec
        # Pick representative frame well into shot (+0.8s or midpoint)
        tm = min(t1 - 0.15, t0 + min(1.2, (t1 - t0) * 0.45))
        f_idx = max(1, min(sec * 24, 1 + round(tm * 24)))
        frames_req.append((f_idx, f"{seq_id}_sh{i+1:02d}_f{f_idx:04d}"))
        # Also sample before/after key prop action on the final shot of each scene
        if (t1 - t0) >= 6.0:
            f_late = max(1, min(sec * 24, 1 + round((t0 + (t1 - t0) * 0.80) * 24)))
            if abs(f_late - f_idx) > 24:
                frames_req.append((f_late, f"{seq_id}_sh{i+1:02d}b_f{f_late:04d}"))

    py = (
        "import bpy, json\n"
        f"s = bpy.context.scene\n"
        f"s.render.resolution_percentage = 50\n"
        f"s.eevee.taa_render_samples = 8\n"
        f"s.render.image_settings.compression = 15\n"
        f"reqs = {json.dumps(frames_req)}\n"
        f"for f_idx, stem in reqs:\n"
        f"    s.frame_set(f_idx)\n"
        f"    s.render.filepath = r'{stills_dir}/' + stem + '.png'\n"
        f"    bpy.ops.render.render(write_still=True)\n"
    )
    subprocess.run([blender, "-b", str(blend), "--python-exit-code", "1", "--python-expr", py], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    return len(frames_req)


def cmd_storyboard(ep: str, workers: int):
    master = load_master(ep)
    blender = find_blender()
    stills_dir = BASE / "output" / ep / "storyboard_stills"
    if stills_dir.exists():
        shutil.rmtree(stills_dir)
    stills_dir.mkdir(parents=True)
    t0 = time.time()
    total = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(render_storyboard_for_seq, sid, blender, stills_dir): sid for sid in master["sequences"]}
        for fut in concurrent.futures.as_completed(futs):
            n = fut.result()
            total += n
            print(f"  {futs[fut]}: rendered {n} storyboard stills", flush=True)
    print(f"Storyboard stills complete: {total} stills in {time.time()-t0:.1f}s")
    # Build contact sheet via continuity script
    subprocess.run(
        [str(BASE / ".venv" / "bin" / "python"), str(BASE / ".agents/skills/lantern-continuity/scripts/verify_continuity.py"), "--episode", ep, "--mode", "contacts"],
        cwd=BASE, check=True,
    )


def seq_fingerprint(seq_id: str, pct: int, spp: int, step: int) -> str:
    h = hashlib.sha256()
    for p in (
        BASE / "episodes" / f"{seq_id}.json",
        BASE / "studio" / "world_v2.py",
        BASE / "studio" / "build_v2.py",
        BASE / "studio" / "render.py",
        BASE / "output" / seq_id / "Episode.blend",
    ):
        if p.is_file():
            h.update(p.read_bytes())
    h.update(f"{pct}:{spp}:{step}".encode())
    return h.hexdigest()


def render_seq_frames(seq_id: str, blender: str, mode: str, pct: int, spp: int, step: int, frame_start: int = 1, frame_end: Optional[int] = None) -> Tuple[str, float, int]:
    ep_data = json.loads((BASE / "episodes" / f"{seq_id}.json").read_text(encoding="utf-8"))
    blend = BASE / "output" / seq_id / "Episode.blend"
    total_f = int(ep_data["seconds"]) * 24
    f_end = min(total_f, frame_end) if frame_end else total_f
    cards = ep_data.get("cards", [])

    def is_card_frame(fi: int) -> bool:
        t_loc = (fi - 1) / 24.0
        return any(cd["start"] <= t_loc < cd["end"] for cd in cards)

    dest = BASE / "output" / seq_id / f"frames_{mode}"
    fp = seq_fingerprint(seq_id, pct, spp, step)
    sig = dest / "fingerprint"
    if dest.exists() and sig.exists() and sig.read_text().strip() != fp:
        shutil.rmtree(dest)
    dest.mkdir(parents=True, exist_ok=True)
    sig.write_text(fp)

    expected = [f for f in range(frame_start, f_end + 1, step) if not is_card_frame(f)]
    missing = [f for f in expected if not (dest / f"{f:05d}.png").is_file()]
    if not missing:
        return seq_id, 0.0, 0

    t0 = time.time()
    # Chunk into 160-frame batches with automatic retry to avoid long-session Metal VRAM glitches
    chunk_span = 160 * step
    cur = missing[0]
    last_needed = missing[-1]
    while cur <= last_needed:
        c_end = min(last_needed, cur + chunk_span - step)
        chunk_missing = [f for f in range(cur, c_end + 1, step) if (not is_card_frame(f)) and (not (dest / f"{f:05d}.png").is_file())]
        if chunk_missing:
            for attempt in range(1, 4):
                try:
                    subprocess.run(
                        [
                            blender, "-b", str(blend), "--python-exit-code", "1",
                            "-P", str(BASE / "studio" / "render.py"),
                            "--", str(dest), str(pct), str(spp), str(step), str(chunk_missing[0]), str(chunk_missing[-1]),
                        ],
                        cwd=BASE, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True,
                    )
                    break
                except subprocess.CalledProcessError as err:
                    # Clean up any partial 0-byte PNG before retry
                    for pf in dest.glob("*.png"):
                        if pf.stat().st_size < 1024:
                            pf.unlink(missing_ok=True)
                    if attempt == 3:
                        raise RuntimeError(f"{seq_id} chunk {chunk_missing[0]}..{chunk_missing[-1]} failed: {err.stderr[-400:]}")
                    print(f"  [retry {attempt}] {seq_id} frames {chunk_missing[0]}..{chunk_missing[-1]}", flush=True)
        cur = c_end + step

    return seq_id, time.time() - t0, len(missing)


def apply_iris_mask(img: Image.Image, progress: float) -> Image.Image:
    """Apply smooth circular iris-out centered on Milo/cart (progress 0=open -> 1=closed dark twilight)."""
    w, h = img.size
    arr = np.asarray(img, dtype=np.float32)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    cx, cy = w * 0.50, h * 0.52
    dist = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
    max_r = math.hypot(w * 0.60, h * 0.60)
    r = max(0.0, max_r * (1.0 - progress))
    feather = max(8.0, w * 0.03)
    mask = np.clip((r - dist) / feather + 0.5, 0.0, 1.0)[..., None]
    bg = np.array([20.0, 42.0, 54.0], dtype=np.float32)
    out = arr * mask + bg * (1.0 - mask)
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), mode="RGB")


def assemble_episode(ep: str, mode: str, out_w: int, out_h: int, step: int, burn_bn: bool, out_mp4: Path):
    """Stream all 9 sequences through Pillow (cards, iris-out, optional CoreText Bangla captions) into FFmpeg H.264."""
    master = load_master(ep)
    manifest = json.loads((BASE / "output" / ep / "voice_manifest.json").read_text(encoding="utf-8"))
    ffmpeg = find_ffmpeg()
    out_dir = BASE / "output" / ep

    # Pre-render subtitle RGBA overlays once per unique cue (fast & 100% consistent CoreText shaping!)
    sub_cache: Dict[str, Image.Image] = {}
    if burn_bn:
        print(f"Pre-rendering {len(manifest['cues'])} CoreText Bangla caption overlays at {out_w}x{out_h}...")
        for c in manifest["cues"]:
            sub_cache[c["id"]] = render_subtitle_overlay(c["bn"], width=out_w, height=out_h)

    # Pre-render cards per sequence
    card_cache: Dict[Tuple[str, str], Image.Image] = {}

    def get_card(main_t: str, sub_t: str) -> Image.Image:
        k = (main_t, sub_t)
        if k not in card_cache:
            card_cache[k] = render_card_image(main_t, sub_t or None, width=out_w, height=out_h)
        return card_cache[k]

    mix_wav = out_dir / "Mix.wav"
    bn_srt = out_dir / "bn.srt"
    en_srt = out_dir / "en.srt"

    cmd = [
        ffmpeg, "-loglevel", "error", "-y",
        "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{out_w}x{out_h}", "-r", "24", "-i", "pipe:0",
        "-i", str(mix_wav),
    ]
    if not burn_bn:
        cmd += ["-i", str(bn_srt), "-i", str(en_srt), "-map", "0:v", "-map", "1:a", "-map", "2:0", "-map", "3:0"]
        cmd += ["-c:s", "mov_text", "-metadata:s:s:0", "language=ben", "-metadata:s:s:1", "language=eng", "-disposition:s:0", "default"]
    else:
        cmd += ["-map", "0:v", "-map", "1:a"]

    cmd += [
        "-c:v", "libx264", "-preset", "medium", "-crf", "17" if out_w >= 1920 else "19",
        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k" if out_w >= 1920 else "128k",
        "-movflags", "+faststart", str(out_mp4),
    ]

    t0 = time.time()
    total_written = 0
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as proc:
        for seq_id in master["sequences"]:
            ep_data = json.loads((BASE / "episodes" / f"{seq_id}.json").read_text(encoding="utf-8"))
            seq_sec = int(ep_data["seconds"])
            seq_frames = seq_sec * 24
            fdir = BASE / "output" / seq_id / f"frames_{mode}"
            seq_cues = [c for c in manifest["cues"] if c["seq_id"] == seq_id]
            cards = ep_data.get("cards", [])
            iris = ep_data.get("iris_out")

            last_loaded_idx = -1
            last_img: Optional[Image.Image] = None

            for f in range(1, seq_frames + 1):
                t_loc = (f - 1) / 24.0

                # Check if frame is covered by a title/intertitle/end card
                active_card = None
                for cd in cards:
                    if cd["start"] <= t_loc < cd["end"]:
                        active_card = cd
                        break

                if active_card is not None:
                    frame_img = get_card(active_card["main"], active_card.get("sub", ""))
                else:
                    # Nearest rendered frame if step > 1 (review mode); exact frame if step == 1 (master!)
                    src_f = 1 + ((f - 1) // step) * step
                    if src_f != last_loaded_idx:
                        p_png = fdir / f"{src_f:05d}.png"
                        if not p_png.is_file():
                            raise FileNotFoundError(f"Missing frame {p_png}")
                        im = Image.open(p_png).convert("RGB")
                        if im.size != (out_w, out_h):
                            im = im.resize((out_w, out_h), Image.Resampling.LANCZOS)
                        last_img = im
                        last_loaded_idx = src_f
                    frame_img = last_img

                    # Smooth fade-in on Scene 1 first 0.4s & Scene 9 iris-out
                    if seq_id == "iftar_cart_01" and t_loc < 0.4:
                        alpha_f = t_loc / 0.4
                        arr = (np.asarray(frame_img, dtype=np.float32) * alpha_f).astype(np.uint8)
                        frame_img = Image.fromarray(arr, mode="RGB")
                    if iris and iris["start"] <= t_loc <= iris["end"]:
                        prog = (t_loc - iris["start"]) / max(0.1, iris["end"] - iris["start"])
                        frame_img = apply_iris_mask(frame_img, prog)

                # Optional burned-in CoreText Bangla subtitle overlay (never on cards)
                if burn_bn and active_card is None:
                    for c in seq_cues:
                        if c["start_local"] <= t_loc <= c["end_local"]:
                            ov = sub_cache[c["id"]]
                            frame_img = Image.alpha_composite(frame_img.convert("RGBA"), ov).convert("RGB")
                            break

                proc.stdin.write(frame_img.tobytes())
                total_written += 1

        proc.stdin.close()
        if proc.wait() != 0:
            raise RuntimeError(f"FFmpeg assembly failed for {out_mp4}")
    print(f"Assembled {out_mp4} ({total_written} frames @ 24fps, {out_w}x{out_h}) in {time.time()-t0:.1f}s")


def cmd_tests(ep: str):
    """Render two 12-second voiced animation tests (moving hamper + facial dialogue close-up)."""
    blender = find_blender()
    ffmpeg = find_ffmpeg()
    tdir = BASE / "output" / ep / "tests"
    tdir.mkdir(parents=True, exist_ok=True)

    # Test 1: 12s voiced moving hamper test (Scene 1 frames 1..288 @ 960x540 -> 1280x720, 24fps)
    print("Rendering 12s voiced test 1: moving hamper (iftar_cart_01)...")
    render_seq_frames("iftar_cart_01", blender, "test1", pct=50, spp=8, step=1, frame_start=1, frame_end=288)
    subprocess.run([
        ffmpeg, "-y", "-loglevel", "error", "-framerate", "24",
        "-i", str(BASE / "output/iftar_cart_01/frames_test1/%05d.png"),
        "-i", str(BASE / "output/iftar_cart_01/Mix.wav"),
        "-t", "12.0", "-vf", "scale=1280:720:flags=lanczos", "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart",
        str(tdir / "test_01_moving_hamper.mp4"),
    ], check=True)

    # Test 2: 12s voiced dialogue close-up (Scene 2 frames 145..432 @ 960x540 -> 1280x720, 24fps)
    print("Rendering 12s voiced test 2: dialogue close-up (iftar_cart_02)...")
    render_seq_frames("iftar_cart_02", blender, "test2", pct=50, spp=8, step=1, frame_start=145, frame_end=432)
    subprocess.run([
        ffmpeg, "-y", "-loglevel", "error", "-framerate", "24", "-start_number", "145",
        "-i", str(BASE / "output/iftar_cart_02/frames_test2/%05d.png"),
        "-ss", "6.0", "-i", str(BASE / "output/iftar_cart_02/Mix.wav"),
        "-t", "12.0", "-vf", "scale=1280:720:flags=lanczos", "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart",
        str(tdir / "test_02_dialogue_closeup.mp4"),
    ], check=True)
    print(f"Voiced tests ready in {tdir}")


def cmd_render(ep: str, mode: str, workers: int, spp: int):
    master = load_master(ep)
    blender = find_blender()
    out_dir = BASE / "output" / ep

    if mode == "review":
        # Low-cost full-duration voiced review cut (960x540 rendered on twos, assembled 1280x720 24fps w/ Bangla captions)
        pct, step = 50, 2
        print(f"Rendering full-duration low-cost review cut ({len(master['sequences'])} sequences, pct={pct}%, spp={spp}, step={step}, workers={workers})...")
        t0 = time.time()
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
            futs = [ex.submit(render_seq_frames, sid, blender, "review", pct, spp, step) for sid in master["sequences"]]
            for fut in concurrent.futures.as_completed(futs):
                sid, dt, cnt = fut.result()
                print(f"  {sid}: {cnt} frames rendered in {dt:.1f}s", flush=True)
        print(f"All review frames rendered in {time.time()-t0:.1f}s")
        assemble_episode(ep, "review", 1280, 720, step=2, burn_bn=True, out_mp4=out_dir / "Review_BN.mp4")

    elif mode == "master":
        # Full 1920x1080 24fps master (step=1 every frame!)
        pct, step = 100, 1
        print(f"Rendering 1920x1080 24fps MASTER ({len(master['sequences'])} sequences, spp={spp}, workers={workers})...")
        t0 = time.time()
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
            futs = [ex.submit(render_seq_frames, sid, blender, "master", pct, spp, step) for sid in master["sequences"]]
            for fut in concurrent.futures.as_completed(futs):
                sid, dt, cnt = fut.result()
                print(f"  {sid}: {cnt} frames rendered in {dt:.1f}s", flush=True)
        print(f"All 1080p master frames rendered in {time.time()-t0:.1f}s")
        assemble_episode(ep, "master", 1920, 1080, step=1, burn_bn=False, out_mp4=out_dir / "Episode_BN_1080p.mp4")
        # Rebuild Review_BN.mp4 from the finalized 1080p frames with burned-in Bangla captions too!
        assemble_episode(ep, "master", 1280, 720, step=1, burn_bn=True, out_mp4=out_dir / "Review_BN.mp4")


def cmd_extras(ep: str):
    """Generate 16:9 Thumbnail ('বাক্সটা হাঁটে?') and 25s 9:16 Portrait Teaser cut BEFORE wheel reveal."""
    blender = find_blender()
    ffmpeg = find_ffmpeg()
    out_dir = BASE / "output" / ep

    # 1. Bespoke 16:9 Thumbnail render (Ryan's raised eyebrows & yellow hamper dominate, Milo's two paws visibly clear
    #    of the moving box, hint of blue wheel peeking under skirt without revealing whole cart, bold Bangla 'বাক্সটা হাঁটে?')
    raw_thumb = out_dir / "_thumb_raw.png"
    py_thumb = f"""
import sys, math
sys.path.insert(0, 'studio')
import bpy, world_v2 as w

w.reset_scene()
w.actors_v2()
w.scene_v2('sunset_amber')
P = w.props_v2()
for k, o in P.items():
    if o.parent is None:
        o.location = (0, 25, -10)

# Hide Dadu and Noor out of frame so Ryan + Yellow Hamper + Milo dominate cleanly!
w.cast['Dadu']['ROOT'].location = (0, 15, 0)
w.cast['Noor']['ROOT'].location = (0, 15, 0)

# Ryan left-center leaning curiously toward the moving yellow hamper, eyebrows raised high!
rx, ry = -0.68, 0.25
w.cast['Ryan']['ROOT'].location = (rx, ry, w.ground_z(rx, ry))
w.cast['Ryan']['ROOT'].rotation_euler.z = math.radians(26)
w.cast['Ryan']['body'].rotation_euler = (math.radians(14), math.radians(6), math.radians(8))
w.cast['Ryan']['head'].rotation_euler = (math.radians(10), math.radians(8), math.radians(16))
w.cast['Ryan']['browL'].location.z += 0.068
w.cast['Ryan']['browR'].location.z += 0.062
w.cast['Ryan']['browL'].rotation_euler.y = math.radians(14)
w.cast['Ryan']['browR'].rotation_euler.y = math.radians(-14)
w.cast['Ryan']['lookL'].location = (0.018, -0.040, -0.016)
w.cast['Ryan']['lookR'].location = (0.018, -0.040, -0.016)
w.cast['Ryan']['mouth'].scale = (0.68, 1.0, 0.82)
w.cast['Ryan']['lipRing'].scale = (0.68, 1.0, 0.82)
w.cast['Ryan']['smile'].scale = (0.001, 0.001, 0.001)
w.cast['Ryan']['armR'].rotation_euler = (math.radians(-42), math.radians(26), 0)
w.cast['Ryan']['elbowR'].rotation_euler = (math.radians(-58), 0, 0)
w.cast['Ryan']['armL'].rotation_euler = (math.radians(-22), math.radians(-30), 0)

# Yellow Hamper right-foreground with turquoise paper moon sail rising behind & subtle outward skirt lift showing ONLY a teasing hint of the BLUE wheel spot!
hx, hy = 0.62, -0.35
hz = w.ground_z(hx, hy)
P['ToyCart'].location = (hx, hy, hz)
P['ToyCart'].rotation_euler = (0, math.radians(1.26), math.radians(8))
P['wheelBL'].rotation_euler = (0, math.radians(175), 0)  # Blue paint spot peeks subtly under bottom-left hem!
P['YellowHamper'].location = (hx, hy, hz + 0.22)
P['YellowHamper'].rotation_euler = (0, math.radians(1.26), math.radians(8))
P['HamperSkirtFront'].rotation_euler.x = math.radians(14)  # Subtle lift: hints at the blue wheel spot without revealing the whole cart!
P['PaperMoonSail'].location = (hx - 0.06, hy + 0.26, hz + 0.24)
P['SailBend'].rotation_euler.y = math.radians(14)
P['RibbonTrail'].rotation_euler.z = math.radians(12)

# Milo front-left with BOTH white front paws visibly clear of the moving box!
mx, my = -0.36, -0.72
w.cast['Milo']['ROOT'].location = (mx, my, w.ground_z(mx, my))
w.cast['Milo']['ROOT'].rotation_euler.z = math.radians(46)
w.cast['Milo']['head'].rotation_euler = (math.radians(-8), math.radians(12), math.radians(14))
w.cast['Milo']['earL'].rotation_euler.x = math.radians(-16)
w.cast['Milo']['earR'].rotation_euler.x = math.radians(-12)
w.cast['Milo']['legLF'].rotation_euler.x = math.radians(-42)  # Left paw raised clearly in air away from box, right paw planted clearly on sand!

# Wide-medium hero framing: Ryan's raised eyebrows & curls upper-left, Milo's 2 paws clear front-left, yellow hamper + blue wheel hint lower-right, bold 'বাক্সটা হাঁটে?' upper-right!
w.camera_v2((0.02, -5.05, 1.38), (0.05, -0.10, 1.06), lens=38, fstop=5.0)
w.s.render.resolution_x = 1920
w.s.render.resolution_y = 1080
w.s.render.resolution_percentage = 100
w.s.eevee.taa_render_samples = 24
w.s.render.filepath = r'{raw_thumb}'
bpy.ops.render.render(write_still=True)
"""
    print("Rendering 1920x1080 bespoke 16:9 thumbnail...")
    subprocess.run([blender, "-b", "--python-exit-code", "1", "--python-expr", py_thumb], cwd=BASE, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)

    # Composite crisp CoreText Bangla text "বাক্সটা হাঁটে?" in clean upper-right space clear of faces!
    base_im = Image.open(raw_thumb).convert("RGBA")
    txt_layer = render_text_layer(
        "বাক্সটা হাঁটে?",
        width=1920,
        height=1080,
        box=(940, 56, 920, 260),
        font_size=132.0,
        fill_rgba=(1.0, 0.93, 0.36, 1.0),
        outline_rgba=(0.10, 0.05, 0.14, 0.98),
        outline_px=12.0,
        shadow_rgba=(0.0, 0.0, 0.0, 0.80),
        shadow_offset=(0.0, -7.0),
        shadow_blur=18.0,
        align="right",
        valign="top",
    )
    sub_badge = render_text_layer(
        "লণ্ঠন গলি • পর্ব ১",
        width=1920,
        height=1080,
        box=(1260, 255, 600, 90),
        font_size=44.0,
        fill_rgba=(1.0, 0.98, 0.94, 1.0),
        outline_rgba=(0.08, 0.18, 0.22, 0.95),
        outline_px=4.0,
        pill_rgba=(0.08, 0.36, 0.35, 0.86),
        pill_pad=(24, 10),
        pill_radius=20.0,
        align="right",
        valign="top",
    )
    thumb_final = Image.alpha_composite(Image.alpha_composite(base_im, txt_layer), sub_badge).convert("RGB")
    thumb_final.save(out_dir / "Thumbnail_16x9.png", quality=95)
    raw_thumb.unlink(missing_ok=True)
    print(f"Saved thumbnail: {out_dir / 'Thumbnail_16x9.png'}")

    # 2. 25-second 9:16 Portrait Teaser (1080x1920, 24fps) cut from original 1080p rendered shots of Scenes 1 & 4
    #    Reframed for portrait phones keeping faces & clues clean — strictly ENDING BEFORE revealing any wheels!
    master_mp4 = out_dir / "Episode_BN_1080p.mp4"
    if not master_mp4.is_file():
        print("Skipping teaser until Episode_BN_1080p.mp4 exists.")
        return

    manifest = json.loads((out_dir / "voice_manifest.json").read_text(encoding="utf-8"))
    s4_meta = next(s for s in manifest["scenes"] if s["scene"] == 4)
    c04_4 = next(c for c in manifest["cues"] if c["id"] == "s04_004")
    c04_5 = next(c for c in manifest["cues"] if c["id"] == "s04_005")
    s1_end = 17.5  # Scene 1 moving hamper + Ryan chase + Milo pop-out (wheels 100% hidden!)
    # Scene 4 mystery highlight: "মিলো, তুই কি ধাক্কা দিয়েছিস?" -> box moves untouched -> "মিলো তো আমার পায়ের ওপর বসে আছে!" (NO wheel reveal!)
    s4_clip_start = s4_meta["global_offset"] + c04_4["start_local"] - 0.25
    s4_clip_dur = (c04_5["end_local"] - c04_4["start_local"]) + 0.55

    tmp_t = out_dir / "_teaser_tmp"
    if tmp_t.exists():
        shutil.rmtree(tmp_t)
    tmp_t.mkdir()

    # Create clean Bangla top header banner PNG for portrait teaser
    header_png = tmp_t / "header.png"
    hdr = render_text_layer(
        "ইফতারের বাক্সটা হাঁটছে কেন?",
        width=1080, height=1920,
        box=(60, 140, 960, 220),
        font_size=72.0,
        fill_rgba=(1.0, 0.92, 0.44, 1.0),
        outline_rgba=(0.08, 0.05, 0.12, 0.96),
        outline_px=7.0,
        shadow_rgba=(0.0, 0.0, 0.0, 0.72),
        shadow_offset=(0.0, -4.0),
        shadow_blur=12.0,
        align="center", valign="center",
    )
    ftr = render_text_layer(
        "লণ্ঠন গলি • পর্ব ১",
        width=1080, height=1920,
        box=(180, 1580, 720, 110),
        font_size=46.0,
        fill_rgba=(1.0, 0.98, 0.92, 1.0),
        outline_rgba=(0.06, 0.14, 0.18, 0.95),
        outline_px=4.0,
        pill_rgba=(0.08, 0.34, 0.34, 0.85),
        pill_pad=(28, 12),
        pill_radius=22.0,
        align="center", valign="center",
    )
    Image.alpha_composite(hdr, ftr).save(header_png)

    # Smart portrait reframe filter: warm blurred full-bleed background + crisp 4:3-cropped center-focused foreground
    # (1080x1020 window) so BOTH children's faces, eyes, ears, Milo, and the creeping hamper stay 100% uncropped!
    vf_portrait = (
        "[0:v]split=2[bg][fg];"
        "[bg]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,gblur=sigma=28,eq=brightness=-0.16[bgb];"
        "[fg]crop=1350:1080:(iw-1350)/2:0,scale=1080:864:flags=lanczos[fgc];"
        "[bgb][fgc]overlay=0:(H-h)/2[base];"
        "[base][1:v]overlay=0:0[outv]"
    )

    clip_a = tmp_t / "clip_a.mp4"
    subprocess.run([
        ffmpeg, "-y", "-loglevel", "error", "-ss", "0", "-t", f"{s1_end:.3f}", "-i", str(master_mp4),
        "-i", str(header_png), "-filter_complex", vf_portrait, "-map", "[outv]", "-map", "0:a",
        "-c:v", "libx264", "-crf", "17", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-ar", "24000", "-ac", "1",
        str(clip_a),
    ], check=True)

    clip_b = tmp_t / "clip_b.mp4"
    subprocess.run([
        ffmpeg, "-y", "-loglevel", "error", "-ss", f"{s4_clip_start:.3f}", "-t", f"{s4_clip_dur:.3f}", "-i", str(master_mp4),
        "-i", str(header_png), "-filter_complex", vf_portrait, "-map", "[outv]", "-map", "0:a",
        "-c:v", "libx264", "-crf", "17", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-ar", "24000", "-ac", "1",
        str(clip_b),
    ], check=True)

    # Clip C: 2.5s portrait hook end card (before revealing any wheels!)
    card_im = render_card_image("বাক্সটা হাঁটে?", "লণ্ঠন গলি • পুরো পর্ব দেখুন", width=1080, height=1920)
    card_png = tmp_t / "card.png"
    card_im.save(card_png)
    clip_c = tmp_t / "clip_c.mp4"
    subprocess.run([
        ffmpeg, "-y", "-loglevel", "error", "-loop", "1", "-framerate", "24", "-t", "2.5", "-i", str(card_png),
        "-f", "lavfi", "-t", "2.5", "-i", "anullsrc=r=24000:cl=mono",
        "-c:v", "libx264", "-crf", "17", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest",
        str(clip_c),
    ], check=True)

    concat_txt = tmp_t / "list.txt"
    concat_txt.write_text(f"file '{clip_a}'\nfile '{clip_b}'\nfile '{clip_c}'\n", encoding="utf-8")
    teaser_mp4 = out_dir / "Teaser_9x16.mp4"
    subprocess.run([
        ffmpeg, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(concat_txt),
        "-c:v", "libx264", "-crf", "17", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
        "-movflags", "+faststart", str(teaser_mp4),
    ], check=True)
    shutil.rmtree(tmp_t)
    print(f"Saved 9:16 teaser: {teaser_mp4}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("episode", default="iftar_cart")
    ap.add_argument("--mode", choices=["build", "storyboard", "tests", "review", "master", "extras"], required=True)
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--spp", type=int, default=8)
    args = ap.parse_args()

    if args.mode == "build":
        cmd_build(args.episode, args.workers)
    elif args.mode == "storyboard":
        cmd_storyboard(args.episode, args.workers)
    elif args.mode == "tests":
        cmd_tests(args.episode)
    elif args.mode in ("review", "master"):
        cmd_render(args.episode, args.mode, args.workers, args.spp)
    elif args.mode == "extras":
        cmd_extras(args.episode)


if __name__ == "__main__":
    main()
