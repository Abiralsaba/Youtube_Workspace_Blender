#!/usr/bin/env python3
"""Lantern Lane command line. Preserves legacy hello/wallet episodes and supports v2 multi-scene episodes."""
import argparse
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from studio.sound import generate

BASE = Path(__file__).resolve().parent

LEGACY_HUMAN_ACTIONS = {"nod", "remember", "ask", "point", "down", "dream", "cheer", "show"}
LEGACY_MILO_ACTIONS = {"sniff", "jump"}
LEGACY_PROPS = {"Kite", "Wallet"}
LEGACY_SOUNDS = {"meow", "chime", "pluck", "whoosh"}

V2_HUMAN_ACTIONS = LEGACY_HUMAN_ACTIONS | {
    "idle", "count", "pinch", "steady_lid", "raise_brow", "apologize", "share", "pull_cart",
    "hands_hips", "fold_arms", "crouch", "knock", "tilt_head", "lean_in", "puff_cheeks",
    "remove_crown", "draw_card", "lift_cover", "sip_water", "eat_bite", "carry_hamper",
    "hold_bowl", "inspect", "look_ground", "wave", "tongs_pack", "whisper",
}
V2_MILO_ACTIONS = LEGACY_MILO_ACTIONS | {
    "idle", "crouch_curious", "startled_hop", "sit_proud", "slow_blink", "point_chest",
    "paw_raise", "paw_tap", "round_eyes", "prince_bat", "yawn_sleep", "pop_head",
}
V2_EXPRESSIONS = {
    "neutral", "delight", "curiosity", "puzzlement", "concern",
    "embarrassment", "relief", "suppressed_laugh", "wide_eyed_puff",
}
V2_PROPS = LEGACY_PROPS | {
    "ToyCart", "WoodChock", "YellowHamper", "HamperLid", "HamperSkirtFront",
    "PaperMoonSail", "PaperCrown", "PithaTray", "TrayCover", "RyanPlate", "RyanCover",
    "RyanPitha", "CleanTongs", "NoorCard", "DaduCloth", "KhalaHand", "BlueBowl",
    "BlueBowlLid", "StarPithaNoor", "StarPithaRyan5", "StarPithaRyan4",
    "IftarTableSet", "TrackMarks", "ThirdPithaBox",
}
V2_SOUNDS = LEGACY_SOUNDS | {
    "wheel_squeak", "wheel_squeak_tiny", "knock_dry", "knock_reply", "wood_chock",
    "lid_click", "paw_tap", "paw_tap_reply", "bell_jingle", "paper_flutter",
    "wind_gust", "drum_tap", "milo_meow_tiny", "milo_chirp", "milo_trill",
    "milo_purr", "milo_yawn", "tongs_clink", "footsteps_quick",
}
V2_LIGHTING = {"afternoon_warm", "golden_late", "sunset_amber", "dusk_blue", "blue_twilight"}


def program(name):
    p = os.getenv(name.upper()) or shutil.which(name)
    if not p and name == "blender":
        for cand in (
            BASE / ".tools" / "Blender.app" / "Contents" / "MacOS" / "Blender",
            Path("/Applications/Blender.app/Contents/MacOS/Blender"),
        ):
            if cand.is_file():
                p = str(cand)
                break
    if not p or not Path(p).is_file():
        raise SystemExit(f"Cannot find {name}. Set {name.upper()} to the absolute executable path.")
    return p


def call(cmd):
    print("Running", *cmd, flush=True)
    subprocess.run([str(a) for a in cmd], check=True, cwd=BASE)


def check(e):
    if not re.fullmatch("[a-z][a-z0-9_-]{0,47}", e["id"]):
        raise ValueError("Invalid project id")
    d = e["seconds"]
    if type(d) != int or d < 1:
        raise ValueError("seconds must be a positive integer")
    names = set(e["cast"])
    if not names <= {"Ryan", "Milo", "Noor", "Dadu"}:
        raise ValueError("Unknown cast member")

    v2 = e.get("schema_version", 1) >= 2
    human_acts = V2_HUMAN_ACTIONS if v2 else LEGACY_HUMAN_ACTIONS
    milo_acts = V2_MILO_ACTIONS if v2 else LEGACY_MILO_ACTIONS
    allowed_props = V2_PROPS if v2 else LEGACY_PROPS
    allowed_sounds = V2_SOUNDS if v2 else LEGACY_SOUNDS

    def test(cond, thing):
        if not cond:
            raise ValueError("Check " + str(thing))

    def numbers(seq):
        return all(isinstance(x, (float, int)) and math.isfinite(x) for x in seq)

    if v2:
        test(e.get("lighting", "afternoon_warm") in V2_LIGHTING, e.get("lighting"))

    for v in e["cast"].values():
        test(len(v) == 3 and numbers(v), v)
    test(e["shots"] and e["shots"][0][0] == 0, "Start the camera at 0")
    prev = -1
    for sh in e["shots"]:
        t, n, p, q, f, z = sh[:6]
        test(prev < t < d and len(p) == len(q) == 3 and numbers([t, f, z, *p, *q]) and f >= 1 and 0 <= z < 0.95 and p != q, n)
        prev = t
    prev = 0
    for ln in e["lines"]:
        a, b_t, n, bn, en = ln[:5]
        test(prev <= a < b_t <= d and n in names and n != "Milo" and bn and en, (n, a, b_t))
        prev = b_t
    for act_item in e["actions"]:
        a, b_t, n, act = act_item[:4]
        test(0 <= a < b_t <= d and n in names and act in (milo_acts if n == "Milo" else human_acts), [n, a, act])
    if v2:
        for ex in e.get("expressions", []):
            a, b_t, n, expr = ex[:4]
            test(0 <= a < b_t <= d and n in names and expr in V2_EXPRESSIONS, [n, a, expr])
    for n, track in e["props"].items():
        test(n in allowed_props and track, n)
        prev = -1
        for v in track:
            test(len(v) >= 7 and numbers(v[:7]) and prev < v[0] <= d, v)
            prev = v[0]
    for snd in e.get("sounds", []):
        t, k = snd[:2]
        test(0 <= t < d and k in allowed_sounds, [t, k])
    for n, track in e.get("moves", {}).items():
        test(n in names and track and track[0][0] == 0, n)
        prev = -1
        for v in track:
            test(len(v) == 4 and numbers(v) and prev < v[0] <= d, v)
            prev = v[0]
    for h_item in e.get("holds", []):
        a, b_t, n, side = h_item[:4]
        test(0 <= a < b_t <= d and n in names - {"Milo"} and side in ("L", "R"), [a, b_t, n, side])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("task", choices=["check", "sound", "build", "still", "render", "encode", "doctor", "assets"])
    p.add_argument("episode", nargs="?", default="wallet")
    p.add_argument("--quality", choices=["draft", "hd", "full"], default="draft")
    p.add_argument("--frame", type=int, default=1)
    p.add_argument("--no-music", action="store_true")
    p.add_argument("--manual", action="store_true", help="Render existing output/ID/Manual.blend with current audio. Does not rebuild.")
    p.add_argument("--threads", type=int, default=0)
    a = p.parse_args()
    if a.task == "doctor":
        print("Python", sys.version)
        call([program("blender"), "--version"])
        call([program("ffmpeg"), "-version"])
        return

    def blender(*args):
        cmd = [program("blender"), "-b", *args]
        call(cmd)

    flags = ["-t", str(a.threads), "--python-exit-code", "1", "-P"]
    if a.task == "assets":
        blender(*flags, BASE / "studio/library.py")
        return

    ep = BASE / "episodes" / (a.episode + ".json")
    e = json.loads(ep.read_text(encoding="utf8"))
    check(e)
    if e["id"] != ep.stem:
        raise SystemExit("Episode filename must match id")
    print(e["title"], len(e["shots"]), "shots,", e["seconds"], "seconds", flush=True)
    if a.task == "check":
        return

    v2 = e.get("schema_version", 1) >= 2
    out = BASE / "output" / e["id"]
    blend = out / ("Manual.blend" if a.manual else "Episode.blend")
    build_script = BASE / ("studio/build_v2.py" if v2 else "studio/build.py")

    if a.task != "encode" and not a.manual:
        if not v2:
            generate(e, out, BASE / "voices" / e["id"], not a.no_music)
        if a.task == "sound":
            return
        blender(*flags, build_script, "--", ep)
    if a.task == "build":
        return

    pct, spp, step = {"draft": (30, 4, 3), "hd": (75, 24, 2), "full": (100, 64, 1)}[a.quality]
    if v2:
        pct, spp, step = {"draft": (50, 8, 2), "hd": (75, 12, 1), "full": (100, 12, 1)}[a.quality]
    if a.task == "still":
        if not 1 <= a.frame <= 24 * e["seconds"]:
            raise ValueError("Frame outside episode")
        dest = out / "still"
        dest.mkdir(exist_ok=True)
        (dest / f"{a.frame:05d}.png").unlink(missing_ok=True)
        blender(blend, *flags, BASE / "studio/render.py", "--", dest, 100, 16 if v2 else 48, 1, a.frame, a.frame)
        return

    dest = out / ("frames_" + a.quality + ("_manual" if a.manual else ""))
    if a.task == "render":
        signature = hashlib.sha256()
        deps = [blend] if a.manual else [ep, build_script, BASE / ("studio/world_v2.py" if v2 else "studio/world.py")]
        if (out / "energy.json").exists():
            deps.append(out / "energy.json")
        deps.append(BASE / "studio/render.py")
        for f in deps:
            signature.update(f.read_bytes())
        h = signature.hexdigest()
        sig = dest / "fingerprint"
        if dest.exists() and any(dest.iterdir()) and (not sig.exists() or sig.read_text() != h):
            raise SystemExit("Source changed. Move the previous frame folder out of the way before rendering again: " + str(dest))
        dest.mkdir(exist_ok=True)
        sig.write_text(h)
        blender(blend, *flags, BASE / "studio/render.py", "--", dest, pct, spp, step, 1, 24 * e["seconds"])

    images = [dest / f"{f:05d}.png" for f in range(1, 24 * e["seconds"] + 1, step)]
    for path in images:
        if not path.is_file():
            raise ValueError("Missing frame " + path.name)
    vid = out / (a.quality + ("_manual" if a.manual else "") + ".mp4")
    cmd = [
        program("ffmpeg"), "-loglevel", "error", "-y", "-f", "image2pipe", "-framerate", str(24 // step),
        "-vcodec", "png", "-i", "pipe:0", "-i", out / "Mix.wav", "-i", out / "bn.srt", "-i", out / "en.srt",
        "-map", "0:v", "-map", "1:a", "-map", "2:0", "-map", "3:0",
        "-vf", "hqdn3d=15:12:13:10,nlmeans=s=8:p=5:r=9,scale=960:540:flags=lanczos" if (step == 3 and not v2) else "null",
        "-c:v", "libx264", "-crf", "17", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k",
        "-c:s", "mov_text", "-metadata:s:s:0", "language=ben", "-metadata:s:s:1", "language=eng",
        "-disposition:s:0", "default", "-movflags", "+faststart", vid,
    ]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as proc:
        for path in images:
            with path.open("rb") as stream:
                shutil.copyfileobj(stream, proc.stdin)
        proc.stdin.close()
        if proc.wait():
            raise RuntimeError("FFmpeg failed to encode movie")
    print(vid)


if __name__ == "__main__":
    main()
