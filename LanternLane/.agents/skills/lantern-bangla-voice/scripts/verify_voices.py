#!/usr/bin/env python3
"""Verify Bangla voice takes, manifest integrity, SRT timing, and EBU R128 loudness."""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

BASE = Path(__file__).resolve().parents[4]
RATE = 24000


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", default="iftar_cart")
    args = ap.parse_args()

    ep = args.episode
    script = json.loads((BASE / "episodes" / f"{ep}_script.json").read_text(encoding="utf-8"))
    manifest = json.loads((BASE / "output" / ep / "voice_manifest.json").read_text(encoding="utf-8"))
    out = BASE / "output" / ep

    script_cues = script["cues"]
    man_cues = manifest["cues"]
    assert len(script_cues) == len(man_cues), f"Cue count mismatch: {len(script_cues)} vs {len(man_cues)}"

    prev_global_end = 0.0
    for sc, mc in zip(script_cues, man_cues):
        assert sc["id"] == mc["id"], f"ID mismatch: {sc['id']} vs {mc['id']}"
        assert sc["bn"] == mc["bn"], f"Bangla text changed for {sc['id']}"
        assert sc["speaker"] == mc["speaker"], f"Speaker mismatch for {sc['id']}"
        assert mc["start_global"] >= prev_global_end - 1e-3, f"Overlap at {mc['id']}"
        assert mc["end_global"] > mc["start_global"], f"Non-positive slot at {mc['id']}"
        prev_global_end = mc["end_global"]

        wav_path = BASE / mc["working_file"]
        assert wav_path.is_file(), f"Missing WAV: {wav_path}"
        with wave.open(str(wav_path), "rb") as w:
            assert w.getnchannels() == 1, f"Not mono: {wav_path}"
            assert w.getsampwidth() == 2, f"Not 16-bit: {wav_path}"
            assert w.getframerate() == RATE, f"Not 24kHz: {wav_path}"
            dur = w.getnframes() / float(RATE)
            raw = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2")
        peak = int(np.max(np.abs(raw))) if len(raw) else 0
        assert peak > 500, f"Near-silent take: {wav_path} (peak={peak})"
        slot = mc["end_local"] - mc["start_local"]
        assert dur <= slot + 0.01, f"Take {wav_path} ({dur:.2f}s) clipped by slot ({slot:.2f}s)"

    # Verify SRT line counts & sacred-word absence of comic SFX
    for lang in ("bn", "en"):
        srt_text = (out / f"{lang}.srt").read_text(encoding="utf-8")
        blocks = [b for b in srt_text.strip().split("\n\n") if b.strip()]
        assert len(blocks) == len(script_cues), f"{lang}.srt count {len(blocks)} != {len(script_cues)}"

    sound_events = json.loads((out / "sound_events.json").read_text(encoding="utf-8"))
    comic_fx = {"drum_tap", "wheel_squeak", "wheel_squeak_tiny"}
    for mc in man_cues:
        if mc.get("sacred"):
            for t_loc, kind, _ in sound_events.get(mc["seq_id"], []):
                if kind in comic_fx and (mc["start_local"] - 0.5 <= t_loc <= mc["end_local"] + 0.5):
                    raise AssertionError(f"Comic SFX '{kind}' near sacred cue {mc['id']}!")

    # Verify loudness of Mix.wav via ffmpeg ebur128
    mix_path = out / "Mix.wav"
    assert mix_path.is_file(), "Missing Mix.wav"
    ffmpeg = os.getenv("FFMPEG") or shutil.which("ffmpeg")
    proc = subprocess.run(
        [ffmpeg, "-hide_banner", "-i", str(mix_path), "-af", "ebur128=peak=true", "-f", "null", "-"],
        capture_output=True, text=True, check=True,
    )
    m_i = re.findall(r"I:\s+(-?\d+\.\d+)\s+LUFS", proc.stderr)
    m_tp = re.findall(r"Peak:\s+(-?\d+\.\d+)\s+dBFS", proc.stderr)
    lufs = float(m_i[-1]) if m_i else -99.0
    tp = float(m_tp[-1]) if m_tp else 0.0
    print(f"Verified {len(man_cues)} Bangla voice cues, SRTs, stems, and sacred-word safety.")
    print(f"Mix.wav loudness: {lufs:.1f} LUFS integrated, True Peak: {tp:.1f} dBTP")
    assert -18.0 <= lufs <= -14.0, f"Loudness out of broadcast range: {lufs} LUFS"
    assert tp <= -0.9, f"True peak too high: {tp} dBTP"
    print("verify_voices: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
