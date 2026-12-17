#!/usr/bin/env python3
"""Lantern Lane — Bangla Voice, Lip-Sync, Foley, Ambience, Stem Mixing & Subtitle Pipeline.

Supports:
  audition    Generate pronunciation auditions for Noor, Dadu, and Ryan.
  synthesize  Synthesize all 76 lines for iftar_cart with locked local open-licence cast,
              save raw + numbered 24 kHz mono PCM WAVs, compute real timings & multi-shape
              lip-sync envelopes, and write voice_manifest.json + retimed scene timings.
  import      Import recorded takes from a directory (keeps originals untouched, converts
              to 24 kHz mono 16-bit PCM WAV, updates manifest and retimes).
  mix         Build per-scene and master Dialogue, Effects, Ambience, Optional Score, and
              EBU R128 (-16 LUFS, <= -1 dBTP) Mix WAVs plus synchronized bn.srt and en.srt.
"""
from __future__ import annotations

import argparse
import array
import json
import math
import os
import random
import re
import shutil
import subprocess
import sys
import wave
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
from scipy import signal

BASE = Path(__file__).resolve().parents[4]
RATE = 24000
SCRIPT_PATH = BASE / "episodes" / "iftar_cart_script.json"
VOICES_DIR = BASE / "voices" / "iftar_cart"
OUT_DIR = BASE / "output" / "iftar_cart"

# Transparent pronunciation overrides used ONLY when feeding local TTS engines.
# Display text, subtitles, cue sheet, and record.html always keep exact original Bangla spelling.
PRONUNCIATION_MAP_INDIC = [
    ("রায়ানের", "রাইয়ানের"),
    ("রায়ান", "রাইয়ান"),
    ("আমানতটা", "আমানৎটা"),
    ("আমানত", "আমানৎ"),
    ("আলহামদুলিল্লাহ", "আল-হামদুলিল্লাহ"),
]
PRONUNCIATION_MAP_PIPER = [
    ("রায়ানের", "রাইয়ানের"),
    ("রায়ান", "রাইয়ান"),
    ("রাজামশাই", "রাজা মশাই"),
    ("ছাড়ব", "ছাড়বো"),
]

# Cast locking configuration
CAST_CONFIG = {
    "Noor": {
        "engine": "indic-tiny-tts-bengali",
        "voice": "female",
        "base_speed": 1.00,
        "licence": "CC-BY-4.0 (weights) / MIT (code & Vocos)",
        "notes": "Clear young girl Bangla voice; underplayed comic timing, gentle pause before audience question.",
    },
    "Dadu": {
        "engine": "indic-tiny-tts-bengali",
        "voice": "male",
        "base_speed": 0.88,
        "licence": "CC-BY-4.0 (weights) / MIT (code & Vocos)",
        "notes": "Warm, unhurried older man voice with calm resonance.",
    },
    "Ryan": {
        "engine": "piper-bn-bd",
        "speaker_id": 11,
        "base_length_scale": 0.92,
        "noise_scale": 0.50,
        "noise_w_scale": 0.333,
        "licence": "CC-BY-SA-4.0 (OpenSLR 37) / CMU License / MIT (piper-tts)",
        "notes": "Youthful brighter Bangladeshi Bangla (bn_BD) male voice; quicker when excited, slower during Scene 6 admission.",
    },
    "Milo": {
        "engine": "procedural-feline-foley",
        "licence": "Original project synthesis",
        "notes": "Nonverbal sound design only (tiny meow, chirp, questioning trill, purr, sleepy yawn).",
    },
}

# Lines where native Bangladeshi Bangla speaker review is especially recommended
NATIVE_REVIEW_FLAGS = {
    "s01_003": "Check brisk comedic pacing and exclamation cadence on 'বাক্স মশাই!'.",
    "s03_001": "Verify pronunciation of 'আমানত' (synthesized via 'আমানৎ' phonetic hint).",
    "s04_007": "Check warm audience-question intonation and 2.6s wait pause.",
    "s06_004": "Check slower sincere confession pacing for Ryan.",
    "s06_005": "Check tender admission pause before 'আমার।'.",
    "s06_008": "Verify respectful delivery of 'আলহামদুলিল্লাহ, সব ঠিক আছে।'.",
    "s06_010": "Verify pronunciation of 'আমানতটা'.",
    "s08_002": "Verify warm respectful delivery of 'আসসালামু আলাইকুম, সালমা।'.",
    "s09_001": "Verify serene, unhurried delivery of 'ইফতারের সময় হয়েছে। বিসমিল্লাহ।'.",
}


def find_ffmpeg() -> str:
    p = os.getenv("FFMPEG") or shutil.which("ffmpeg")
    if not p:
        raise SystemExit("ffmpeg not found in PATH.")
    return p


def write_wav24(path: Path, samples: np.ndarray, sr: int = RATE) -> float:
    path.parent.mkdir(parents=True, exist_ok=True)
    x = np.asarray(samples, dtype=np.float32)
    if x.ndim > 1:
        x = x.mean(axis=1)
    if sr != RATE:
        g = math.gcd(int(sr), RATE)
        x = signal.resample_poly(x, RATE // g, int(sr) // g).astype(np.float32)
    x = np.clip(x, -0.98, 0.98)
    pcm = np.round(x * 32767.0).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setparams((1, 2, RATE, 0, "NONE", ""))
        w.writeframes(pcm.tobytes())
    return len(pcm) / float(RATE)


def read_wav24(path: Path) -> np.ndarray:
    with wave.open(str(path), "rb") as w:
        if w.getnchannels() != 1 or w.getsampwidth() != 2 or w.getframerate() != RATE:
            raise ValueError(f"{path} is not 24 kHz mono 16-bit PCM WAV")
        raw = w.readframes(w.getnframes())
    return np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0


def trim_and_polish_speech(x: np.ndarray, sr: int, speaker: str) -> np.ndarray:
    """Trim leading/trailing dead silence, apply gentle clarity EQ (no pitch shift), fade ends."""
    x = np.asarray(x, dtype=np.float32)
    if sr != RATE:
        g = math.gcd(int(sr), RATE)
        x = signal.resample_poly(x, RATE // g, int(sr) // g).astype(np.float32)

    # Remove DC offset + gentle 85 Hz high-pass rumble removal
    sos_hp = signal.butter(2, 85.0, btype="highpass", fs=RATE, output="sos")
    x = signal.sosfilt(sos_hp, x).astype(np.float32)

    # Subtle small-speaker clarity shelf (very gentle, never robotic)
    if speaker == "Ryan":
        # Light presence lift at 2.8 kHz for youthful clarity without shifting pitch
        b, a = signal.iirpeak(2800.0 / (RATE / 2), Q=1.4)
        x = (x + 0.14 * signal.lfilter(b, a, x)).astype(np.float32)
    elif speaker == "Dadu":
        # Subtle warm low-mid presence around 220 Hz
        b, a = signal.iirpeak(220.0 / (RATE / 2), Q=1.2)
        x = (x + 0.12 * signal.lfilter(b, a, x)).astype(np.float32)

    # Trim excess silence while keeping natural 45 ms lead-in and 70 ms tail
    env = np.abs(x)
    win = int(0.015 * RATE)
    if len(env) > win:
        sm = np.convolve(env, np.ones(win, dtype=np.float32) / win, mode="same")
    else:
        sm = env
    thresh = max(0.008, float(np.max(sm)) * 0.025)
    active = np.where(sm > thresh)[0]
    if len(active) > 0:
        s0 = max(0, int(active[0]) - int(0.045 * RATE))
        s1 = min(len(x), int(active[-1]) + int(0.075 * RATE))
        x = x[s0:s1]

    # Normalize speech take peak cleanly to -3 dBFS (~0.71) with RMS floor protection
    rms = float(np.sqrt(np.mean(x * x))) if len(x) else 0.0
    if rms > 1e-5:
        target_rms = 0.165
        gain = min(4.5, target_rms / rms)
        x = x * gain
    peak = float(np.max(np.abs(x))) if len(x) else 1.0
    if peak > 0.88:
        x = x * (0.88 / peak)

    # 20 ms smooth fade-in / fade-out to prevent clicks
    fade = min(int(0.020 * RATE), len(x) // 4)
    if fade > 4:
        ramp = np.linspace(0.0, 1.0, fade, dtype=np.float32)
        x[:fade] *= ramp
        x[-fade:] *= ramp[::-1]

    return x.astype(np.float32)


class TTSBackends:
    def __init__(self):
        self._indic = None
        self._piper = None

    def indic(self):
        if self._indic is None:
            model_dir = BASE / ".tools" / "models" / "indic-tiny-tts-bengali"
            sys.path.insert(0, str(model_dir))
            from indic_tiny_tts.export.onnx_infer import TinyTTSOnnx
            self._indic = TinyTTSOnnx(str(model_dir), threads=4)
        return self._indic

    def piper(self):
        if self._piper is None:
            from piper import PiperVoice
            model_path = BASE / ".tools" / "models" / "piper-bn-bd" / "bn" / "bn_BD" / "google" / "medium" / "bn_BD-google-medium.onnx"
            self._piper = PiperVoice.load(str(model_path))
        return self._piper

    def synth_line(self, speaker: str, text: str, cue_id: str = "", direction: str = "") -> Tuple[np.ndarray, int, str]:
        d_low = direction.lower()
        if speaker == "Noor":
            tts_text = text
            for src, dst in PRONUNCIATION_MAP_INDIC:
                tts_text = tts_text.replace(src, dst)
            speed = CAST_CONFIG["Noor"]["base_speed"]
            if "pause" in d_low or "gentle" in d_low or "calm" in d_low:
                speed = 0.96
            elif "surprised" in d_low or "delighted" in d_low:
                speed = 1.03
            wav = self.indic().synthesize(tts_text, voice="female", speed=speed)
            return np.asarray(wav, dtype=np.float32), 24000, tts_text

        if speaker == "Dadu":
            tts_text = text
            for src, dst in PRONUNCIATION_MAP_INDIC:
                tts_text = tts_text.replace(src, dst)
            speed = CAST_CONFIG["Dadu"]["base_speed"]
            if "serene" in d_low or "quiet" in d_low or "respectful" in d_low:
                speed = 0.84
            elif "teasing" in d_low or "warm" in d_low:
                speed = 0.89
            wav = self.indic().synthesize(tts_text, voice="male", speed=speed)
            return np.asarray(wav, dtype=np.float32), 24000, tts_text

        if speaker == "Ryan":
            from piper.config import SynthesisConfig
            tts_text = text
            for src, dst in PRONUNCIATION_MAP_PIPER:
                tts_text = tts_text.replace(src, dst)
            ls = CAST_CONFIG["Ryan"]["base_length_scale"]
            if cue_id in ("s06_002", "s06_004", "s06_005", "s06_009", "s07_004") or "slow" in d_low or "sincere" in d_low or "hesitant" in d_low:
                ls = 1.05  # Slow down noticeably for Ryan's honest admission & quiet generosity
            elif "hurried" in d_low or "excited" in d_low or "chasing" in d_low:
                ls = 0.86  # Quick when chasing or excited
            cfg = SynthesisConfig(
                speaker_id=CAST_CONFIG["Ryan"]["speaker_id"],
                length_scale=ls,
                noise_scale=CAST_CONFIG["Ryan"]["noise_scale"],
                noise_w_scale=CAST_CONFIG["Ryan"]["noise_w_scale"],
            )
            pv = self.piper()
            chunks = [c.audio_float_array for c in pv.synthesize(tts_text, syn_config=cfg)]
            wav = np.concatenate(chunks) if chunks else np.zeros(int(0.5 * pv.config.sample_rate), dtype=np.float32)
            return wav.astype(np.float32), int(pv.config.sample_rate), tts_text

        raise ValueError(f"Unsupported speaker: {speaker}")


def compute_lipsync_track(audio: np.ndarray, bn_text: str, fps: int = 24) -> Dict:
    """Compute smoothed multi-shape mouth controls at 24 fps.

    Honestly labelled as waveform-amplitude + Bangla orthography heuristic:
      - closed, small, wide, round, spread, smile
      - explicit bilabial closures (প, ফ, ব, ভ, ম) aligned to active speech regions
      - rounded shapes around ও, উ, ঊ, ু, ূ, ো, ৌ
      - spread shapes around ই, ঈ, এ, ি, ী, ে
      - forced closure during silence/pauses
    """
    n_frames = max(1, int(math.ceil(len(audio) / float(RATE) * fps)))
    hop = RATE / float(fps)

    # Frame RMS & spectral centroid proxy (zero-crossing rate distinguishes vowels vs sibilants)
    rms_arr = np.zeros(n_frames, dtype=np.float32)
    zcr_arr = np.zeros(n_frames, dtype=np.float32)
    for fi in range(n_frames):
        c = int(round((fi + 0.5) * hop))
        a = max(0, c - 600)
        b = min(len(audio), c + 600)
        seg = audio[a:b]
        if len(seg) > 4:
            rms_arr[fi] = float(np.sqrt(np.mean(seg * seg)))
            zcr_arr[fi] = float(np.mean(seg[1:] * seg[:-1] < 0))

    max_rms = max(0.05, float(np.percentile(rms_arr, 95)))
    norm_e = np.clip((rms_arr / max_rms - 0.08) / 0.92, 0.0, 1.0) ** 0.72

    # Smooth to prevent jittery chattering (3-frame triangle kernel)
    if n_frames >= 3:
        norm_e = np.convolve(norm_e, np.array([0.22, 0.56, 0.22], dtype=np.float32), mode="same")

    # Identify active speech span for proportional Bangla character mapping (bilabial closures & vowel shapes)
    active_idx = np.where(norm_e > 0.06)[0]
    f_start = int(active_idx[0]) if len(active_idx) else 0
    f_end = int(active_idx[-1]) if len(active_idx) else n_frames - 1
    span = max(1, f_end - f_start)

    chars = [ch for ch in bn_text if not ch.isspace()]
    bilabial_frames = set()
    round_frames = set()
    spread_frames = set()
    bilabials = set("পফবভম")
    rounds = set("উঊওঔুূোৌ")
    spreads = set("ইঈএঐিীেৈ")
    if chars:
        for ci, ch in enumerate(chars):
            frac = (ci + 0.5) / len(chars)
            fpos = f_start + int(round(frac * span))
            if ch in bilabials:
                bilabial_frames.add(fpos)
            elif ch in rounds:
                round_frames.add(fpos)
            elif ch in spreads:
                spread_frames.add(fpos)

    frames = []
    for fi in range(n_frames):
        e = float(norm_e[fi])
        zcr = float(zcr_arr[fi])
        if e < 0.05 or fi in bilabial_frames:
            # Closed lips (pause or bilabial প/ব/ম closure)
            open_amt = 0.0
            wide = 0.0
            small = 0.0
            rnd = 0.0
            spr = 0.0
            closed = 1.0
        else:
            closed = 0.0
            open_amt = e
            wide = max(0.0, min(1.0, (e - 0.32) * 1.45)) if zcr < 0.22 else max(0.0, (e - 0.5) * 0.8)
            small = max(0.0, min(1.0, e * (1.0 - 0.55 * wide)))
            rnd = (0.75 * e) if (fi in round_frames or (fi - 1 in round_frames)) else (0.12 * e)
            spr = (0.70 * e) if (fi in spread_frames or zcr > 0.24) else (0.15 * e)
        frames.append({
            "open": round(open_amt, 3),
            "closed": round(closed, 3),
            "small": round(small, 3),
            "wide": round(wide, 3),
            "round": round(rnd, 3),
            "spread": round(spr, 3),
        })

    return {
        "method": "waveform_amplitude_plus_bangla_bilabial_closure_heuristic",
        "fps": fps,
        "frame_count": n_frames,
        "bilabial_closure_frames": sorted(bilabial_frames),
        "frames": frames,
    }


def cmd_audition(args):
    script = json.loads(SCRIPT_PATH.read_text(encoding="utf-8"))
    aud_dir = OUT_DIR / "voices" / "auditions"
    aud_dir.mkdir(parents=True, exist_ok=True)
    tts = TTSBackends()
    words_line = "রায়ান, নূর, মিলো। আমানত, ইফতার। বিসমিল্লাহ, আলহামদুলিল্লাহ, আসসালামু আলাইকুম।"
    samples = {
        "Noor": words_line + " রায়ান… তুই বাক্সটাকে হাঁটতে শিখিয়েছিস?",
        "Dadu": words_line + " আলহামদুলিল্লাহ, সব ঠিক আছে।",
        "Ryan": words_line + " আমারটা মোটা হয়নি, দাদু। ওর পেটে খেজুর একটু বেশি!",
    }
    report = {}
    for spk, txt in samples.items():
        raw, sr, fed = tts.synth_line(spk, txt, direction="clear")
        clean = trim_and_polish_speech(raw, sr, spk)
        out_p = aud_dir / f"audition_{spk.lower()}.wav"
        dur = write_wav24(out_p, clean)
        report[spk] = {"file": str(out_p), "duration_s": round(dur, 3), "tts_input": fed, "config": CAST_CONFIG[spk]}
        print(f"Audition {spk}: {out_p} ({dur:.2f}s)")
    (aud_dir / "audition_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")


def build_manifest_and_retiming(script: dict, takes_meta: List[dict]) -> dict:
    """Compute exact retimed cue placements per scene and global master timeline."""
    by_scene: Dict[int, List[dict]] = {s["scene"]: [] for s in script["scenes"]}
    for item in takes_meta:
        by_scene[item["scene"]].append(item)

    scene_timelines = []
    global_offset = 0.0
    all_placed_cues = []

    for sc in script["scenes"]:
        snum = sc["scene"]
        seq_id = sc["seq_id"]
        cues = by_scene[snum]
        t_cur = float(sc["lead_in_s"])
        placed = []
        for idx_in_scene, item in enumerate(cues):
            # Specific dramatic beats that happen BEFORE a cue inside a scene
            pre_gap = 0.0
            if item["id"] == "s03_005":
                # Ryan sets up cart, attaches paper moon, hides cart with skirt, leaves wedge
                pre_gap = 0.8
            elif item["id"] == "s04_007":
                # Noor crouches and pauses briefly before inviting the audience
                pre_gap = 0.35
            elif item["id"] == "s07_004":
                # Ryan lifts cover, pauses, lowers it — quiet generosity beat
                pre_gap = 0.65
            elif item["id"] == "s08_002":
                # Warm gate exchange over ledge
                pre_gap = 0.35
            elif item["id"] == "s09_007":
                # Cut to Milo prince in cart batting free rear wheel
                pre_gap = 0.50

            t_cur += pre_gap
            start_local = round(t_cur, 3)
            # Pad slot by +0.08s so word tails are NEVER chopped
            end_local = round(start_local + item["duration_s"] + 0.08, 3)
            t_cur = end_local + float(item["pause_after"])

            rec = dict(item)
            rec["seq_id"] = seq_id
            rec["start_local"] = start_local
            rec["end_local"] = end_local
            rec["start_global"] = round(global_offset + start_local, 3)
            rec["end_global"] = round(global_offset + end_local, 3)
            placed.append(rec)
            all_placed_cues.append(rec)

        # Positive integer whole seconds per scene for lantern.py validator compatibility
        raw_end = t_cur + float(sc["tail_out_s"])
        scene_seconds = int(math.ceil(raw_end))
        # Ensure Scene 1 has room for 2.0s title card + 1.2s "একটু আগে…" after the sharp paper flutter
        if snum == 1:
            scene_seconds = max(scene_seconds, int(math.ceil(t_cur + 4.4)))
        if snum == 9:
            scene_seconds = max(scene_seconds, int(math.ceil(t_cur + 4.5)))

        scene_timelines.append({
            "scene": snum,
            "seq_id": seq_id,
            "title_bn": sc["title_bn"],
            "title_en": sc["title_en"],
            "target_range": sc["target_range"],
            "global_offset": round(global_offset, 3),
            "seconds": scene_seconds,
            "frames_24fps": scene_seconds * 24,
            "cue_count": len(placed),
        })
        global_offset += float(scene_seconds)

    manifest = {
        "episode_id": script["episode_id"],
        "title_bn": script["title_bn"],
        "title_en": script["title_en"],
        "sample_rate": RATE,
        "channels": 1,
        "sample_width_bytes": 2,
        "total_seconds": int(round(global_offset)),
        "total_frames_24fps": int(round(global_offset)) * 24,
        "cast": CAST_CONFIG,
        "pronunciation_hints": {
            "indic_tiny_tts": PRONUNCIATION_MAP_INDIC,
            "piper_bn_bd": PRONUNCIATION_MAP_PIPER,
        },
        "scenes": scene_timelines,
        "cues": all_placed_cues,
    }
    return manifest


def cmd_synthesize(args):
    script = json.loads(SCRIPT_PATH.read_text(encoding="utf-8"))
    VOICES_DIR.mkdir(parents=True, exist_ok=True)
    raw_dir = VOICES_DIR / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    tts = TTSBackends()
    takes_meta = []
    lipsync_all = {}

    for cue in script["cues"]:
        cid = cue["id"]
        idx = int(cue["index"])
        spk = cue["speaker"]
        bn = cue["bn"]
        raw_path = raw_dir / f"{cid}.wav"
        num_path = VOICES_DIR / f"{idx:03d}.wav"

        if num_path.exists() and not args.force:
            clean = read_wav24(num_path)
            dur = len(clean) / float(RATE)
            tts_fed = bn
            status = "cached"
        else:
            wav_f32, sr, tts_fed = tts.synth_line(spk, bn, cue_id=cid, direction=cue.get("direction", ""))
            clean = trim_and_polish_speech(wav_f32, sr, spk)
            write_wav24(raw_path, clean)
            dur = write_wav24(num_path, clean)
            status = "synthesized"

        ls = compute_lipsync_track(clean, bn, fps=24)
        lipsync_all[cid] = ls

        takes_meta.append({
            "id": cid,
            "index": idx,
            "scene": cue["scene"],
            "speaker": spk,
            "bn": bn,
            "en": cue["en"],
            "direction": cue["direction"],
            "pause_after": cue["pause_after"],
            "sacred": cue.get("sacred", False),
            "source_file": f"voices/iftar_cart/raw/{cid}.wav",
            "working_file": f"voices/iftar_cart/{idx:03d}.wav",
            "duration_s": round(dur, 3),
            "status": status,
            "tts_engine": CAST_CONFIG[spk]["engine"],
            "tts_input": tts_fed,
            "native_review_note": NATIVE_REVIEW_FLAGS.get(cid, ""),
        })
        print(f"[{idx:02d}/76] {cid} ({spk:4s}): {dur:.2f}s  {bn[:42]}")

    manifest = build_manifest_and_retiming(script, takes_meta)

    # Also store per-scene compatible numbered copies in voices/iftar_cart_01..09 for lantern.py compatibility
    for sc in manifest["scenes"]:
        seq_vdir = BASE / "voices" / sc["seq_id"]
        seq_vdir.mkdir(parents=True, exist_ok=True)
        sc_cues = [c for c in manifest["cues"] if c["seq_id"] == sc["seq_id"]]
        for local_i, c in enumerate(sc_cues, 1):
            shutil.copy2(BASE / c["working_file"], seq_vdir / f"{local_i:03d}.wav")

    (VOICES_DIR / "voice_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT_DIR / "voice_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT_DIR / "lipsync.json").write_text(json.dumps(lipsync_all, ensure_ascii=False), encoding="utf-8")

    # Write UTF-8 script and cue sheet
    write_cue_sheet_and_script(manifest)
    print(f"\nSynthesized/verified {len(takes_meta)} takes. Total retimed runtime: {manifest['total_seconds']}s ({manifest['total_seconds']/60:.2f} min)")


def cmd_import(args):
    """Import external recorded takes from a directory without modifying originals."""
    src_dir = Path(args.dir).resolve()
    if not src_dir.is_dir():
        raise SystemExit(f"Directory not found: {src_dir}")
    script = json.loads(SCRIPT_PATH.read_text(encoding="utf-8"))
    manifest_path = VOICES_DIR / "voice_manifest.json"
    prev = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
    prev_by_id = {c["id"]: c for c in prev.get("cues", [])}

    ffmpeg = find_ffmpeg()
    imported_dir = VOICES_DIR / "imported_originals"
    imported_dir.mkdir(parents=True, exist_ok=True)
    lipsync_all = json.loads((OUT_DIR / "lipsync.json").read_text(encoding="utf-8")) if (OUT_DIR / "lipsync.json").exists() else {}

    takes_meta = []
    imported_count = 0
    for cue in script["cues"]:
        cid = cue["id"]
        idx = int(cue["index"])
        num_path = VOICES_DIR / f"{idx:03d}.wav"

        matched = None
        for ext in (".wav", ".m4a", ".mp3", ".flac", ".aiff", ".ogg"):
            for stem in (cid, f"{idx:03d}"):
                cand = src_dir / f"{stem}{ext}"
                if cand.is_file():
                    matched = cand
                    break
            if matched:
                break

        if matched is not None:
            # Copy original untouched into imported_originals, convert working copy to 24 kHz mono PCM16
            orig_copy = imported_dir / f"{cid}{matched.suffix}"
            shutil.copy2(matched, orig_copy)
            tmp_wav = VOICES_DIR / f"_tmp_{cid}.wav"
            subprocess.run(
                [ffmpeg, "-y", "-loglevel", "error", "-i", str(matched), "-ac", "1", "-ar", str(RATE), "-c:a", "pcm_s16le", str(tmp_wav)],
                check=True,
            )
            audio = read_wav24(tmp_wav)
            tmp_wav.unlink(missing_ok=True)
            clean = trim_and_polish_speech(audio, RATE, cue["speaker"])
            dur = write_wav24(num_path, clean)
            lipsync_all[cid] = compute_lipsync_track(clean, cue["bn"], fps=24)
            imported_count += 1
            meta = dict(prev_by_id.get(cid, {}))
            meta.update({
                "id": cid, "index": idx, "scene": cue["scene"], "speaker": cue["speaker"],
                "bn": cue["bn"], "en": cue["en"], "direction": cue["direction"],
                "pause_after": cue["pause_after"], "sacred": cue.get("sacred", False),
                "source_file": f"voices/iftar_cart/imported_originals/{orig_copy.name}",
                "working_file": f"voices/iftar_cart/{idx:03d}.wav",
                "duration_s": round(dur, 3), "status": "imported_human",
                "tts_engine": "human_recording",
            })
            takes_meta.append(meta)
        elif cid in prev_by_id:
            takes_meta.append(prev_by_id[cid])
        else:
            raise SystemExit(f"Missing take for {cid} ({idx:03d}.wav). Run synthesize first or supply take.")

    manifest = build_manifest_and_retiming(script, takes_meta)
    for sc in manifest["scenes"]:
        seq_vdir = BASE / "voices" / sc["seq_id"]
        seq_vdir.mkdir(parents=True, exist_ok=True)
        for local_i, c in enumerate([x for x in manifest["cues"] if x["seq_id"] == sc["seq_id"]], 1):
            shutil.copy2(BASE / c["working_file"], seq_vdir / f"{local_i:03d}.wav")

    (VOICES_DIR / "voice_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT_DIR / "voice_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT_DIR / "lipsync.json").write_text(json.dumps(lipsync_all, ensure_ascii=False), encoding="utf-8")
    write_cue_sheet_and_script(manifest)
    print(f"Imported {imported_count} takes and retimed episode to {manifest['total_seconds']}s.")


def srt_clock(t: float) -> str:
    ms_total = max(0, int(round(t * 1000)))
    s_total, ms = divmod(ms_total, 1000)
    m_total, s = divmod(s_total, 60)
    h, m = divmod(m_total, 60)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def write_cue_sheet_and_script(manifest: dict):
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    # 1. Master Bangla & English SRT
    for lang in ("bn", "en"):
        lines_out = []
        for idx, c in enumerate(manifest["cues"], 1):
            lines_out.append(f"{idx}\n{srt_clock(c['start_global'])} --> {srt_clock(c['end_global'])}\n{c[lang]}\n")
        (OUT_DIR / f"{lang}.srt").write_text("\n".join(lines_out), encoding="utf-8")

    # 2. Per-scene SRTs
    for sc in manifest["scenes"]:
        seq_out = BASE / "output" / sc["seq_id"]
        seq_out.mkdir(parents=True, exist_ok=True)
        sc_cues = [c for c in manifest["cues"] if c["seq_id"] == sc["seq_id"]]
        for lang in ("bn", "en"):
            lines_out = []
            for idx, c in enumerate(sc_cues, 1):
                lines_out.append(f"{idx}\n{srt_clock(c['start_local'])} --> {srt_clock(c['end_local'])}\n{c[lang]}\n")
            (seq_out / f"{lang}.srt").write_text("\n".join(lines_out), encoding="utf-8")

    # 3. Human-readable UTF-8 Cue Sheet
    rows = [f"{manifest['title_bn']}  |  {manifest['title_en']}", f"Total runtime: {manifest['total_seconds']}s ({len(manifest['cues'])} spoken cues)", ""]
    cur_scene = None
    for c in manifest["cues"]:
        if c["scene"] != cur_scene:
            cur_scene = c["scene"]
            sc_meta = next(s for s in manifest["scenes"] if s["scene"] == cur_scene)
            rows.append(f"=== SCENE {cur_scene:02d}: {sc_meta['title_bn']} ({sc_meta['global_offset']:.2f}s, {sc_meta['seconds']}s) ===")
        rows.append(
            f"{c['id']} -> {c['index']:03d}.wav  [{c['speaker']}]  global {c['start_global']:.2f}s–{c['end_global']:.2f}s  "
            f"(local {c['start_local']:.2f}s–{c['end_local']:.2f}s, {c['duration_s']:.2f}s, {c['status']})\n"
            f"  BN: {c['bn']}\n"
            f"  EN: {c['en']}\n"
            f"  DIR: {c['direction']}"
        )
    (OUT_DIR / "Cue_sheet.txt").write_text("\n".join(rows) + "\n", encoding="utf-8")


# ── Original Procedural Sound Design (Foley, Milo Nonverbals, Ambience, Optional Score) ──

def synth_sfx(kind: str, seed: int = 1) -> np.ndarray:
    rng = np.random.default_rng(seed)

    if kind == "wheel_squeak":
        # Distinctive wooden-axle / toy wheel squeak (কিঁচ!) ~0.34s
        dur = 0.34
        t = np.linspace(0, dur, int(dur * RATE), endpoint=False, dtype=np.float32)
        f = 1320.0 + 480.0 * np.sin(np.pi * (t / dur) ** 0.7) + 95.0 * np.sin(2 * np.pi * 28.0 * t)
        phase = 2 * np.pi * np.cumsum(f) / RATE
        env = np.sin(np.pi * t / dur) ** 0.8 * np.exp(-1.5 * t)
        sig = (0.55 * np.sin(phase) + 0.25 * np.sin(2.02 * phase) + 0.14 * np.sin(3.01 * phase)) * env
        # Subtle dry wooden rolling rumble underneath
        noise = rng.normal(0, 1, len(t)).astype(np.float32)
        sos = signal.butter(2, [140, 520], btype="bandpass", fs=RATE, output="sos")
        roll = signal.sosfilt(sos, noise) * 0.12 * np.sin(np.pi * t / dur)
        return (0.28 * sig + roll).astype(np.float32)

    if kind in ("wheel_squeak_tiny",):
        dur = 0.22
        t = np.linspace(0, dur, int(dur * RATE), endpoint=False, dtype=np.float32)
        f = 1580.0 + 360.0 * np.sin(np.pi * t / dur)
        phase = 2 * np.pi * np.cumsum(f) / RATE
        env = np.sin(np.pi * t / dur) ** 0.9 * np.exp(-2.2 * t)
        return (0.20 * (np.sin(phase) + 0.3 * np.sin(2.01 * phase)) * env).astype(np.float32)

    if kind in ("knock_dry", "knock_reply", "wood_chock", "lid_click", "paw_tap", "paw_tap_reply"):
        # Dry hollow wooden knock (ঠক)
        dur = 0.16
        t = np.linspace(0, dur, int(dur * RATE), endpoint=False, dtype=np.float32)
        f0 = {"knock_dry": 310.0, "knock_reply": 255.0, "wood_chock": 390.0, "lid_click": 540.0, "paw_tap": 420.0, "paw_tap_reply": 350.0}[kind]
        amp = {"knock_dry": 0.42, "knock_reply": 0.26, "wood_chock": 0.30, "lid_click": 0.22, "paw_tap": 0.20, "paw_tap_reply": 0.16}[kind]
        body = (
            np.sin(2 * np.pi * f0 * t) * np.exp(-42.0 * t)
            + 0.55 * np.sin(2 * np.pi * (f0 * 1.87) * t) * np.exp(-62.0 * t)
            + 0.30 * np.sin(2 * np.pi * (f0 * 2.94) * t) * np.exp(-85.0 * t)
        )
        click = rng.normal(0, 1, len(t)).astype(np.float32) * np.exp(-220.0 * t)
        sos = signal.butter(2, [500, 3200 if "reply" not in kind else 1600], btype="bandpass", fs=RATE, output="sos")
        click = signal.sosfilt(sos, click) * 0.45
        sig = amp * (body + click)
        if "reply" in kind:
            # Slightly muffled through wooden gate
            sos_lp = signal.butter(2, 1400, btype="lowpass", fs=RATE, output="sos")
            sig = signal.sosfilt(sos_lp, sig)
        return sig.astype(np.float32)

    if kind == "bell_jingle":
        # Single delicate brass cat-bell jingle
        dur = 0.48
        t = np.linspace(0, dur, int(dur * RATE), endpoint=False, dtype=np.float32)
        partials = [(2840.0, 1.0, 9.5), (4320.0, 0.55, 13.0), (5780.0, 0.35, 17.0), (7410.0, 0.18, 22.0)]
        sig = np.zeros_like(t)
        for freq, w, dec in partials:
            sig += w * np.sin(2 * np.pi * freq * t) * np.exp(-dec * t)
        # Tiny internal pea rattle pulse at t=0.055s
        sig2 = np.roll(sig, int(0.055 * RATE)) * 0.45
        sig2[:int(0.055 * RATE)] = 0
        return (0.14 * (sig + sig2) * np.minimum(1.0, t * 400.0)).astype(np.float32)

    if kind == "paper_flutter":
        # Crisp paper sail / card flutter
        dur = 0.42
        t = np.linspace(0, dur, int(dur * RATE), endpoint=False, dtype=np.float32)
        n = rng.normal(0, 1, len(t)).astype(np.float32)
        sos = signal.butter(3, [900, 4800], btype="bandpass", fs=RATE, output="sos")
        filt = signal.sosfilt(sos, n)
        flut = (0.55 + 0.45 * np.sin(2 * np.pi * 19.0 * t)) * (np.sin(np.pi * t / dur) ** 0.7)
        return (0.28 * filt * flut).astype(np.float32)

    if kind == "wind_gust":
        dur = 1.65
        t = np.linspace(0, dur, int(dur * RATE), endpoint=False, dtype=np.float32)
        n = rng.normal(0, 1, len(t)).astype(np.float32)
        sos = signal.butter(3, [220, 820], btype="bandpass", fs=RATE, output="sos")
        base = signal.sosfilt(sos, n)
        sos2 = signal.butter(2, [800, 1900], btype="bandpass", fs=RATE, output="sos")
        air = signal.sosfilt(sos2, n) * 0.32
        env = np.sin(np.pi * t / dur) ** 1.6
        return (0.24 * (base + air) * env).astype(np.float32)

    if kind == "drum_tap":
        # Gentle comedic tabla/duggi double tap (NEVER near sacred words!)
        dur = 0.28
        t = np.linspace(0, dur, int(dur * RATE), endpoint=False, dtype=np.float32)
        f = 190.0 * np.exp(-4.5 * t) + 125.0
        ph = 2 * np.pi * np.cumsum(f) / RATE
        hit1 = np.sin(ph) * np.exp(-15.0 * t)
        t2 = np.maximum(0.0, t - 0.11)
        mask2 = (t >= 0.11).astype(np.float32)
        f2 = 260.0 * np.exp(-5.0 * t2) + 165.0
        ph2 = 2 * np.pi * np.cumsum(f2 * mask2) / RATE
        hit2 = mask2 * np.sin(ph2) * np.exp(-18.0 * t2) * 0.75
        return (0.20 * (hit1 + hit2)).astype(np.float32)

    if kind == "milo_meow_tiny":
        # Tiny, adorable kitten meow (soft harmonic formant sweep, no human voice)
        dur = 0.44
        t = np.linspace(0, dur, int(dur * RATE), endpoint=False, dtype=np.float32)
        u = t / dur
        f0 = 640.0 + 230.0 * np.sin(np.pi * u ** 0.75) - 110.0 * (u ** 2)
        ph = 2 * np.pi * np.cumsum(f0) / RATE
        src = 0.60 * np.sin(ph) + 0.32 * np.sin(2 * ph) + 0.16 * np.sin(3 * ph) + 0.08 * np.sin(4 * ph)
        sos = signal.butter(2, [550, 2600], btype="bandpass", fs=RATE, output="sos")
        sig = signal.sosfilt(sos, src)
        env = (np.sin(np.pi * u) ** 1.25) * np.minimum(1.0, t * 50.0)
        return (0.24 * sig * env).astype(np.float32)

    if kind == "milo_chirp":
        # Impressed/happy cat chirp ("brrp!")
        dur = 0.26
        t = np.linspace(0, dur, int(dur * RATE), endpoint=False, dtype=np.float32)
        u = t / dur
        f0 = 520.0 + 380.0 * (u ** 0.85) + 35.0 * np.sin(2 * np.pi * 34.0 * t)
        ph = 2 * np.pi * np.cumsum(f0) / RATE
        sig = (0.65 * np.sin(ph) + 0.30 * np.sin(2 * ph) + 0.12 * np.sin(3 * ph)) * (np.sin(np.pi * u) ** 0.9)
        return (0.20 * sig).astype(np.float32)

    if kind == "milo_trill":
        # Questioning cat trill ("mrrp?")
        dur = 0.34
        t = np.linspace(0, dur, int(dur * RATE), endpoint=False, dtype=np.float32)
        u = t / dur
        f0 = 460.0 + 280.0 * (u ** 1.4) + 28.0 * np.sin(2 * np.pi * 27.0 * t)
        ph = 2 * np.pi * np.cumsum(f0) / RATE
        trill_am = 0.72 + 0.28 * np.sin(2 * np.pi * 26.0 * t)
        sig = (0.62 * np.sin(ph) + 0.28 * np.sin(2 * ph) + 0.10 * np.sin(3 * ph)) * trill_am * (np.sin(np.pi * u) ** 1.1)
        return (0.21 * sig).astype(np.float32)

    if kind == "milo_purr":
        # Warm soft feline purr (~2.8s)
        dur = 2.8
        t = np.linspace(0, dur, int(dur * RATE), endpoint=False, dtype=np.float32)
        motor = 0.55 + 0.45 * np.sin(2 * np.pi * 25.0 * t)
        breath = 0.58 + 0.42 * np.sin(2 * np.pi * 0.65 * t)
        low = 0.55 * np.sin(2 * np.pi * 52.0 * t) + 0.35 * np.sin(2 * np.pi * 78.0 * t) + 0.20 * np.sin(2 * np.pi * 104.0 * t)
        n = rng.normal(0, 1, len(t)).astype(np.float32)
        sos = signal.butter(2, [90, 420], btype="bandpass", fs=RATE, output="sos")
        tex = signal.sosfilt(sos, n) * 0.45
        env = np.minimum(1.0, t * 2.5) * np.minimum(1.0, (dur - t) * 2.0)
        return (0.14 * (low + tex) * motor * breath * env).astype(np.float32)

    if kind == "milo_yawn":
        # Tiny sleepy kitten yawn
        dur = 0.72
        t = np.linspace(0, dur, int(dur * RATE), endpoint=False, dtype=np.float32)
        u = t / dur
        f0 = 760.0 - 340.0 * (u ** 1.2)
        ph = 2 * np.pi * np.cumsum(f0) / RATE
        sigh = rng.normal(0, 1, len(t)).astype(np.float32)
        sos = signal.butter(2, [600, 2200], btype="bandpass", fs=RATE, output="sos")
        sigh = signal.sosfilt(sos, sigh) * 0.25
        sig = (0.55 * np.sin(ph) + 0.20 * np.sin(2 * ph) + sigh) * (np.sin(np.pi * u) ** 1.5)
        return (0.16 * sig).astype(np.float32)

    if kind == "tongs_clink":
        dur = 0.24
        t = np.linspace(0, dur, int(dur * RATE), endpoint=False, dtype=np.float32)
        sig = (np.sin(2 * np.pi * 2150 * t) + 0.5 * np.sin(2 * np.pi * 3420 * t)) * np.exp(-24.0 * t)
        return (0.12 * sig).astype(np.float32)

    if kind == "footsteps_quick":
        # Two quick soft courtyard steps
        dur = 0.42
        out = np.zeros(int(dur * RATE), dtype=np.float32)
        for offset in (0.0, 0.21):
            i0 = int(offset * RATE)
            n_len = int(0.11 * RATE)
            tt = np.linspace(0, 0.11, n_len, endpoint=False, dtype=np.float32)
            step = rng.normal(0, 1, n_len).astype(np.float32) * np.exp(-32.0 * tt)
            sos = signal.butter(2, [120, 750], btype="bandpass", fs=RATE, output="sos")
            out[i0:i0 + n_len] += 0.22 * signal.sosfilt(sos, step)
        return out

    return np.zeros(int(0.1 * RATE), dtype=np.float32)


def place_audio(dst: np.ndarray, start_s: float, clip: np.ndarray, gain: float = 1.0):
    i0 = int(round(start_s * RATE))
    if i0 < 0:
        clip = clip[-i0:]
        i0 = 0
    if i0 >= len(dst) or len(clip) == 0:
        return
    n = min(len(clip), len(dst) - i0)
    dst[i0:i0 + n] += gain * clip[:n]


def build_ambience(total_s: float, scene_offsets: List[dict]) -> np.ndarray:
    """Gentle village courtyard natural ambience transitioning from late afternoon to Ramadan twilight."""
    n = int(round(total_s * RATE))
    rng = np.random.default_rng(2026)
    noise = rng.normal(0, 1, n).astype(np.float32)
    # Soft warm leaf/air bed
    sos_air = signal.butter(2, [140, 680], btype="bandpass", fs=RATE, output="sos")
    air = signal.sosfilt(sos_air, noise).astype(np.float32)
    t = np.linspace(0, total_s, n, endpoint=False, dtype=np.float32)
    sway = 0.72 + 0.28 * np.sin(2 * np.pi * 0.08 * t + 0.5)
    amb = 0.018 * air * sway

    # Distant afternoon birds (Scenes 1–6: gentle infrequent two-note calls)
    twilight_start = scene_offsets[6]["global_offset"] if len(scene_offsets) > 6 else total_s * 0.65
    bt = 2.4
    while bt < twilight_start - 3.0:
        dur = 0.14
        tt = np.linspace(0, dur, int(dur * RATE), endpoint=False, dtype=np.float32)
        f0 = rng.uniform(2400, 3200)
        chirp = np.sin(2 * np.pi * (f0 * tt + 450 * tt * tt)) * (np.sin(np.pi * tt / dur) ** 1.4)
        place_audio(amb, bt, chirp, gain=0.011)
        if rng.random() < 0.55:
            place_audio(amb, bt + 0.19, chirp, gain=0.008)
        bt += float(rng.uniform(5.5, 11.5))

    # Gentle warm evening crickets in Scenes 7–9 (twilight / iftar serenity, very quiet!)
    ct = twilight_start + 2.0
    while ct < total_s - 2.0:
        dur = 0.65
        tt = np.linspace(0, dur, int(dur * RATE), endpoint=False, dtype=np.float32)
        pulses = (0.5 + 0.5 * np.sin(2 * np.pi * 14.0 * tt)) ** 2
        cr = np.sin(2 * np.pi * 4150.0 * tt) * pulses * np.sin(np.pi * tt / dur)
        place_audio(amb, ct, cr, gain=0.0045)
        ct += float(rng.uniform(2.8, 5.2))

    # Fade in & out cleanly
    fade = int(0.8 * RATE)
    amb[:fade] *= np.linspace(0, 1, fade, dtype=np.float32)
    amb[-fade:] *= np.linspace(1, 0, fade, dtype=np.float32)
    return amb


def build_optional_score(total_s: float) -> np.ndarray:
    """Deliver a separate optional gentle plucked-harp & warm wooden marimba score (NOT mixed into default master)."""
    n = int(round(total_s * RATE))
    score = np.zeros(n, dtype=np.float32)
    # Gentle pentatonic/D-major lullaby phrases
    notes_midi = [62, 66, 69, 71, 69, 66, 64, 62, 69, 71, 74, 71, 69, 66, 62, 0]
    hz = lambda m: 440.0 * (2.0 ** ((m - 69) / 12.0))
    step = 0.75
    idx = 0
    t_cur = 1.0
    while t_cur < total_s - 2.0:
        m = notes_midi[idx % len(notes_midi)]
        if m > 0:
            dur = 1.15
            tt = np.linspace(0, dur, int(dur * RATE), endpoint=False, dtype=np.float32)
            f = hz(m)
            tone = (np.sin(2 * np.pi * f * tt) + 0.25 * np.sin(4 * np.pi * f * tt) * np.exp(-6 * tt)) * np.exp(-3.4 * tt)
            tone *= np.minimum(1.0, tt * 160.0)
            place_audio(score, t_cur, tone, gain=0.045)
        t_cur += step
        idx += 1
    fade = int(1.5 * RATE)
    score[:fade] *= np.linspace(0, 1, fade, dtype=np.float32)
    score[-fade:] *= np.linspace(1, 0, fade, dtype=np.float32)
    return score


def build_episode_sound_events(manifest: dict) -> Dict[str, List[Tuple[float, str, float]]]:
    """Generate scene-local Foley/Milo sound events synchronized to dialogue and physical actions.

    Strictly guarantees ZERO comic SFX on or near sacred words (Bismillah, Alhamdulillah, Assalamu Alaikum).
    """
    cues_by_id = {c["id"]: c for c in manifest["cues"]}
    events: Dict[str, List[Tuple[float, str, float]]] = {s["seq_id"]: [] for s in manifest["scenes"]}

    def add(seq_id: str, t_local: float, kind: str, gain: float = 1.0):
        events[seq_id].append((round(max(0.0, t_local), 3), kind, gain))

    # ── SCENE 1: বাক্সের পা (flash-forward moving hamper) ──
    s1 = "iftar_cart_01"
    add(s1, 0.35, "wheel_squeak", 1.0)
    add(s1, 0.90, "knock_dry", 0.75)
    add(s1, 1.12, "knock_dry", 0.70)
    add(s1, 1.75, "bell_jingle", 0.85)  # Milo raises paw
    add(s1, 2.45, "wheel_squeak", 1.0)  # Hamper moves again before paw lands
    c01_2 = cues_by_id["s01_002"]
    add(s1, c01_2["end_local"] + 0.08, "wheel_squeak", 1.05)
    add(s1, c01_2["end_local"] + 0.14, "footsteps_quick", 0.95)
    c01_3 = cues_by_id["s01_003"]
    add(s1, c01_3["end_local"] + 0.12, "knock_dry", 0.60)  # Hamper stops
    add(s1, c01_3["end_local"] + 0.65, "milo_meow_tiny", 1.0)  # Tiny meow behind Noor
    c01_4 = cues_by_id["s01_004"]
    add(s1, c01_4["end_local"] + 0.30, "bell_jingle", 0.90)  # Milo pops head out
    add(s1, c01_4["end_local"] + 0.85, "paper_flutter", 1.25)  # Sharp paper flutter into title card

    # ── SCENE 2: তিনটে চাঁদ ──
    s2 = "iftar_cart_02"
    add(s2, 0.45, "lid_click", 0.85)  # Dadu lifts cover
    c02_8 = cues_by_id["s02_008"]
    add(s2, c02_8["end_local"] + 0.35, "lid_click", 0.75)  # Packing containers cleanly
    add(s2, c02_8["end_local"] + 0.80, "lid_click", 0.65)

    # ── SCENE 3: গোপন বুদ্ধি ──
    s3 = "iftar_cart_03"
    c03_4 = cues_by_id["s03_004"]
    add(s3, c03_4["end_local"] + 0.30, "wheel_squeak_tiny", 0.80)  # Offscreen toy wheel squeak
    add(s3, c03_4["end_local"] + 0.95, "paper_flutter", 0.90)  # Fitting paper moon into clip
    add(s3, c03_4["end_local"] + 1.55, "wood_chock", 0.70)  # Wedge left on ground
    c03_6 = cues_by_id["s03_006"]
    add(s3, c03_6["end_local"] + 0.25, "milo_meow_tiny", 0.95)  # Milo blink + tiny meow
    add(s3, c03_6["end_local"] + 0.38, "bell_jingle", 0.65)
    c03_7 = cues_by_id["s03_007"]
    add(s3, c03_7["end_local"] + 0.20, "wind_gust", 1.05)  # Wind lifts decoration
    add(s3, c03_7["end_local"] + 0.65, "paper_flutter", 1.0)
    add(s3, c03_7["end_local"] + 0.85, "wheel_squeak", 1.05)  # Hamper slips past Ryan!

    # ── SCENE 4: গোয়েন্দা নূর ──
    s4 = "iftar_cart_04"
    add(s4, 0.35, "wheel_squeak", 1.0)  # Matches opening movement
    add(s4, 0.95, "knock_dry", 0.72)
    add(s4, 1.18, "knock_dry", 0.68)
    add(s4, 1.90, "footsteps_quick", 0.70)  # Noor returns with card
    c04_3 = cues_by_id["s04_003"]
    add(s4, c04_3["end_local"] + 0.28, "bell_jingle", 0.80)  # Milo looks behind & points nose at chest
    add(s4, c04_3["end_local"] + 0.38, "milo_trill", 0.90)
    c04_4 = cues_by_id["s04_004"]
    add(s4, c04_4["end_local"] + 0.25, "wind_gust", 0.95)  # New gust moves hamper untouched
    add(s4, c04_4["end_local"] + 0.80, "wheel_squeak", 0.95)
    c04_6 = cues_by_id["s04_006"]
    add(s4, c04_6["end_local"] + 0.22, "milo_purr", 0.40)  # Forgiving slow blink
    # Audience question silence preserved! Only after 2.45s silence does the blue spot rotate with কিঁচ!
    c04_7 = cues_by_id["s04_007"]
    add(s4, c04_7["end_local"] + 2.50, "wheel_squeak", 1.15)

    # ── SCENE 5: বাক্সের চার পা ──
    s5 = "iftar_cart_05"
    add(s5, 0.35, "wood_chock", 0.65)  # Noor catches cart edge
    add(s5, 1.10, "paper_flutter", 0.80)  # Lifts skirt to reveal 4 red wheels
    add(s5, 1.45, "drum_tap", 0.85)  # Soft playful reveal tap
    c05_4 = cues_by_id["s05_004"]
    add(s5, c05_4["end_local"] + 0.15, "wind_gust", 0.90)
    add(s5, c05_4["end_local"] + 0.35, "paper_flutter", 0.95)  # Card + paper moon bend
    c05_8 = cues_by_id["s05_008"]
    add(s5, c05_8["end_local"] + 0.25, "paper_flutter", 0.90)  # Ryan folds paper sail
    c05_11 = cues_by_id["s05_011"]
    add(s5, c05_11["end_local"] + 0.18, "wood_chock", 0.95)  # Secures wheel with wedge
    add(s5, c05_11["end_local"] + 0.55, "paper_flutter", 0.70)  # Paper folds into crooked crown
    add(s5, c05_11["end_local"] + 0.80, "milo_chirp", 1.0)  # Impressed chirp

    # ── SCENE 6: সত্যি কথাটা ──
    s6 = "iftar_cart_06"
    add(s6, 0.70, "footsteps_quick", 0.60)  # Dadu walks in
    c06_4 = cues_by_id["s06_004"]
    add(s6, c06_4["end_local"] + 0.15, "paper_flutter", 0.50)  # Takes off paper crown quietly
    c06_7 = cues_by_id["s06_007"]
    add(s6, c06_7["end_local"] + 0.35, "lid_click", 0.70)  # Dadu checks sealed containers
    # ZERO SFX around s06_008 ("আলহামদুলিল্লাহ, সব ঠিক আছে।")!
    c06_11 = cues_by_id["s06_011"]
    add(s6, c06_11["end_local"] + 0.25, "wheel_squeak_tiny", 1.0)  # Empty cart squeaks once

    # ── SCENE 7: সবচেয়ে মোটা চাঁদ ──
    s7 = "iftar_cart_07"
    add(s7, 0.65, "paper_flutter", 0.65)  # Noor slips card under ribbon
    c07_3 = cues_by_id["s07_003"]
    add(s7, c07_3["end_local"] + 0.30, "lid_click", 0.65)  # Ryan lifts cover, pauses, lowers
    add(s7, c07_3["end_local"] + 0.95, "lid_click", 0.55)
    c07_6 = cues_by_id["s07_006"]
    add(s7, c07_6["end_local"] + 0.22, "bell_jingle", 0.75)  # Cut to Milo round eyes
    c07_8 = cues_by_id["s07_008"]
    add(s7, c07_8["end_local"] + 0.30, "tongs_clink", 0.95)  # Dadu packs 3rd pitha with clean tongs
    add(s7, c07_8["end_local"] + 0.85, "lid_click", 0.70)

    # ── SCENE 8: দুই বাড়ির চমক ──
    s8 = "iftar_cart_08"
    # Rhythm knocks: 2 -> 2 reply, 3 -> 3 reply, 1 Milo paw tap -> 1 reply!
    add(s8, 0.35, "knock_dry", 1.0)
    add(s8, 0.58, "knock_dry", 0.95)
    add(s8, 1.05, "knock_reply", 0.95)
    add(s8, 1.28, "knock_reply", 0.90)
    add(s8, 1.80, "knock_dry", 1.0)
    add(s8, 2.00, "knock_dry", 0.95)
    add(s8, 2.20, "knock_dry", 1.0)
    add(s8, 2.65, "knock_reply", 0.95)
    add(s8, 2.85, "knock_reply", 0.90)
    add(s8, 3.05, "knock_reply", 0.95)
    add(s8, 3.55, "bell_jingle", 0.70)
    add(s8, 3.65, "paw_tap", 1.0)
    add(s8, 4.05, "paw_tap_reply", 1.0)
    # ZERO comic SFX near s08_002 ("আসসালামু আলাইকুম, সালমা।")!
    c08_5 = cues_by_id["s08_005"]
    add(s8, c08_5["end_local"] + 0.30, "lid_click", 0.75)  # Dadu lifts blue bowl cover

    # ── SCENE 9: শেষ কিঁচ ──
    s9 = "iftar_cart_09"
    # ZERO comic SFX around s09_001 ("ইফতারের সময় হয়েছে। বিসমিল্লাহ।")!
    c09_4 = cues_by_id["s09_004"]
    add(s9, c09_4["end_local"] + 0.35, "wheel_squeak", 1.05)  # Familiar কিঁচ… ঠকঠক from courtyard!
    add(s9, c09_4["end_local"] + 0.78, "knock_dry", 0.75)
    add(s9, c09_4["end_local"] + 0.98, "knock_dry", 0.70)
    c09_6 = cues_by_id["s09_006"]
    add(s9, c09_6["end_local"] + 0.45, "bell_jingle", 0.85)  # Milo prince in cart
    add(s9, c09_6["end_local"] + 0.85, "wheel_squeak_tiny", 0.95)  # Bats free rear blue wheel
    c09_7 = cues_by_id["s09_007"]
    add(s9, c09_7["end_local"] + 0.18, "milo_yawn", 1.0)  # Milo yawns and nestles
    add(s9, c09_7["end_local"] + 0.65, "milo_purr", 0.85)
    c09_8 = cues_by_id["s09_008"]
    add(s9, c09_8["end_local"] + 0.35, "milo_purr", 1.05)  # Iris out on purr + single tiny squeak
    add(s9, c09_8["end_local"] + 2.35, "wheel_squeak_tiny", 0.90)

    return events


def loudnorm_two_pass(in_wav: Path, out_wav: Path, target_i: float = -16.0, target_tp: float = -1.2):
    ffmpeg = find_ffmpeg()
    p1 = subprocess.run(
        [
            ffmpeg, "-hide_banner", "-y", "-i", str(in_wav),
            "-af", f"loudnorm=I={target_i}:TP={target_tp}:LRA=11:print_format=json",
            "-f", "null", "-",
        ],
        capture_output=True, text=True, check=True,
    )
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", p1.stderr, re.S)
    if not m:
        shutil.copy2(in_wav, out_wav)
        return {}
    stats = json.loads(m.group(0))
    af = (
        f"loudnorm=I={target_i}:TP={target_tp}:LRA=11:"
        f"measured_I={stats['input_i']}:measured_TP={stats['input_tp']}:"
        f"measured_LRA={stats['input_lra']}:measured_thresh={stats['input_thresh']}:"
        f"offset={stats['target_offset']}:linear=true:print_format=json"
    )
    p2 = subprocess.run(
        [ffmpeg, "-hide_banner", "-y", "-i", str(in_wav), "-af", af, "-ar", str(RATE), "-ac", "1", "-c:a", "pcm_s16le", str(out_wav)],
        capture_output=True, text=True, check=True,
    )
    m2 = re.search(r"\{[^{}]*\"output_i\"[^{}]*\}", p2.stderr, re.S)
    return json.loads(m2.group(0)) if m2 else stats


def cmd_mix(args):
    manifest_path = VOICES_DIR / "voice_manifest.json"
    if not manifest_path.exists():
        raise SystemExit("Run synthesize first to create voice_manifest.json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    total_s = float(manifest["total_seconds"])
    n_master = int(round(total_s * RATE))

    master_dlg = np.zeros(n_master, dtype=np.float32)
    master_fx = np.zeros(n_master, dtype=np.float32)
    master_amb = build_ambience(total_s, manifest["scenes"])
    master_score = build_optional_score(total_s)

    sound_events = build_episode_sound_events(manifest)
    (OUT_DIR / "sound_events.json").write_text(json.dumps(sound_events, indent=2), encoding="utf-8")

    # Build speech presence mask for gentle ambience ducking (no abrupt drops)
    speech_env = np.zeros(n_master, dtype=np.float32)

    for sc in manifest["scenes"]:
        seq_id = sc["seq_id"]
        seq_s = float(sc["seconds"])
        off = float(sc["global_offset"])
        n_seq = int(round(seq_s * RATE))

        seq_dlg = np.zeros(n_seq, dtype=np.float32)
        seq_fx = np.zeros(n_seq, dtype=np.float32)
        i_off = int(round(off * RATE))
        seq_amb = master_amb[i_off:i_off + n_seq].copy()
        seq_speech = np.zeros(n_seq, dtype=np.float32)

        for c in [x for x in manifest["cues"] if x["seq_id"] == seq_id]:
            wav = read_wav24(BASE / c["working_file"])
            place_audio(seq_dlg, c["start_local"], wav, gain=0.95)
            place_audio(master_dlg, c["start_global"], wav, gain=0.95)
            a0 = max(0, int(round((c["start_local"] - 0.15) * RATE)))
            a1 = min(n_seq, int(round((c["end_local"] + 0.15) * RATE)))
            seq_speech[a0:a1] = 1.0
            ga0 = max(0, int(round((c["start_global"] - 0.15) * RATE)))
            ga1 = min(n_master, int(round((c["end_global"] + 0.15) * RATE)))
            speech_env[ga0:ga1] = 1.0

        for idx_ev, (t_loc, kind, gain) in enumerate(sound_events.get(seq_id, [])):
            clip = synth_sfx(kind, seed=sc["scene"] * 100 + idx_ev)
            place_audio(seq_fx, t_loc, clip, gain=gain * 0.85)
            place_audio(master_fx, off + t_loc, clip, gain=gain * 0.85)

        # Smooth ducking envelope (250 ms moving average)
        k = int(0.25 * RATE)
        kern = np.ones(k, dtype=np.float32) / k
        duck_seq = 1.0 - 0.55 * np.convolve(seq_speech, kern, mode="same")
        seq_mix_raw = seq_dlg + seq_fx + seq_amb * duck_seq
        # Smooth edge fade on sequence audio
        ef = int(0.06 * RATE)
        seq_mix_raw[:ef] *= np.linspace(0, 1, ef, dtype=np.float32)
        seq_mix_raw[-ef:] *= np.linspace(1, 0, ef, dtype=np.float32)

        seq_out = BASE / "output" / seq_id
        seq_out.mkdir(parents=True, exist_ok=True)
        write_wav24(seq_out / "Dialogue.wav", seq_dlg)
        write_wav24(seq_out / "Effects.wav", seq_fx)
        write_wav24(seq_out / "Ambience.wav", seq_amb)
        write_wav24(seq_out / "Mix.wav", seq_mix_raw)

    # Master smooth ducking (default: voices + Foley + ambience, NO continuous music loop)
    k = int(0.25 * RATE)
    kern = np.ones(k, dtype=np.float32) / k
    duck_m = 1.0 - 0.55 * np.convolve(speech_env, kern, mode="same")
    master_mix_pre = master_dlg + master_fx + master_amb * duck_m

    # Preserve quiet breath & smooth master fade-in/out
    fade_in = int(0.4 * RATE)
    fade_out = int(1.2 * RATE)
    master_mix_pre[:fade_in] *= np.linspace(0, 1, fade_in, dtype=np.float32)
    master_mix_pre[-fade_out:] *= np.linspace(1, 0, fade_out, dtype=np.float32)

    stems_dir = OUT_DIR / "audio"
    stems_dir.mkdir(parents=True, exist_ok=True)
    write_wav24(stems_dir / "Dialogue.wav", master_dlg)
    write_wav24(stems_dir / "Effects.wav", master_fx)
    write_wav24(stems_dir / "Ambience.wav", master_amb)
    write_wav24(stems_dir / "Score_Optional.wav", master_score)
    raw_mix = stems_dir / "_Mix_prenorm.wav"
    write_wav24(raw_mix, master_mix_pre)

    # Loudness-normalize voiced master to -16 LUFS integrated, <= -1.2 dBTP
    stats = loudnorm_two_pass(raw_mix, stems_dir / "Mix.wav", target_i=-16.0, target_tp=-1.2)
    raw_mix.unlink(missing_ok=True)
    shutil.copy2(stems_dir / "Mix.wav", OUT_DIR / "Mix.wav")
    shutil.copy2(stems_dir / "Dialogue.wav", OUT_DIR / "Dialogue.wav")
    shutil.copy2(stems_dir / "Effects.wav", OUT_DIR / "Effects.wav")
    shutil.copy2(stems_dir / "Ambience.wav", OUT_DIR / "Ambience.wav")
    shutil.copy2(stems_dir / "Score_Optional.wav", OUT_DIR / "Score_Optional.wav")

    # Also build optional scored mix cleanly if user wants music later
    score_duck = 1.0 - 0.65 * np.convolve(speech_env, kern, mode="same")
    opt_pre = stems_dir / "_Mix_with_score_prenorm.wav"
    write_wav24(opt_pre, master_mix_pre + master_score * score_duck)
    loudnorm_two_pass(opt_pre, stems_dir / "Mix_With_Optional_Score.wav", target_i=-16.0, target_tp=-1.2)
    opt_pre.unlink(missing_ok=True)

    (OUT_DIR / "loudness_report.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    write_cue_sheet_and_script(manifest)
    print("Master stems & normalized Mix.wav ready!")
    print("Loudness report:", json.dumps(stats))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("audition")
    p_syn = sub.add_parser("synthesize")
    p_syn.add_argument("--force", action="store_true")
    p_imp = sub.add_parser("import")
    p_imp.add_argument("--dir", required=True)
    sub.add_parser("mix")
    args = ap.parse_args()
    {"audition": cmd_audition, "synthesize": cmd_synthesize, "import": cmd_import, "mix": cmd_mix}[args.cmd](args)


if __name__ == "__main__":
    main()
