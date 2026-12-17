#!/usr/bin/env python3
"""Generate all 9 retimed v2 sequence JSONs (episodes/iftar_cart_01..09.json),
master timeline manifest (episodes/iftar_cart_master.json), and per-shot
continuity audit manifest (output/iftar_cart/continuity_manifest.json)
from the measured voice_manifest.json durations.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

BASE = Path(__file__).resolve().parents[4]
OUT = BASE / "output" / "iftar_cart"
EP_DIR = BASE / "episodes"


def ground_z(x: float, y: float = 0.0) -> float:
    clamped_x = max(-3.0, min(2.6, x))
    return round((2.2 - clamped_x) * 0.022, 4)


def clamp_t(t: float, sec: int, eps: float = 0.05) -> float:
    return round(max(0.0, min(float(sec) - eps, t)), 3)


def clamp_pair(a: float, b: float, sec: int):
    a = max(0.0, min(float(sec) - 0.12, a))
    b = max(a + 0.10, min(float(sec) - 0.02, b))
    return round(a, 3), round(b, 3)


def main():
    manifest = json.loads((OUT / "voice_manifest.json").read_text(encoding="utf-8"))
    sound_events = json.loads((OUT / "sound_events.json").read_text(encoding="utf-8"))
    cues_by_id = {c["id"]: c for c in manifest["cues"]}
    scenes_meta = {s["scene"]: s for s in manifest["scenes"]}

    def cues_for(snum: int):
        return [c for c in manifest["cues"] if c["scene"] == snum]

    def lines_for(snum: int):
        return [[c["start_local"], c["end_local"], c["speaker"], c["bn"], c["en"], c["id"]] for c in cues_for(snum)]

    def sounds_for(seq_id: str, sec: int):
        res = []
        for t_loc, kind, _g in sound_events.get(seq_id, []):
            if 0.0 <= t_loc < sec:
                res.append([round(t_loc, 3), kind])
        return res

    table_x, table_y = -1.65, 0.72
    table_top = round(ground_z(table_x, table_y) + 0.81, 4)

    continuity_shots = []

    def log_shot(snum: int, idx: int, label: str, lighting: str, **state):
        base_state = {
            "shot_id": f"s{snum:02d}_sh{idx:02d}",
            "scene": snum,
            "label": label,
            "lighting": lighting,
            "costumes": "Ryan:teal_panjabi_gold_buttons | Noor:violet_hijab_flower | Dadu:cream_panjabi_glasses_tupi | Milo:orange_cream_muzzle_green_collar_bell",
            "milo_in_hamper": False,
            "milo_touching_food": False,
            "cart_chocked": False,
            "cart_moving": False,
            "hamper_packed": True,
            "hamper_pitha_count": 2,
            "third_pitha_packed": False,
            "yellow_hamper_location": "courtyard",
            "blue_bowl_star_pithas": 0,
            "milo_spins_free_rear_wheel": False,
        }
        base_state.update(state)
        continuity_shots.append(base_state)

    episodes = {}

    # =========================================================================
    # SCENE 1: বাক্সের পা (Flash-forward, sunset_amber — matches Scene 4!)
    # =========================================================================
    sec = scenes_meta[1]["seconds"]
    c1, c2, c3, c4 = cues_by_id["s01_001"], cues_by_id["s01_002"], cues_by_id["s01_003"], cues_by_id["s01_004"]
    t_title = round(c4["end_local"] + 1.05, 3)

    # Cart rolls in: 0.0->1.05 (0.25->0.68), stops 1.05->2.35, rolls 2.35->3.30 (0.68->0.95), rolls faster after c2 (0.95->1.45), stops at woven mat!
    cart1_pts = [
        (0.0, 0.25), (1.05, 0.68), (2.35, 0.68), (3.30, 0.96),
        (c2["end_local"], 0.96), (c3["end_local"] + 0.05, 1.44), (sec, 1.44),
    ]
    cart1_track = [[round(t, 3), x, -0.35, ground_z(x, -0.35), 0, 1.26, 0] for t, x in cart1_pts]
    hamp1_track = [[round(t, 3), x, -0.35, ground_z(x, -0.35) + 0.22, 0, 1.26, 0] for t, x in cart1_pts]
    sail1_track = [[round(t, 3), x - 0.08, -0.10, ground_z(x, -0.35) + 0.24, 0, 4, 0] for t, x in cart1_pts]

    ep1 = {
        "schema_version": 2,
        "episode_root": "iftar_cart",
        "id": "iftar_cart_01",
        "title": "দৃশ্য ১ — বাক্সের পা",
        "seconds": sec,
        "lighting": "sunset_amber",
        "wind_flutter": True,
        "wind_gusts": [[0.0, 1.1, 1.8], [2.3, 3.4, 2.0], [c2["end_local"], c3["end_local"], 2.3]],
        "wheel_start_deg": 10.0,  # Blue spot tucked up under skirt in Scene 1 so wheels stay hidden!
        "cast": {"Ryan": [-0.55, 0.55, 18], "Noor": [1.05, 0.62, -16], "Milo": [1.28, -0.78, -42]},
        "moves": {
            "Ryan": [
                [0.0, -0.55, 0.55, 18],
                [c2["end_local"], -0.55, 0.55, 22],
                [c3["end_local"], 0.25, 0.35, 32],
                [sec, 0.25, 0.35, 15],
            ],
            "Milo": [
                [0.0, 1.28, -0.78, -42],
                [c1["start_local"] - 0.1, 1.28, -0.78, -42],
                [c1["start_local"], 1.75, 0.92, -32],  # Opposite side behind Noor!
                [c4["end_local"] + 0.15, 1.75, 0.92, -32],
                [c4["end_local"] + 0.55, 1.65, 0.38, -22],  # Pops head out cleanly beside Noor!
                [sec, 1.65, 0.38, -22],
            ],
        },
        "shots": [
            [0.0, "Wheel-height creeping box", [0.75, -3.25, 0.52], [0.85, -0.40, 0.48], 44, 0.05, 4.2],
            [round(c1["start_local"] - 0.15, 3), "Two-shot Noor & embarrassed Ryan", [0.25, -4.85, 1.88], [0.25, 0.55, 1.56], 46, 0.04, 4.0],
            [round(c2["end_local"] + 0.02, 3), "Ryan chases runaway box", [0.88, -5.25, 1.72], [0.85, 0.05, 1.24], 40, 0.05, 4.8],
            [round(c3["end_local"] + 0.55, 3), "Milo pops out behind Noor", [1.05, -4.55, 1.78], [1.02, 0.55, 1.42], 46, 0.04, 4.2],
        ],
        "lines": lines_for(1),
        "expressions": [
            [*clamp_pair(c1["start_local"] - 0.2, c2["end_local"] + 0.2, sec), "Noor", "curiosity"],
            [*clamp_pair(c1["start_local"] - 0.2, c3["end_local"] + 0.4, sec), "Ryan", "embarrassment"],
            [*clamp_pair(c3["end_local"] + 0.4, sec, sec), "Noor", "puzzlement"],
            [*clamp_pair(c4["start_local"], sec, sec), "Ryan", "puzzlement"],
        ],
        "actions": [
            [*clamp_pair(1.2, 2.55, sec), "Milo", "paw_raise"],
            [*clamp_pair(0.0, 1.2, sec), "Milo", "crouch_curious"],
            [*clamp_pair(c1["start_local"], c1["end_local"], sec), "Noor", "raise_brow"],
            [*clamp_pair(c1["start_local"], c1["end_local"], sec), "Noor", "point"],
            [*clamp_pair(c2["start_local"], c2["end_local"], sec), "Ryan", "ask"],
            [*clamp_pair(c3["start_local"], c3["end_local"], sec), "Ryan", "point"],
            [*clamp_pair(c4["start_local"], c4["end_local"] + 0.3, sec), "Noor", "ask"],
            [*clamp_pair(c4["end_local"] + 0.1, sec, sec), "Milo", "pop_head"],
        ],
        "looks": [
            [*clamp_pair(c1["start_local"], c2["end_local"], sec), "Ryan", 22, 14],
            [*clamp_pair(c3["end_local"] + 0.6, sec, sec), "Noor", 26, 12],
        ],
        "props": {
            "ToyCart": cart1_track,
            "YellowHamper": hamp1_track,
            "PaperMoonSail": sail1_track,
            "TrackMarks": [[0.0, 0, 0, 0, 0, 0, 0], [sec, 0, 0, 0, 0, 0, 0]],
        },
        "subprops": {
            "HamperSkirtFront": [[0.0, 2, 0, 0], [2.4, 5, 0, 0], [c3["end_local"], 4, 0, 0], [sec, 1, 0, 0]],
        },
        "prop_visibility": {"ThirdPithaBox": [[0.0, False]]},
        "sounds": sounds_for("iftar_cart_01", sec),
        "cards": [
            {"start": t_title, "end": round(t_title + 2.0, 3), "main": "লণ্ঠন গলি", "sub": "ইফতারের বাক্সটা হাঁটছে কেন?"},
            {"start": round(t_title + 2.0, 3), "end": float(sec), "main": "একটু আগে…", "sub": ""},
        ],
    }
    episodes["iftar_cart_01"] = ep1
    log_shot(1, 1, "Wheel-height creeping box", "sunset_amber", cart_moving=True, cart_chocked=False)
    log_shot(1, 2, "Noor & embarrassed Ryan", "sunset_amber", cart_moving=False, cart_chocked=False)
    log_shot(1, 3, "Ryan chases runaway box", "sunset_amber", cart_moving=True, cart_chocked=False)
    log_shot(1, 4, "Milo pops out behind Noor", "sunset_amber", cart_moving=False, cart_chocked=False)

    # =========================================================================
    # SCENE 2: তিনটে চাঁদ (Earlier that afternoon — afternoon_warm!)
    # =========================================================================
    sec = scenes_meta[2]["seconds"]
    s2c = {c["id"]: c for c in cues_for(2)}
    ep2 = {
        "schema_version": 2,
        "episode_root": "iftar_cart",
        "id": "iftar_cart_02",
        "title": "দৃশ্য ২ — তিনটে চাঁদ",
        "seconds": sec,
        "lighting": "afternoon_warm",
        "cast": {
            "Dadu": [-2.68, 1.12, -24],
            "Ryan": [-1.58, 1.52, 0],
            "Noor": [-0.48, 1.12, 24],
            "Milo": [0.68, -0.58, -28],  # Safely away from food table!
        },
        "moves": {
            "Ryan": [
                [0.0, -1.58, 1.52, 0],
                [s2c["s02_005"]["start_local"] - 0.1, -1.58, 1.52, -14],
                [s2c["s02_006"]["start_local"] + 0.4, -1.78, 1.44, -26],  # Leans up close to Dadu's glasses clear of beard!
                [s2c["s02_006"]["end_local"] + 0.1, -1.78, 1.44, -26],
                [s2c["s02_007"]["start_local"] - 0.05, -1.58, 1.52, 0],  # Leans back away!
                [sec, -1.58, 1.52, 0],
            ],
        },
        "shots": [
            [0.0, "Wide veranda & food table", [-1.45, -5.25, 2.18], [-1.55, 0.95, 1.58], 40, 0.04, 4.8],
            [round(s2c["s02_002"]["start_local"] - 0.1, 3), "Insert three moon pithas", [-1.62, -0.65, 1.62], [-1.62, 0.72, table_top + 0.08], 52, 0.05, 4.2],
            [round(s2c["s02_003"]["start_local"] - 0.1, 3), "Ryan tilts head & leans to glasses", [-1.92, -3.75, 2.22], [-2.05, 1.25, 1.98], 48, 0.05, 4.2],
            [round(s2c["s02_007"]["start_local"] - 0.1, 3), "Two-shot Ryan & teasing Noor", [-1.05, -4.15, 2.02], [-1.05, 1.30, 1.78], 48, 0.04, 4.2],
            [round(s2c["s02_009"]["start_local"] - 0.35, 3), "Dadu packs hamper & covers Ryan's pitha", [-1.52, -4.85, 2.15], [-1.58, 0.98, 1.56], 42, 0.04, 4.8],
        ],
        "lines": lines_for(2),
        "expressions": [
            [*clamp_pair(0.0, s2c["s02_003"]["start_local"], sec), "Dadu", "delight"],
            [*clamp_pair(s2c["s02_002"]["start_local"], s2c["s02_003"]["end_local"], sec), "Noor", "delight"],
            [*clamp_pair(s2c["s02_003"]["start_local"], s2c["s02_005"]["end_local"], sec), "Ryan", "curiosity"],
            [*clamp_pair(s2c["s02_004"]["start_local"], s2c["s02_006"]["end_local"], sec), "Dadu", "suppressed_laugh"],
            [*clamp_pair(s2c["s02_007"]["start_local"], s2c["s02_007"]["end_local"], sec), "Ryan", "embarrassment"],
            [*clamp_pair(s2c["s02_008"]["start_local"], s2c["s02_008"]["end_local"] + 0.4, sec), "Noor", "suppressed_laugh"],
            [*clamp_pair(s2c["s02_009"]["start_local"], sec, sec), "Dadu", "relief"],
            [*clamp_pair(s2c["s02_010"]["start_local"], sec, sec), "Ryan", "delight"],
        ],
        "actions": [
            [*clamp_pair(0.2, s2c["s02_001"]["end_local"], sec), "Dadu", "lift_cover"],
            [*clamp_pair(s2c["s02_002"]["start_local"], s2c["s02_002"]["end_local"], sec), "Noor", "show"],
            [*clamp_pair(s2c["s02_003"]["start_local"], s2c["s02_003"]["end_local"] + 0.3, sec), "Ryan", "tilt_head"],
            [*clamp_pair(s2c["s02_005"]["start_local"], s2c["s02_006"]["end_local"], sec), "Ryan", "lean_in"],
            [*clamp_pair(s2c["s02_007"]["start_local"], s2c["s02_007"]["end_local"], sec), "Ryan", "ask"],
            [*clamp_pair(s2c["s02_008"]["start_local"], s2c["s02_008"]["end_local"], sec), "Noor", "ask"],
            [*clamp_pair(s2c["s02_008"]["end_local"], s2c["s02_009"]["end_local"], sec), "Dadu", "steady_lid"],
            [*clamp_pair(s2c["s02_010"]["start_local"], sec, sec), "Ryan", "dream"],
            [*clamp_pair(0.0, sec, sec), "Milo", "sit_proud"],
        ],
        "props": {
            "PithaTray": [
                [0.0, table_x - 0.28, table_y - 0.04, table_top, 0, 0, 0],
                [s2c["s02_008"]["end_local"] + 0.3, table_x - 0.28, table_y - 0.04, table_top, 0, 0, 0],
                [s2c["s02_008"]["end_local"] + 0.4, table_x - 0.28, table_y + 12.0, -5.0, 0, 0, 0],  # Packed neatly into hamper!
            ],
            "RyanPlate": [[0.0, table_x + 0.32, table_y - 0.06, table_top, 0, 0, 0], [sec, table_x + 0.32, table_y - 0.06, table_top, 0, 0, 0]],
            "YellowHamper": [
                [0.0, table_x - 0.28, table_y + 12.0, -5.0, 0, 0, 0],
                [s2c["s02_008"]["end_local"] + 0.32, table_x - 0.28, table_y + 12.0, -5.0, 0, 0, 0],
                [s2c["s02_008"]["end_local"] + 0.36, table_x - 0.22, table_y + 0.02, table_top, 0, 0, 0],
                [sec, table_x - 0.22, table_y + 0.02, table_top, 0, 0, 0],
            ],
        },
        "subprops": {
            "TrayCover": [[0.0, 0, 0, 0.028, 0, 0, 0], [0.85, -0.35, 0.35, 0.22, 0, 0, 0], [sec, -0.35, 0.35, 0.22, 0, 0, 0]],
            "RyanCover": [
                [0.0, 0, 0, 0.022, 0, 0, 0],
                [0.85, 0.28, 0.26, 0.16, 0, 0, 0],  # Lifted to admire Ryan's plump pitha
                [s2c["s02_008"]["end_local"] + 0.2, 0.28, 0.26, 0.16, 0, 0, 0],
                [s2c["s02_008"]["end_local"] + 0.85, 0, 0, 0.022, 0, 0, 0],  # Covered separately again!
                [sec, 0, 0, 0.022, 0, 0, 0],
            ],
            "HamperSkirtFront": [[0.0, 0, 0, 0], [sec, 0, 0, 0]],
        },
        "prop_visibility": {"ThirdPithaBox": [[0.0, False]]},
        "sounds": sounds_for("iftar_cart_02", sec),
    }
    episodes["iftar_cart_02"] = ep2
    log_shot(2, 1, "Wide veranda & food table", "afternoon_warm", hamper_packed=False, hamper_pitha_count=0)
    log_shot(2, 2, "Insert three moon pithas", "afternoon_warm", hamper_packed=False, hamper_pitha_count=0)
    log_shot(2, 3, "Ryan tilts head & leans to glasses", "afternoon_warm", hamper_packed=False, hamper_pitha_count=0)
    log_shot(2, 4, "Two-shot Ryan & teasing Noor", "afternoon_warm", hamper_packed=False, hamper_pitha_count=0)
    log_shot(2, 5, "Dadu packs hamper & covers Ryan's pitha", "afternoon_warm", hamper_packed=True, hamper_pitha_count=2)

    # =========================================================================
    # SCENE 3: গোপন বুদ্ধি (golden_late!)
    # =========================================================================
    sec = scenes_meta[3]["seconds"]
    s3c = {c["id"]: c for c in cues_for(3)}
    t_setup = round(s3c["s03_004"]["end_local"] + 0.65, 3)
    t_roll = round(s3c["s03_007"]["end_local"] + 0.55, 3)

    cart3_x = [
        (0.0, -3.5), (t_setup - 0.05, -3.5), (t_setup, -0.55),
        (t_roll, -0.55), (sec, 0.55),
    ]
    cart3_track = [[round(t, 3), x, -0.35 if x > -2 else 8.0, ground_z(x, -0.35), 0, 1.26, 0] for t, x in cart3_x]
    hamp3_track = [
        [0.0, table_x - 0.22, table_y + 0.02, table_top, 0, 0, 0],
        [t_setup - 0.05, table_x - 0.22, table_y + 0.02, table_top, 0, 0, 0],
        [t_setup, -0.55, -0.35, ground_z(-0.55, -0.35) + 0.22, 0, 1.26, 0],
        [t_roll, -0.55, -0.35, ground_z(-0.55, -0.35) + 0.22, 0, 1.26, 0],
        [sec, 0.55, -0.35, ground_z(0.55, -0.35) + 0.22, 0, 1.26, 0],
    ]
    sail3_track = [
        [0.0, -0.63, 12.0, -5.0, 0, 0, 0],
        [t_setup - 0.05, -0.63, 12.0, -5.0, 0, 0, 0],
        [t_setup, -0.63, -0.10, ground_z(-0.55, -0.35) + 0.24, 0, 2, 0],
        [t_roll, -0.63, -0.10, ground_z(-0.55, -0.35) + 0.24, 0, 4, 0],
        [sec, 0.47, -0.10, ground_z(0.55, -0.35) + 0.24, 0, 10, 0],
    ]

    ep3 = {
        "schema_version": 2,
        "episode_root": "iftar_cart",
        "id": "iftar_cart_03",
        "title": "দৃশ্য ৩ — গোপন বুদ্ধি",
        "seconds": sec,
        "lighting": "golden_late",
        "wind_flutter": True,
        "wind_gusts": [[t_roll - 0.25, sec, 2.4]],
        "wheel_start_deg": 15.0,
        "cast": {
            "Dadu": [-2.68, 1.12, -24],
            "Ryan": [-1.58, 1.52, 0],
            "Noor": [-0.48, 1.12, 24],
            "Milo": [0.35, -0.55, -35],
        },
        "moves": {
            "Dadu": [
                [0.0, -2.68, 1.12, -24],
                [s3c["s03_002"]["end_local"], -2.68, 1.12, -24],
                [s3c["s03_003"]["end_local"], -4.8, 2.1, -95],  # Walks indoors to wash hands
                [sec, -4.8, 2.1, -95],
            ],
            "Noor": [
                [0.0, -0.48, 1.12, 24],
                [s3c["s03_003"]["end_local"], -0.48, 1.12, 24],
                [s3c["s03_004"]["start_local"] + 0.9, -4.6, 1.9, -85],  # Walks indoors to write card
                [sec, -4.6, 1.9, -85],
            ],
            "Ryan": [
                [0.0, -1.58, 1.52, 0],
                [s3c["s03_004"]["end_local"], -1.58, 1.52, 18],
                [t_setup, -1.25, -0.15, 42],  # Steps out beside his toy cart setup!
                [s3c["s03_006"]["start_local"] - 0.1, -1.25, -0.15, 22],
                [sec, -1.25, -0.15, 38],
            ],
        },
        "shots": [
            [0.0, "Dadu entrusts iftar to Ryan", [-1.50, -5.05, 2.18], [-1.60, 1.05, 1.62], 42, 0.04, 4.6],
            [round(s3c["s03_003"]["start_local"] - 0.1, 3), "Noor warns & Ryan gets secret idea", [-1.15, -4.45, 1.98], [-1.18, 1.25, 1.72], 46, 0.05, 4.2],
            [t_setup, "Ryan fits moon sail, leaves wedge on ground", [-0.45, -5.35, 1.78], [-0.50, -0.25, 1.22], 40, 0.04, 4.8],
            [round(s3c["s03_006"]["start_local"] - 0.15, 3), "Ryan whispers to straight-sitting Milo", [-0.52, -4.45, 1.62], [-0.52, -0.25, 1.18], 44, 0.04, 4.2],
            [round(t_roll - 0.25, 3), "Wind lifts sail & box slips away", [-0.15, -5.55, 1.78], [-0.15, -0.25, 1.16], 40, 0.04, 5.0],
        ],
        "lines": lines_for(3),
        "expressions": [
            [*clamp_pair(0.0, s3c["s03_002"]["end_local"], sec), "Dadu", "relief"],
            [*clamp_pair(s3c["s03_002"]["start_local"], s3c["s03_002"]["end_local"], sec), "Ryan", "relief"],
            [*clamp_pair(s3c["s03_004"]["start_local"], s3c["s03_005"]["end_local"], sec), "Ryan", "delight"],
            [*clamp_pair(s3c["s03_006"]["start_local"], s3c["s03_007"]["end_local"], sec), "Ryan", "suppressed_laugh"],
            [*clamp_pair(t_roll, sec, sec), "Ryan", "embarrassment"],
        ],
        "actions": [
            [*clamp_pair(0.0, s3c["s03_001"]["start_local"] + 1.5, sec), "Noor", "steady_lid"],
            [*clamp_pair(s3c["s03_002"]["start_local"], s3c["s03_002"]["end_local"], sec), "Ryan", "nod"],
            [*clamp_pair(s3c["s03_003"]["start_local"], s3c["s03_003"]["end_local"], sec), "Noor", "point"],
            [*clamp_pair(s3c["s03_004"]["start_local"], s3c["s03_004"]["end_local"], sec), "Ryan", "raise_brow"],
            [*clamp_pair(s3c["s03_005"]["start_local"], s3c["s03_005"]["end_local"] + 0.4, sec), "Ryan", "hands_hips"],
            [*clamp_pair(t_setup, s3c["s03_007"]["end_local"], sec), "Milo", "sit_proud"],
            [*clamp_pair(s3c["s03_006"]["end_local"], s3c["s03_007"]["start_local"], sec), "Milo", "slow_blink"],
            [*clamp_pair(s3c["s03_006"]["start_local"], s3c["s03_006"]["end_local"], sec), "Ryan", "lean_in"],
            [*clamp_pair(t_roll, sec, sec), "Ryan", "point"],
            [*clamp_pair(t_roll, sec, sec), "Milo", "crouch_curious"],
        ],
        "looks": [
            [*clamp_pair(s3c["s03_004"]["start_local"] + 1.0, s3c["s03_004"]["end_local"], sec), "Ryan", 32, -16],  # Glances up toward Sami's window!
            [*clamp_pair(t_roll, sec, sec), "Ryan", 36, 12],
        ],
        "props": {
            "RyanPlate": [[0.0, table_x + 0.32, table_y - 0.06, table_top, 0, 0, 0], [sec, table_x + 0.32, table_y - 0.06, table_top, 0, 0, 0]],
            "ToyCart": cart3_track,
            "YellowHamper": hamp3_track,
            "PaperMoonSail": sail3_track,
            "WoodChock": [
                [0.0, -0.22, 12.0, -5.0, 0, 0, 0],
                [t_setup - 0.05, -0.22, 12.0, -5.0, 0, 0, 0],
                [t_setup, -0.18, -0.82, ground_z(-0.18, -0.82), 0, 0, 22],  # Left visibly on ground unexplained!
                [sec, -0.18, -0.82, ground_z(-0.18, -0.82), 0, 0, 22],
            ],
        },
        "subprops": {
            "RyanCover": [[0.0, 0, 0, 0.022, 0, 0, 0], [sec, 0, 0, 0.022, 0, 0, 0]],
            "HamperSkirtFront": [[0.0, 2, 0, 0], [t_roll, 4, 0, 0], [sec, 6, 0, 0]],
        },
        "prop_visibility": {"ThirdPithaBox": [[0.0, False]]},
        "sounds": sounds_for("iftar_cart_03", sec),
    }
    episodes["iftar_cart_03"] = ep3
    log_shot(3, 1, "Dadu entrusts iftar to Ryan", "golden_late", cart_chocked=False, cart_moving=False)
    log_shot(3, 2, "Noor warns & Ryan gets secret idea", "golden_late", cart_chocked=False, cart_moving=False)
    log_shot(3, 3, "Ryan fits moon sail, leaves wedge", "golden_late", cart_chocked=False, cart_moving=False)
    log_shot(3, 4, "Ryan whispers to Milo", "golden_late", cart_chocked=False, cart_moving=False)
    log_shot(3, 5, "Wind lifts sail & box slips away", "golden_late", cart_chocked=False, cart_moving=True)

    # =========================================================================
    # SCENE 4: গোয়েন্দা নূর (sunset_amber — matches Scene 1 flash-forward!)
    # =========================================================================
    sec = scenes_meta[4]["seconds"]
    s4c = {c["id"]: c for c in cues_for(4)}
    t_gust = round(s4c["s04_004"]["end_local"] + 0.50, 3)
    t_clue = round(s4c["s04_007"]["end_local"] + 0.05, 3)
    t_spin = round(s4c["s04_007"]["end_local"] + 2.45, 3)  # Full 2.4s+ audience look before কিঁচ!

    cart4_pts = [
        (0.0, 0.55), (1.35, 1.38),
        (t_gust, 1.38), (t_gust + 0.85, 1.56),  # Rolls a few cm untouched by child or cat!
        (t_spin - 0.05, 1.56), (min(sec - 0.1, t_spin + 0.55), 1.66), (sec, 1.66),
    ]
    cart4_track = [[round(t, 3), x, -0.35, ground_z(x, -0.35), 0, 1.26, 0] for t, x in cart4_pts]
    hamp4_track = [[round(t, 3), x, -0.35, ground_z(x, -0.35) + 0.22, 0, 1.26, 0] for t, x in cart4_pts]
    sail4_track = [[round(t, 3), x - 0.08, -0.10, ground_z(x, -0.35) + 0.24, 0, 5, 0] for t, x in cart4_pts]

    ep4 = {
        "schema_version": 2,
        "episode_root": "iftar_cart",
        "id": "iftar_cart_04",
        "title": "দৃশ্য ৪ — গোয়েন্দা নূর",
        "seconds": sec,
        "lighting": "sunset_amber",
        "wind_flutter": True,
        "wind_gusts": [[0.0, 1.35, 1.8], [t_gust - 0.2, t_gust + 1.0, 2.2], [t_clue, sec, 1.7]],
        "wheel_start_deg": 170.0,  # Lands with BLUE paint mark shining at bottom-front during 2.5s clue!
        "cast": {
            "Ryan": [-0.55, 0.45, 22],
            "Noor": [0.42, 0.48, -14],
            "Milo": [0.05, -0.58, 12],
        },
        "moves": {
            "Noor": [
                [0.0, -1.65, 0.72, 48],
                [2.45, 0.42, 0.48, -14],
                [s4c["s04_006"]["end_local"], 0.42, 0.48, -14],
                [s4c["s04_007"]["start_local"] - 0.08, 0.62, -0.62, 24],  # Crouches at safe distance!
                [sec, 0.62, -0.62, 24],
            ],
            "Milo": [
                [0.0, 0.05, -0.58, 12],
                [s4c["s04_004"]["start_local"] - 0.2, 0.05, -0.58, -16],
                [s4c["s04_004"]["end_local"] + 0.2, 0.35, 0.08, 14],  # Sits right by Noor's feet untouched!
                [sec, 0.35, 0.08, 14],
            ],
        },
        "shots": [
            [0.0, "Match cut creeping hamper onto mat", [0.85, -3.25, 0.54], [1.05, -0.35, 0.48], 44, 0.05, 4.2],
            [round(s4c["s04_001"]["start_local"] - 0.15, 3), "Ground tracks & paw prints two-shot", [-0.05, -4.85, 1.85], [0.05, -0.05, 1.15], 40, 0.04, 4.8],
            [round(s4c["s04_004"]["start_local"] - 0.35, 3), "Milo accused & box moves untouched", [0.42, -5.35, 1.82], [0.48, 0.05, 1.16], 40, 0.04, 4.8],
            [round(s4c["s04_006"]["start_local"] - 0.10, 3), "Ryan apologizes to Milo", [-0.08, -4.45, 1.72], [-0.08, 0.25, 1.38], 44, 0.04, 4.2],
            [round(s4c["s04_007"]["start_local"] - 0.12, 3), "Noor invites the audience", [0.65, -4.45, 1.48], [0.65, -0.55, 1.18], 46, 0.04, 4.2],
            [t_clue, "Audience 2.5s blue-wheel clue insert", [1.35, -2.05, 0.24], [1.36, -0.35, 0.16], 58, 0.04, 5.6],
        ],
        "lines": lines_for(4),
        "expressions": [
            [*clamp_pair(s4c["s04_001"]["start_local"], s4c["s04_003"]["end_local"], sec), "Noor", "curiosity"],
            [*clamp_pair(s4c["s04_002"]["start_local"], s4c["s04_004"]["end_local"], sec), "Ryan", "puzzlement"],
            [*clamp_pair(s4c["s04_005"]["start_local"], s4c["s04_006"]["start_local"], sec), "Noor", "suppressed_laugh"],
            [*clamp_pair(s4c["s04_006"]["start_local"], s4c["s04_007"]["start_local"], sec), "Ryan", "embarrassment"],
            [*clamp_pair(s4c["s04_007"]["start_local"], sec, sec), "Noor", "curiosity"],
        ],
        "actions": [
            [*clamp_pair(s4c["s04_001"]["start_local"], s4c["s04_003"]["end_local"], sec), "Noor", "point"],
            [*clamp_pair(s4c["s04_002"]["start_local"], s4c["s04_003"]["end_local"], sec), "Ryan", "look_ground"],
            [*clamp_pair(s4c["s04_003"]["end_local"], s4c["s04_004"]["end_local"], sec), "Milo", "point_chest"],
            [*clamp_pair(s4c["s04_004"]["start_local"], s4c["s04_004"]["end_local"], sec), "Ryan", "lean_in"],
            [*clamp_pair(s4c["s04_004"]["end_local"], s4c["s04_006"]["start_local"], sec), "Noor", "fold_arms"],
            [*clamp_pair(s4c["s04_004"]["end_local"] + 0.1, sec, sec), "Milo", "sit_proud"],
            [*clamp_pair(s4c["s04_006"]["start_local"], s4c["s04_006"]["end_local"], sec), "Ryan", "apologize"],
            [*clamp_pair(s4c["s04_006"]["end_local"], s4c["s04_007"]["start_local"], sec), "Milo", "slow_blink"],
            [*clamp_pair(s4c["s04_007"]["start_local"], sec, sec), "Noor", "crouch"],
        ],
        "attachments": [
            [0.0, sec, "NoorCard", "Noor", "gripL", [0.0, -0.05, -0.05], [85, 0, 15], 1.0],
        ],
        "props": {
            "ToyCart": cart4_track,
            "YellowHamper": hamp4_track,
            "PaperMoonSail": sail4_track,
            "TrackMarks": [[0.0, 0, 0, 0, 0, 0, 0], [sec, 0, 0, 0, 0, 0, 0]],
            "WoodChock": [[0.0, -0.18, -0.82, ground_z(-0.18, -0.82), 0, 0, 22], [sec, -0.18, -0.82, ground_z(-0.18, -0.82), 0, 0, 22]],
        },
        "subprops": {
            "HamperSkirtFront": [
                [0.0, 2, 0, 0],
                [t_clue - 0.1, 3, 0, 0],
                [t_clue + 0.25, 36, 0, 0],  # Lifts cleanly OUTWARD (+X) to reveal bright blue wheel mark!
                [sec, 36, 0, 0],
            ],
        },
        "prop_visibility": {"ThirdPithaBox": [[0.0, False]]},
        "sounds": sounds_for("iftar_cart_04", sec),
    }
    episodes["iftar_cart_04"] = ep4
    log_shot(4, 1, "Match cut creeping hamper onto mat", "sunset_amber", cart_moving=True, cart_chocked=False)
    log_shot(4, 2, "Ground tracks & paw prints", "sunset_amber", cart_moving=False, cart_chocked=False)
    log_shot(4, 3, "Milo accused & box moves untouched", "sunset_amber", cart_moving=True, cart_chocked=False)
    log_shot(4, 4, "Ryan apologizes to Milo", "sunset_amber", cart_moving=False, cart_chocked=False)
    log_shot(4, 5, "Noor invites audience", "sunset_amber", cart_moving=False, cart_chocked=False)
    log_shot(4, 6, "2.5s blue-wheel clue insert", "sunset_amber", cart_moving=True, cart_chocked=False)

    # =========================================================================
    # SCENE 5: বাক্সের চার পা (sunset_amber!)
    # =========================================================================
    sec = scenes_meta[5]["seconds"]
    s5c = {c["id"]: c for c in cues_for(5)}
    t_fold = round(s5c["s05_008"]["end_local"] + 0.35, 3)
    t_chock = round(s5c["s05_011"]["end_local"] + 0.25, 3)
    cx5, cy5 = 1.55, -0.35
    cz5 = ground_z(cx5, cy5)

    ep5 = {
        "schema_version": 2,
        "episode_root": "iftar_cart",
        "id": "iftar_cart_05",
        "title": "দৃশ্য ৫ — বাক্সের চার পা",
        "seconds": sec,
        "lighting": "sunset_amber",
        "wind_flutter": True,
        "wind_gusts": [[s5c["s05_004"]["end_local"], s5c["s05_008"]["end_local"], 2.5]],
        "wheel_start_deg": 180.0,  # Bright blue paint mark faces clearly out front-bottom!
        "cast": {
            "Ryan": [0.75, 0.35, 22],
            "Noor": [2.20, 0.32, -24],
            "Milo": [0.22, -0.68, 36],
        },
        "shots": [
            [0.0, "Noor lifts skirt revealing 4 red wheels", [1.45, -4.75, 1.48], [1.48, -0.15, 0.98], 42, 0.05, 4.8],
            [round(s5c["s05_004"]["start_local"] - 0.12, 3), "Wind bends card & paper moon sail", [1.45, -5.05, 1.82], [1.48, 0.15, 1.42], 42, 0.04, 4.8],
            [round(s5c["s05_009"]["start_local"] - 0.15, 3), "Ryan spots chock & counts 4 legs", [0.95, -5.05, 1.72], [0.95, -0.10, 1.24], 40, 0.04, 4.8],
            [round(t_chock - 0.15, 3), "Wheel chocked & crooked crown lands on Ryan", [0.88, -4.85, 1.88], [0.82, 0.20, 1.56], 42, 0.04, 4.4],
        ],
        "lines": lines_for(5),
        "expressions": [
            [*clamp_pair(0.0, s5c["s05_001"]["end_local"], sec), "Noor", "delight"],
            [*clamp_pair(s5c["s05_002"]["start_local"], s5c["s05_003"]["end_local"], sec), "Ryan", "embarrassment"],
            [*clamp_pair(s5c["s05_003"]["start_local"], s5c["s05_003"]["end_local"], sec), "Noor", "suppressed_laugh"],
            [*clamp_pair(s5c["s05_004"]["start_local"], s5c["s05_005"]["end_local"], sec), "Ryan", "puzzlement"],
            [*clamp_pair(s5c["s05_005"]["start_local"], s5c["s05_007"]["end_local"], sec), "Noor", "curiosity"],
            [*clamp_pair(s5c["s05_008"]["start_local"], sec, sec), "Ryan", "delight"],
            [*clamp_pair(s5c["s05_010"]["start_local"], sec, sec), "Noor", "delight"],
        ],
        "actions": [
            [*clamp_pair(0.0, s5c["s05_002"]["end_local"], sec), "Ryan", "steady_lid"],
            [*clamp_pair(0.0, s5c["s05_002"]["end_local"], sec), "Noor", "crouch"],
            [*clamp_pair(s5c["s05_004"]["start_local"], s5c["s05_004"]["end_local"], sec), "Ryan", "ask"],
            [*clamp_pair(s5c["s05_005"]["start_local"], s5c["s05_007"]["end_local"], sec), "Noor", "show"],
            [*clamp_pair(s5c["s05_008"]["start_local"], s5c["s05_008"]["end_local"], sec), "Ryan", "cheer"],
            [*clamp_pair(s5c["s05_009"]["start_local"], s5c["s05_009"]["end_local"], sec), "Ryan", "point"],
            [*clamp_pair(s5c["s05_011"]["start_local"], s5c["s05_011"]["end_local"], sec), "Ryan", "count"],
            [*clamp_pair(t_chock, sec, sec), "Milo", "sit_proud"],
        ],
        "attachments": [
            [0.0, sec, "NoorCard", "Noor", "gripL", [0.0, -0.05, -0.05], [85, 18, 12], 1.0],
            [t_chock - 0.10, sec, "PaperCrown", "Ryan", "crownSocket", [0.0, 0.0, -0.02], [4, 14, -8], 1.08],
        ],
        "props": {
            "ToyCart": [[0.0, cx5, cy5, cz5, 0, 1.26, 0], [sec, cx5, cy5, cz5, 0, 1.26, 0]],
            "YellowHamper": [[0.0, cx5, cy5, cz5 + 0.22, 0, 1.26, 0], [sec, cx5, cy5, cz5 + 0.22, 0, 1.26, 0]],
            "PaperMoonSail": [
                [0.0, cx5 - 0.08, cy5 + 0.25, cz5 + 0.24, 0, 6, 0],
                [t_fold - 0.05, cx5 - 0.08, cy5 + 0.25, cz5 + 0.24, 0, 18, 0],
                [t_fold, cx5 - 0.08, 12.0, -5.0, 0, 0, 0],  # Folded away by Ryan!
            ],
            "WoodChock": [
                [0.0, -0.18, -0.82, ground_z(-0.18, -0.82), 0, 0, 22],
                [t_chock - 0.1, -0.18, -0.82, ground_z(-0.18, -0.82), 0, 0, 22],
                [t_chock, cx5 + 0.36, cy5 - 0.31, cz5, 0, 0, 180],  # Wedged firmly under front wheel!
                [sec, cx5 + 0.36, cy5 - 0.31, cz5, 0, 0, 180],
            ],
            "TrackMarks": [[0.0, 0, 0, 0, 0, 0, 0], [sec, 0, 0, 0, 0, 0, 0]],
        },
        "subprops": {
            "HamperSkirtFront": [
                [0.0, 18, 0, 0],
                [1.05, 82, 0, 0],  # Noor lifts skirt wide OUTWARD revealing all 4 red wheels + blue spot!
                [sec, 78, 0, 0],
            ],
        },
        "prop_visibility": {"ThirdPithaBox": [[0.0, False]]},
        "sounds": sounds_for("iftar_cart_05", sec),
    }
    episodes["iftar_cart_05"] = ep5
    log_shot(5, 1, "Noor lifts skirt revealing 4 red wheels", "sunset_amber", cart_chocked=False, cart_moving=False)
    log_shot(5, 2, "Wind bends card & paper moon sail", "sunset_amber", cart_chocked=False, cart_moving=False)
    log_shot(5, 3, "Ryan spots chock & counts 4 legs", "sunset_amber", cart_chocked=False, cart_moving=False)
    log_shot(5, 4, "Wheel chocked & crooked crown on Ryan", "sunset_amber", cart_chocked=True, cart_moving=False)

    # =========================================================================
    # SCENE 6: সত্যি কথাটা (dusk_blue — honest confession & Dadu inspects table!)
    # =========================================================================
    sec = scenes_meta[6]["seconds"]
    s6c = {c["id"]: c for c in cues_for(6)}
    t_off_crown = round(s6c["s06_004"]["end_local"] + 0.05, 3)
    t_check = round(s6c["s06_007"]["end_local"] + 0.15, 3)

    ep6 = {
        "schema_version": 2,
        "episode_root": "iftar_cart",
        "id": "iftar_cart_06",
        "title": "দৃশ্য ৬ — সত্যি কথাটা",
        "seconds": sec,
        "lighting": "dusk_blue",
        "wheel_start_deg": 180.0,
        "cast": {
            "Dadu": [-2.65, 1.05, -26],
            "Ryan": [-0.95, 0.95, 18],
            "Noor": [0.15, 1.02, 24],
            "Milo": [0.85, -0.58, -28],
        },
        "moves": {
            "Dadu": [
                [0.0, -3.45, 1.25, -55],
                [1.65, -2.55, 1.08, -26],
                [sec, -2.55, 1.08, -26],
            ],
        },
        "shots": [
            [0.0, "Dadu enters & notices Ryan's cloudy face", [-1.35, -5.25, 2.15], [-1.45, 0.95, 1.68], 42, 0.04, 4.5],
            [round(s6c["s06_002"]["start_local"] - 0.15, 3), "Ryan removes crown & tells the truth", [-1.62, -4.15, 2.15], [-1.72, 1.02, 1.88], 48, 0.04, 4.2],
            [round(t_check - 0.20, 3), "Dadu checks sealed containers on table", [-1.68, -4.20, 2.08], [-1.70, 0.78, 1.44], 44, 0.04, 4.5],
            [round(s6c["s06_009"]["start_local"] - 0.15, 3), "Dadu warm reassurance & cart squeaks", [-1.25, -5.05, 2.12], [-1.30, 0.95, 1.66], 42, 0.04, 4.5],
        ],
        "lines": lines_for(6),
        "expressions": [
            [*clamp_pair(0.0, s6c["s06_001"]["end_local"], sec), "Dadu", "curiosity"],
            [*clamp_pair(0.0, s6c["s06_006"]["end_local"], sec), "Ryan", "concern"],
            [*clamp_pair(s6c["s06_002"]["start_local"], s6c["s06_007"]["end_local"], sec), "Dadu", "concern"],
            [*clamp_pair(s6c["s06_008"]["start_local"], sec, sec), "Dadu", "relief"],
            [*clamp_pair(s6c["s06_009"]["start_local"], s6c["s06_010"]["end_local"], sec), "Ryan", "relief"],
            [*clamp_pair(s6c["s06_011"]["start_local"], sec, sec), "Ryan", "delight"],
            [*clamp_pair(s6c["s06_011"]["start_local"], sec, sec), "Noor", "suppressed_laugh"],
        ],
        "actions": [
            [*clamp_pair(0.0, s6c["s06_004"]["start_local"], sec), "Ryan", "look_ground"],
            [*clamp_pair(s6c["s06_004"]["start_local"] + 2.8, t_off_crown + 0.5, sec), "Ryan", "remove_crown"],
            [*clamp_pair(s6c["s06_005"]["start_local"], s6c["s06_005"]["end_local"], sec), "Ryan", "apologize"],
            [*clamp_pair(s6c["s06_007"]["start_local"], s6c["s06_007"]["end_local"], sec), "Ryan", "nod"],
            [*clamp_pair(t_check, s6c["s06_008"]["end_local"], sec), "Dadu", "inspect"],
            [*clamp_pair(s6c["s06_010"]["start_local"], s6c["s06_010"]["end_local"], sec), "Dadu", "nod"],
            [*clamp_pair(s6c["s06_011"]["start_local"], s6c["s06_011"]["end_local"], sec), "Ryan", "show"],
            [*clamp_pair(0.0, sec, sec), "Milo", "sit_proud"],
        ],
        "attachments": [
            [0.0, t_check - 0.1, "DaduCloth", "Dadu", "gripL", [0, -0.05, -0.06], [80, 0, 0], 1.0],
            [0.0, t_off_crown, "PaperCrown", "Ryan", "crownSocket", [0.0, 0.0, -0.02], [4, 14, -8], 1.05],
        ],
        "props": {
            "ToyCart": [[0.0, 1.45, -0.35, ground_z(1.45, -0.35), 0, 1.26, 0], [sec, 1.45, -0.35, ground_z(1.45, -0.35), 0, 1.26, 0]],
            "WoodChock": [[0.0, 1.81, -0.66, ground_z(1.45, -0.35), 0, 0, 180], [sec, 1.81, -0.66, ground_z(1.45, -0.35), 0, 0, 180]],
            "YellowHamper": [
                [0.0, 1.45, -0.35, ground_z(1.45, -0.35) + 0.22, 0, 1.26, 0],
                [t_check - 0.25, 1.45, -0.35, ground_z(1.45, -0.35) + 0.22, 0, 1.26, 0],
                [t_check - 0.15, table_x - 0.22, table_y + 0.02, table_top, 0, 0, 0],
                [sec, table_x - 0.22, table_y + 0.02, table_top, 0, 0, 0],
            ],
            "RyanPlate": [[0.0, table_x + 0.34, table_y - 0.06, table_top, 0, 0, 0], [sec, table_x + 0.34, table_y - 0.06, table_top, 0, 0, 0]],
        },
        "subprops": {
            "HamperLid": [
                [0.0, 0, 0, 0],
                [t_check, 0, 0, 0],
                [t_check + 0.35, -62, 0, 0],  # Dadu opens lid to check sealed containers!
                [s6c["s06_008"]["end_local"] + 0.2, -62, 0, 0],
                [s6c["s06_008"]["end_local"] + 0.6, 0, 0, 0],
                [sec, 0, 0, 0],
            ],
            "RyanCover": [[0.0, 0, 0, 0.022, 0, 0, 0], [sec, 0, 0, 0.022, 0, 0, 0]],
        },
        "prop_visibility": {"ThirdPithaBox": [[0.0, False]]},
        "sounds": sounds_for("iftar_cart_06", sec),
    }
    episodes["iftar_cart_06"] = ep6
    log_shot(6, 1, "Dadu enters & notices cloudy face", "dusk_blue", cart_chocked=True, cart_moving=False)
    log_shot(6, 2, "Ryan removes crown & confesses", "dusk_blue", cart_chocked=True, cart_moving=False)
    log_shot(6, 3, "Dadu checks sealed containers", "dusk_blue", cart_chocked=True, cart_moving=False, hamper_pitha_count=2)
    log_shot(6, 4, "Dadu warm reassurance & empty cart squeaks", "dusk_blue", cart_chocked=True, cart_moving=False, hamper_pitha_count=2)

    # =========================================================================
    # SCENE 7: সবচেয়ে মোটা চাঁদ (dusk_blue — free generosity, 3rd pitha packed!)
    # =========================================================================
    sec = scenes_meta[7]["seconds"]
    s7c = {c["id"]: c for c in cues_for(7)}
    t_pack3 = round(s7c["s07_008"]["end_local"] + 0.55, 3)  # Exact moment Dadu packs 3rd pitha with tongs!

    ep7 = {
        "schema_version": 2,
        "episode_root": "iftar_cart",
        "id": "iftar_cart_07",
        "title": "দৃশ্য ৭ — সবচেয়ে মোটা চাঁদ",
        "seconds": sec,
        "lighting": "dusk_blue",
        "cast": {
            "Dadu": [-2.68, 1.12, -24],
            "Ryan": [-1.58, 1.52, 0],
            "Noor": [-0.48, 1.12, 24],
            "Milo": [0.58, -0.52, -22],  # Safely on ground away from table!
        },
        "shots": [
            [0.0, "Noor slips card & Ryan remembers Sami", [-1.42, -4.85, 2.12], [-1.52, 1.05, 1.60], 42, 0.04, 4.5],
            [round(s7c["s07_003"]["end_local"] + 0.10, 3), "Ryan studies his own plump crescent & chooses to share", [-1.72, -3.95, 2.08], [-1.75, 1.15, 1.72], 46, 0.04, 4.2],
            [round(s7c["s07_006"]["start_local"] - 0.10, 3), "Ryan puffs cheeks & widens eyes", [-1.48, -3.35, 1.96], [-1.56, 1.42, 1.84], 54, 0.04, 3.8],
            [round(s7c["s07_006"]["end_local"] + 0.05, 3), "Cut to Milo with big round eyes", [0.45, -3.05, 0.88], [0.56, -0.52, 0.66], 52, 0.04, 4.2],
            [round(s7c["s07_008"]["start_local"] - 0.05, 3), "Dadu packs 3rd pitha with tongs & Noor draws card", [-1.52, -4.65, 2.10], [-1.58, 0.98, 1.54], 42, 0.04, 4.5],
        ],
        "lines": lines_for(7),
        "expressions": [
            [*clamp_pair(0.0, s7c["s07_003"]["end_local"], sec), "Ryan", "curiosity"],
            [*clamp_pair(s7c["s07_004"]["start_local"], s7c["s07_005"]["end_local"], sec), "Ryan", "relief"],
            [*clamp_pair(s7c["s07_005"]["start_local"], sec, sec), "Dadu", "delight"],
            [*clamp_pair(s7c["s07_006"]["start_local"], s7c["s07_006"]["end_local"] + 0.3, sec), "Ryan", "wide_eyed_puff"],
            [*clamp_pair(s7c["s07_007"]["start_local"], sec, sec), "Noor", "delight"],
            [*clamp_pair(s7c["s07_008"]["start_local"], sec, sec), "Ryan", "delight"],
        ],
        "actions": [
            [*clamp_pair(0.2, 1.6, sec), "Noor", "pinch"],
            [*clamp_pair(s7c["s07_003"]["end_local"] + 0.1, s7c["s07_004"]["start_local"] + 0.2, sec), "Ryan", "lift_cover"],
            [*clamp_pair(s7c["s07_004"]["start_local"], s7c["s07_004"]["end_local"], sec), "Ryan", "share"],
            [*clamp_pair(s7c["s07_006"]["start_local"] + 1.6, s7c["s07_006"]["end_local"] + 0.3, sec), "Ryan", "puff_cheeks"],
            [*clamp_pair(s7c["s07_006"]["end_local"], s7c["s07_008"]["start_local"] + 0.3, sec), "Milo", "round_eyes"],
            [*clamp_pair(s7c["s07_008"]["end_local"], t_pack3 + 0.8, sec), "Dadu", "tongs_pack"],
            [*clamp_pair(t_pack3, sec, sec), "Noor", "draw_card"],
        ],
        "attachments": [
            [s7c["s07_008"]["end_local"] - 0.1, t_pack3 + 0.9, "CleanTongs", "Dadu", "gripR", [0, -0.06, -0.04], [12, 0, 0], 1.0],
            [t_pack3 - 0.1, sec, "NoorCard", "Noor", "gripL", [0, -0.05, -0.05], [85, 0, 14], 1.0],
        ],
        "props": {
            "YellowHamper": [[0.0, table_x - 0.22, table_y + 0.02, table_top, 0, 0, 0], [sec, table_x - 0.22, table_y + 0.02, table_top, 0, 0, 0]],
            "RyanPlate": [[0.0, table_x + 0.34, table_y - 0.06, table_top, 0, 0, 0], [sec, table_x + 0.34, table_y - 0.06, table_top, 0, 0, 0]],
        },
        "subprops": {
            "RyanCover": [
                [0.0, 0, 0, 0.022, 0, 0, 0],
                [s7c["s07_003"]["end_local"] + 0.1, 0, 0, 0.022, 0, 0, 0],
                [s7c["s07_003"]["end_local"] + 0.55, 0.24, 0.22, 0.16, 0, 0, 0],  # Ryan lifts cover, pauses!
                [s7c["s07_004"]["start_local"] - 0.1, 0, 0, 0.022, 0, 0, 0],  # Lowers cover
                [s7c["s07_008"]["end_local"] + 0.1, 0.28, 0.24, 0.16, 0, 0, 0],  # Opened for Dadu's tongs!
                [sec, 0.28, 0.24, 0.16, 0, 0, 0],
            ],
            "HamperLid": [
                [0.0, 0, 0, 0],
                [s7c["s07_008"]["end_local"] + 0.05, 0, 0, 0],
                [s7c["s07_008"]["end_local"] + 0.35, -62, 0, 0],
                [t_pack3 + 0.55, -62, 0, 0],
                [t_pack3 + 0.90, 0, 0, 0],  # Closed securely with all 3 pithas inside!
                [sec, 0, 0, 0],
            ],
        },
        "prop_visibility": {
            "ThirdPithaBox": [[0.0, False], [t_pack3, True]],  # 3rd pitha enters hamper ONLY after Ryan shares!
            "RyanPitha": [[0.0, True], [t_pack3, False]],       # Moves cleanly off plate into hamper!
        },
        "sounds": sounds_for("iftar_cart_07", sec),
    }
    episodes["iftar_cart_07"] = ep7
    log_shot(7, 1, "Noor slips card & Ryan remembers Sami", "dusk_blue", hamper_pitha_count=2, third_pitha_packed=False)
    log_shot(7, 2, "Ryan studies plump crescent & shares", "dusk_blue", hamper_pitha_count=2, third_pitha_packed=False)
    log_shot(7, 3, "Ryan puffs cheeks & widens eyes", "dusk_blue", hamper_pitha_count=2, third_pitha_packed=False)
    log_shot(7, 4, "Milo round eyes callback", "dusk_blue", hamper_pitha_count=2, third_pitha_packed=False)
    log_shot(7, 5, "Dadu packs 3rd pitha with tongs", "dusk_blue", hamper_pitha_count=3, third_pitha_packed=True)

    # =========================================================================
    # SCENE 8: দুই বাড়ির চমক (blue_twilight — carved gate knock & exchange!)
    # =========================================================================
    sec = scenes_meta[8]["seconds"]
    s8c = {c["id"]: c for c in cues_for(8)}
    t_exch = round(s8c["s08_002"]["start_local"] + 0.4, 3)
    t_open_blue = round(s8c["s08_005"]["end_local"] + 0.25, 3)

    ep8 = {
        "schema_version": 2,
        "episode_root": "iftar_cart",
        "id": "iftar_cart_08",
        "title": "দৃশ্য ৮ — দুই বাড়ির চমক",
        "seconds": sec,
        "lighting": "blue_twilight",
        "cast": {
            "Dadu": [2.05, 0.68, 42],
            "Ryan": [1.05, 0.65, 34],
            "Noor": [-0.05, 0.52, 26],
            "Milo": [2.28, -0.52, 58],
        },
        "moves": {
            "Ryan": [
                [0.0, 2.25, -0.05, 68],  # Right next to carved gate door for knocking!
                [s8c["s08_001"]["end_local"], 2.25, -0.05, 58],
                [s8c["s08_002"]["start_local"] - 0.1, 1.05, 0.65, 34],  # Steps cleanly back-left clear of over-gate exchange!
                [sec, 1.05, 0.65, 30],
            ],
        },
        "shots": [
            [0.0, "Carved gate knock rhythm & Milo paw tap", [1.55, -5.25, 1.78], [1.85, 0.15, 1.32], 40, 0.04, 5.0],
            [round(s8c["s08_002"]["start_local"] - 0.25, 3), "Warm over-gate exchange with off-screen Khala", [2.15, -4.65, 1.85], [2.65, 0.25, 1.52], 44, 0.04, 4.8],
            [round(s8c["s08_003"]["start_local"] - 0.15, 3), "Children examine covered blue bowl", [1.15, -4.65, 1.88], [1.22, 0.45, 1.52], 44, 0.04, 4.5],
            [round(t_open_blue - 0.10, 3), "Close-up two star pithas & warm twilight smile", [1.35, -4.35, 1.88], [1.45, 0.25, 1.48], 44, 0.04, 4.5],
        ],
        "lines": lines_for(8),
        "expressions": [
            [*clamp_pair(0.0, s8c["s08_001"]["end_local"], sec), "Ryan", "curiosity"],
            [*clamp_pair(s8c["s08_002"]["start_local"], sec, sec), "Dadu", "delight"],
            [*clamp_pair(s8c["s08_003"]["start_local"], sec, sec), "Noor", "delight"],
            [*clamp_pair(s8c["s08_005"]["start_local"], sec, sec), "Ryan", "delight"],
        ],
        "actions": [
            [*clamp_pair(0.25, 0.85, sec), "Ryan", "knock"],
            [*clamp_pair(1.70, 2.38, sec), "Ryan", "knock"],
            [*clamp_pair(3.48, 4.00, sec), "Milo", "paw_tap"],
            [*clamp_pair(0.0, t_exch + 0.6, sec), "Dadu", "carry_hamper"],
            [*clamp_pair(t_exch + 0.7, sec, sec), "Dadu", "hold_bowl"],
            [*clamp_pair(s8c["s08_001"]["start_local"], s8c["s08_001"]["end_local"], sec), "Ryan", "ask"],
            [*clamp_pair(s8c["s08_006"]["start_local"], s8c["s08_007"]["end_local"], sec), "Noor", "cheer"],
            [*clamp_pair(s8c["s08_007"]["start_local"], s8c["s08_008"]["end_local"], sec), "Ryan", "cheer"],
        ],
        "props": {
            "YellowHamper": [
                [0.0, 2.38, 0.26, 1.22, 0, 0, 12],
                [t_exch, 2.38, 0.26, 1.22, 0, 0, 12],
                [t_exch + 0.9, 3.12, 0.22, 1.44, 0, 0, 12],  # Handed over carved gate ledge!
                [t_exch + 1.6, 4.35, 0.35, 1.40, 0, 0, 12],  # Received into Khala's home!
                [sec, 4.35, 0.35, 1.40, 0, 0, 12],
            ],
            "KhalaHand": [
                [0.0, 4.30, 0.10, 1.46, 0, 0, 0],
                [t_exch - 0.2, 4.30, 0.10, 1.46, 0, 0, 0],
                [t_exch + 0.65, 3.22, -0.10, 1.48, 0, 0, 0],  # Warm adult hand offers blue bowl over gate ledge
                [t_exch + 1.55, 3.22, -0.10, 1.48, 0, 0, 0],
                [t_exch + 2.20, 4.35, 0.10, 1.46, 0, 0, 0],
                [sec, 4.35, 0.10, 1.46, 0, 0, 0],
            ],
            "BlueBowl": [
                [0.0, 4.15, -0.10, 1.44, 0, 0, 0],
                [t_exch - 0.1, 4.15, -0.10, 1.44, 0, 0, 0],
                [t_exch + 0.70, 3.05, -0.10, 1.46, 0, 0, 0],  # Placed over gate ledge!
                [t_exch + 1.45, 2.02, 0.08, 1.32, 0, 0, -18],  # Dadu holds it cleanly between him & kids!
                [s8c["s08_003"]["start_local"] - 0.1, 1.65, -0.05, 1.24, 0, 0, -12],
                [sec, 1.65, -0.05, 1.24, 0, 0, -12],
            ],
        },
        "subprops": {
            "BlueBowlLid": [
                [0.0, 0, 0, 0.16, 0, 0, 0],
                [t_open_blue, 0, 0, 0.16, 0, 0, 0],
                [t_open_blue + 0.45, 0.28, 0.22, 0.34, 0, -18, 0],  # Dadu lifts cover revealing 2 star pithas!
                [sec, 0.28, 0.22, 0.34, 0, -18, 0],
            ],
        },
        "prop_visibility": {
            "ThirdPithaBox": [[0.0, True]],
            "StarPithaRyan5": [[0.0, True]],
            "StarPithaRyan4": [[0.0, False]],
        },
        "sounds": sounds_for("iftar_cart_08", sec),
    }
    episodes["iftar_cart_08"] = ep8
    log_shot(8, 1, "Gate knock rhythm & Milo paw tap", "blue_twilight", hamper_pitha_count=3, third_pitha_packed=True, yellow_hamper_location="gate")
    log_shot(8, 2, "Warm over-gate exchange with off-screen Khala", "blue_twilight", hamper_pitha_count=3, third_pitha_packed=True, yellow_hamper_location="khala_home", blue_bowl_star_pithas=2)
    log_shot(8, 3, "Children examine covered blue bowl", "blue_twilight", yellow_hamper_location="khala_home", blue_bowl_star_pithas=2)
    log_shot(8, 4, "Two star pithas reveal", "blue_twilight", yellow_hamper_location="khala_home", blue_bowl_star_pithas=2)

    # =========================================================================
    # SCENE 9: শেষ কিঁচ (blue_twilight — quiet iftar, star bite gag, Milo Prince!)
    # =========================================================================
    sec = scenes_meta[9]["seconds"]
    s9c = {c["id"]: c for c in cues_for(9)}
    t_bite = round(s9c["s09_004"]["start_local"] + 0.65, 3)
    t_squeak = round(s9c["s09_004"]["end_local"] + 0.30, 3)
    t_milo_cut = round(s9c["s09_006"]["end_local"] + 0.35, 3)
    t_end_card = round(sec - 2.2, 3)

    # Parked empty cart on CartStep (X=1.25): front axle at X=+1.49 rests chocked ON stonePad (Z=+0.05),
    # rear axle (blue wheelBL!) at X=+1.01 hangs FREE just off the left edge of stonePad (X=1.14)!
    cx9, cy9 = 1.25, 0.32
    cz9 = round(ground_z(cx9, cy9) + 0.05, 4)

    ep9 = {
        "schema_version": 2,
        "episode_root": "iftar_cart",
        "id": "iftar_cart_09",
        "title": "দৃশ্য ৯ — শেষ কিঁচ",
        "seconds": sec,
        "lighting": "blue_twilight",
        "milo_in_cart": True,
        "wheel_start_deg": 180.0,
        "free_rear_wheel_spins": [
            [round(s9c["s09_006"]["end_local"] + 0.70, 3), round(s9c["s09_006"]["end_local"] + 1.45, 3), 360.0],
            [round(s9c["s09_008"]["end_local"] + 2.20, 3), round(s9c["s09_008"]["end_local"] + 2.75, 3), 140.0],
        ],
        "cast": {
            "Dadu": [-2.68, 1.12, -24],
            "Ryan": [-1.58, 1.52, 0],
            "Noor": [-0.48, 1.12, 24],
            "Milo": [cx9 - 0.02, cy9, -12],
        },
        "shots": [
            [0.0, "Quiet twilight iftar at family table", [-1.45, -5.05, 2.15], [-1.55, 0.95, 1.54], 42, 0.04, 4.8],
            [round(s9c["s09_002"]["start_local"] - 0.15, 3), "Playful star-point bite gag", [-1.08, -4.15, 2.02], [-1.08, 1.25, 1.72], 46, 0.04, 4.2],
            [round(t_squeak - 0.05, 3), "Heads snap toward courtyard squeak", [-1.35, -4.75, 2.08], [-1.35, 1.15, 1.70], 44, 0.03, 4.5],
            [t_milo_cut, "Milo the Prince in chocked cart batting blue wheel", [1.22, -4.05, 1.22], [1.22, 0.32, 0.62], 44, 0.06, 4.8],
        ],
        "lines": lines_for(9),
        "expressions": [
            [*clamp_pair(0.0, s9c["s09_001"]["end_local"] + 1.8, sec), "Dadu", "relief"],
            [*clamp_pair(0.0, s9c["s09_001"]["end_local"] + 1.8, sec), "Ryan", "relief"],
            [*clamp_pair(0.0, s9c["s09_001"]["end_local"] + 1.8, sec), "Noor", "relief"],
            [*clamp_pair(s9c["s09_002"]["start_local"], s9c["s09_004"]["end_local"], sec), "Ryan", "delight"],
            [*clamp_pair(s9c["s09_003"]["start_local"], s9c["s09_004"]["end_local"], sec), "Noor", "suppressed_laugh"],
            [*clamp_pair(t_squeak, s9c["s09_006"]["end_local"] + 0.3, sec), "Noor", "puzzlement"],
            [*clamp_pair(t_squeak, s9c["s09_006"]["end_local"] + 0.3, sec), "Ryan", "puzzlement"],
            [*clamp_pair(s9c["s09_007"]["start_local"], sec, sec), "Ryan", "delight"],
            [*clamp_pair(s9c["s09_007"]["start_local"], sec, sec), "Noor", "delight"],
        ],
        "actions": [
            [*clamp_pair(s9c["s09_001"]["end_local"] + 0.25, s9c["s09_001"]["end_local"] + 1.75, sec), "Ryan", "sip_water"],
            [*clamp_pair(s9c["s09_001"]["end_local"] + 0.25, s9c["s09_001"]["end_local"] + 1.75, sec), "Noor", "sip_water"],
            [*clamp_pair(s9c["s09_001"]["end_local"] + 0.25, s9c["s09_001"]["end_local"] + 1.75, sec), "Dadu", "sip_water"],
            [*clamp_pair(s9c["s09_004"]["start_local"], s9c["s09_004"]["end_local"], sec), "Ryan", "eat_bite"],
            [*clamp_pair(s9c["s09_005"]["start_local"], s9c["s09_005"]["end_local"], sec), "Noor", "raise_brow"],
            [*clamp_pair(s9c["s09_006"]["start_local"], s9c["s09_006"]["end_local"], sec), "Ryan", "ask"],
            [*clamp_pair(t_milo_cut, s9c["s09_007"]["start_local"] + 0.4, sec), "Milo", "prince_bat"],
            [*clamp_pair(s9c["s09_007"]["end_local"] - 0.4, s9c["s09_007"]["end_local"] + 0.15, sec), "Milo", "slow_blink"],
            [*clamp_pair(s9c["s09_007"]["end_local"] + 0.15, sec, sec), "Milo", "yawn_sleep"],
        ],
        "looks": [
            [*clamp_pair(t_squeak, s9c["s09_006"]["end_local"] + 0.5, sec), "Ryan", 34, 10],
            [*clamp_pair(t_squeak, s9c["s09_006"]["end_local"] + 0.5, sec), "Noor", 34, 10],
            [*clamp_pair(t_squeak, s9c["s09_006"]["end_local"] + 0.5, sec), "Dadu", 30, 8],
        ],
        "attachments": [
            [0.0, sec, "PaperCrown", "Milo", "crownSocket", [0.0, 0.0, -0.02], [4, 14, -6], 0.72],
        ],
        "props": {
            "IftarTableSet": [[0.0, table_x, table_y, table_top, 0, 0, 0], [sec, table_x, table_y, table_top, 0, 0, 0]],
            "BlueBowl": [[0.0, table_x + 0.04, table_y + 0.02, table_top, 0, 0, 0], [sec, table_x + 0.04, table_y + 0.02, table_top, 0, 0, 0]],
            "ToyCart": [[0.0, cx9, cy9, cz9, 0, 0, 0], [sec, cx9, cy9, cz9, 0, 0, 0]],
            "WoodChock": [[0.0, cx9 + 0.36, cy9 - 0.31, cz9, 0, 0, 180], [sec, cx9 + 0.36, cy9 - 0.31, cz9, 0, 0, 180]],
        },
        "subprops": {
            "BlueBowlLid": [[0.0, 0.34, 0.14, 0.02, 0, 0, 0], [sec, 0.34, 0.14, 0.02, 0, 0, 0]],
        },
        "prop_visibility": {
            "StarPithaRyan5": [[0.0, True], [t_bite, False]],
            "StarPithaRyan4": [[0.0, False], [t_bite, True]],
        },
        "sounds": sounds_for("iftar_cart_09", sec),
        "iris_out": {"start": round(t_end_card - 1.1, 3), "end": t_end_card},
        "cards": [
            {"start": t_end_card, "end": float(sec), "main": "লণ্ঠন গলি", "sub": ""},
        ],
    }
    episodes["iftar_cart_09"] = ep9
    log_shot(9, 1, "Quiet twilight iftar at family table", "blue_twilight", yellow_hamper_location="khala_home", blue_bowl_star_pithas=2, cart_chocked=True, cart_moving=False)
    log_shot(9, 2, "Playful star-point bite gag", "blue_twilight", yellow_hamper_location="khala_home", blue_bowl_star_pithas=2, cart_chocked=True, cart_moving=False)
    log_shot(9, 3, "Heads snap toward courtyard squeak", "blue_twilight", yellow_hamper_location="khala_home", blue_bowl_star_pithas=2, cart_chocked=True, cart_moving=False)
    log_shot(9, 4, "Milo prince in chocked cart batting free blue wheel", "blue_twilight", yellow_hamper_location="khala_home", blue_bowl_star_pithas=2, cart_chocked=True, cart_moving=False, milo_spins_free_rear_wheel=True)

    # Save all 9 sequence JSON files
    for seq_id, ep_obj in episodes.items():
        (EP_DIR / f"{seq_id}.json").write_text(json.dumps(ep_obj, ensure_ascii=False, indent=2), encoding="utf-8")

    # Save master timeline manifest
    master_manifest = {
        "episode_id": "iftar_cart",
        "title_bn": manifest["title_bn"],
        "title_en": manifest["title_en"],
        "fps": 24,
        "resolution": [1920, 1080],
        "total_seconds": manifest["total_seconds"],
        "total_frames": manifest["total_frames_24fps"],
        "sequences": [s["seq_id"] for s in manifest["scenes"]],
        "offsets": {s["seq_id"]: s["global_offset"] for s in manifest["scenes"]},
        "durations": {s["seq_id"]: s["seconds"] for s in manifest["scenes"]},
    }
    (EP_DIR / "iftar_cart_master.json").write_text(json.dumps(master_manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    # Save continuity manifest
    cont_manifest = {
        "episode_id": "iftar_cart",
        "total_shots": len(continuity_shots),
        "invariants": [
            "Milo never enters the hamper or touches food.",
            "Cart front wheel chocked -> cart never moves horizontally.",
            "Scene 1 flash-forward lighting matches Scene 4.",
            "Scenes 2-6 hamper holds 2 neat pithas; Ryan's lopsided pitha stays on separate covered plate.",
            "Scene 7 Ryan shares 3rd pitha -> packed with clean tongs -> hamper holds 3 pithas.",
            "Scene 8 hamper handed to Salma Khala; separate covered blue bowl with 2 star pithas received.",
            "Scene 9 yellow hamper stays at Khala's home; Milo spins ONLY free rear wheel while front wheel stays chocked.",
        ],
        "shots": continuity_shots,
    }
    (OUT / "continuity_manifest.json").write_text(json.dumps(cont_manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Generated 9 sequence JSONs ({len(continuity_shots)} total shots, {manifest['total_seconds']}s total) + master + continuity_manifest.json")


if __name__ == "__main__":
    main()
