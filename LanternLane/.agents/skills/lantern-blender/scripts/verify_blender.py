#!/usr/bin/env python3
"""Verify Blender installation, Apple Silicon Metal/EEVEE Next support, and Lantern Lane episode checks."""
import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[4]


def find_blender() -> str:
    candidates = [
        os.getenv("BLENDER"),
        str(BASE / ".tools" / "Blender.app" / "Contents" / "MacOS" / "Blender"),
        "/Applications/Blender.app/Contents/MacOS/Blender",
        shutil.which("blender"),
    ]
    for c in candidates:
        if c and Path(c).is_file():
            return c
    raise SystemExit("Blender not found. Set BLENDER or install into LanternLane/.tools/Blender.app.")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", default="")
    ap.add_argument("--probe-devices", action="store_true")
    args = ap.parse_args()

    blender = find_blender()
    print(f"Blender binary: {blender}")
    ver = subprocess.check_output([blender, "--version"], text=True).splitlines()[0]
    print(f"Blender version: {ver}")

    env = os.environ.copy()
    env["BLENDER"] = blender

    for reg in ("hello", "wallet"):
        print(f"Regression check: {reg}")
        subprocess.run([sys.executable, str(BASE / "lantern.py"), "check", reg], cwd=BASE, env=env, check=True)

    if args.probe_devices:
        code = (
            "import bpy; s=bpy.context.scene; s.render.engine='CYCLES'; "
            "p=bpy.context.preferences.addons['cycles'].preferences; "
            "p.compute_device_type='METAL'; p.get_devices(); "
            "print('Devices:', [(d.name, d.type, d.use) for d in p.devices]); "
            "print('Cycles denoisers:', [e.identifier for e in s.cycles.bl_rna.properties['denoiser'].enum_items])"
        )
        subprocess.run([blender, "-b", "--python-expr", code], check=True)

    if args.episode:
        master = BASE / "episodes" / f"{args.episode}_master.json"
        if master.exists():
            m = json.loads(master.read_text(encoding="utf-8"))
            for seq_id in m.get("sequences", []):
                print(f"Checking sequence: {seq_id}")
                subprocess.run([sys.executable, str(BASE / "lantern.py"), "check", seq_id], cwd=BASE, env=env, check=True)
        else:
            subprocess.run([sys.executable, str(BASE / "lantern.py"), "check", args.episode], cwd=BASE, env=env, check=True)

    print("verify_blender: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
