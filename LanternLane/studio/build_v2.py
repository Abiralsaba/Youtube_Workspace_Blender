"""Lantern Lane v2 Blender Sequence Builder.

Builds an editable 24 fps .blend file for a v2 sequence JSON (e.g. iftar_cart_01..09):
- Upgraded cast facial rigs (curved eyelid blinks, 8 expressions, anchored multi-shape lip sync)
- Natural non-synchronized breathing, planted feet, look-before-turn gaze, listener reactions
- Full Milo rig (separate ears, 3-segment tail, delayed bell swing, crouch/hop/sit/yawn/bat)
- Physical wheel rotation synced to ToyCart displacement (plus Scene 9 free rear wheel spin!)
- Prop sub-rig tracks (HamperLid, HamperSkirtFront, RibbonTrail, SailBend, pitha swaps)
- Hand/head socket attachments preserving world transforms on release
- Synced dialogue+Foley WAV loaded into Blender VSE for immediate scrubbing.
"""
from __future__ import annotations

import json
import math
import sys
from math import cos, pi, radians as rad, sin
from pathlib import Path

import bpy as b
from mathutils import Euler, Vector

base = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(base / "studio"))
import world_v2 as w

ep_path = Path(sys.argv[sys.argv.index("--") + 1])
ep = json.loads(ep_path.read_text(encoding="utf-8"))
out = base / "output" / ep["id"]
out.mkdir(parents=True, exist_ok=True)

w.reset_scene()
w.actors_v2()
w.scene_v2(ep.get("lighting", "afternoon_warm"))
P = w.props_v2()
s = w.s

FPS = 24
total_s = int(ep["seconds"])
s.frame_start = 1
s.frame_end = total_s * FPS
s.render.fps = FPS
s.render.use_persistent_data = True
s.render.filepath = "//frames/"


def frame(t: float) -> int:
    return max(1, min(s.frame_end, 1 + round(t * FPS)))


def key(o, prop: str, fr: int, v):
    setattr(o, prop, v)
    o.keyframe_insert(data_path=prop, frame=fr)


def rot(o, fr: int, x: float = 0.0, y: float = 0.0, z: float = 0.0):
    key(o, "rotation_euler", fr, (rad(x), rad(y), rad(z)))


def smoothstep(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return x * x * (3.0 - 2.0 * x)


def pulse(t: float, a: float, b_t: float, ramp: float = 0.30) -> float:
    if t <= a or t >= b_t:
        return 0.0
    r = min(ramp, (b_t - a) * 0.4)
    if r <= 1e-4:
        return 1.0
    return smoothstep(min((t - a) / r, (b_t - t) / r))


def sample_track(track, t: float):
    """Interpolate a keyframe track [[t, v0, v1, ...], ...] smoothly with hold at ends."""
    if not track:
        return None
    if t <= track[0][0]:
        return track[0][1:]
    for k0, k1 in zip(track, track[1:]):
        if k0[0] <= t < k1[0]:
            dt = k1[0] - k0[0]
            if dt <= 0.06:
                return k0[1:]  # Instant cut/transfer!
            u = smoothstep((t - k0[0]) / dt)
            return [a + (b_v - a) * u for a, b_v in zip(k0[1:], k1[1:])]
    return track[-1][1:]


# ── Load multi-shape lip-sync data (if present) ──
lipsync_path = base / "output" / ep.get("episode_root", "iftar_cart") / "lipsync.json"
lipsync_db = json.loads(lipsync_path.read_text(encoding="utf-8")) if lipsync_path.exists() else {}


# ── Hide unused top-level props neatly ──
attached_props = {att[2] for att in ep.get("attachments", [])}
active_props = set(ep.get("props", {}).keys()) | set(ep.get("prop_visibility", {}).keys()) | attached_props
for pname, pobj in P.items():
    if pobj.parent is None and pname not in active_props:
        pobj.location = (0, 28, -12)
        pobj.hide_render = True
        pobj.hide_viewport = True


# ── Build Shot Cameras + Timeline Markers ──
w.group("DIRECTOR | Shot cameras")
first_cam = None
for i, sh in enumerate(ep["shots"]):
    t_sh, label, pos, aim, lens, push = sh[:6]
    fstop = sh[6] if len(sh) > 6 else 3.2
    end_sh = ep["shots"][i + 1][0] if i + 1 < len(ep["shots"]) else total_s
    cam = w.camera_v2(pos, aim, lens, fstop=fstop)
    cam.name = f"{i+1:02d} {label}"
    mark = s.timeline_markers.new(cam.name, frame=frame(t_sh))
    mark.camera = cam

    f0 = frame(t_sh)
    f1 = frame(end_sh)
    p0 = Vector(pos)
    q0 = Vector(aim)
    p1 = p0.lerp(q0, push)
    key(cam, "location", f0, p0)
    key(cam, "location", f1, p1)
    key(cam.data.dof, "focus_distance", f0, (q0 - p0).length)
    key(cam.data.dof, "focus_distance", f1, (q0 - p1).length)
    if i == 0:
        first_cam = cam
s.camera = first_cam


# ── Expression Definitions (brows, lid squint/wide, cheek lift/puff, smile/frown bias) ──
EXPR_PROFILES = {
    "neutral":          dict(bL_z=0.0,   bR_z=0.0,   bL_r=0,   bR_r=0,   lid_open=0.0,  lo_push=0.0, chk_s=1.0,  chk_z=0.0,   smile=0.85, frown=0.0),
    "delight":          dict(bL_z=0.032, bR_z=0.032, bL_r=6,   bR_r=-6,  lid_open=6.0,  lo_push=16,  chk_s=1.22, chk_z=0.018, smile=1.18, frown=0.0),
    "curiosity":        dict(bL_z=0.042, bR_z=0.008, bL_r=10,  bR_r=4,   lid_open=8.0,  lo_push=0.0, chk_s=1.0,  chk_z=0.0,   smile=0.72, frown=0.0),
    "puzzlement":       dict(bL_z=0.040, bR_z=-0.018,bL_r=12,  bR_r=14,  lid_open=2.0,  lo_push=8.0, chk_s=0.95, chk_z=0.0,   smile=0.0,  frown=0.72),
    "concern":          dict(bL_z=0.012, bR_z=0.012, bL_r=-16, bR_r=16,  lid_open=-6.0, lo_push=6.0, chk_s=0.92, chk_z=-0.01, smile=0.0,  frown=0.92),
    "embarrassment":    dict(bL_z=0.018, bR_z=0.018, bL_r=-14, bR_r=14,  lid_open=-10., lo_push=10,  chk_s=1.28, chk_z=0.005, smile=0.35, frown=0.55),
    "relief":           dict(bL_z=0.020, bR_z=0.020, bL_r=4,   bR_r=-4,  lid_open=-8.0, lo_push=14,  chk_s=1.12, chk_z=0.012, smile=1.08, frown=0.0),
    "suppressed_laugh": dict(bL_z=0.028, bR_z=0.028, bL_r=8,   bR_r=-8,  lid_open=-14., lo_push=24,  chk_s=1.34, chk_z=0.022, smile=1.22, frown=0.0),
    "wide_eyed_puff":   dict(bL_z=0.055, bR_z=0.055, bL_r=12,  bR_r=-12, lid_open=14.0, lo_push=0.0, chk_s=1.55, chk_z=0.012, smile=0.45, frown=0.0),
}


def eval_expression(actor: str, t: float) -> dict:
    res = dict(EXPR_PROFILES["neutral"])
    for ex in ep.get("expressions", []):
        a, b_t, n, name = ex[:4]
        if n != actor:
            continue
        wgt = pulse(t, a, b_t, ramp=0.25)
        if wgt > 0.0:
            prof = EXPR_PROFILES.get(name, EXPR_PROFILES["neutral"])
            for k in res:
                res[k] = res[k] * (1.0 - wgt) + prof[k] * wgt
    return res


def eval_mouth_shape(actor: str, t: float):
    """Return (speaking_w, open_amt, wide, round_v, spread) from actual waveform/bilabial lipsync.json."""
    for ln in ep["lines"]:
        start, end, spk, bn, en = ln[:5]
        cid = ln[5] if len(ln) > 5 else None
        if spk == actor and start <= t <= end:
            sp_w = pulse(t, start, end, ramp=0.08)
            track = lipsync_db.get(cid) if cid else None
            if track and track.get("frames"):
                fi = min(len(track["frames"]) - 1, max(0, int(round((t - start) * track["fps"]))))
                fr = track["frames"][fi]
                return sp_w, fr["open"], fr["wide"], fr["round"], fr["spread"]
            # Fallback gentle speech curve if no track
            lvl = (0.2 + 0.7 * abs(sin(13 * t) * cos(5.2 * t))) * sp_w
            return sp_w, lvl, max(0.0, lvl - 0.3), 0.15 * lvl, 0.2 * lvl
    return 0.0, 0.0, 0.0, 0.0, 0.0


def active_speaker_at(t: float):
    for ln in ep["lines"]:
        if ln[0] <= t <= ln[1]:
            return ln[2]
    return None


# ── Pre-compute actor world trajectories at 24 fps ──
actor_pos = {}
for name in ep["cast"]:
    x0, y0, yaw0 = ep["cast"][name]
    track = ep.get("moves", {}).get(name, [])
    pos_list = []
    for f in range(1, s.frame_end + 1):
        t = (f - 1) / float(FPS)
        if not track:
            xx, yy, yaw, speed = x0, y0, yaw0, 0.0
        else:
            v = sample_track(track, t)
            xx, yy, yaw = v[0], v[1], v[2]
            v_prev = sample_track(track, max(0.0, t - 1.0 / FPS))
            speed = math.hypot(xx - v_prev[0], yy - v_prev[1]) * FPS
        pos_list.append((xx, yy, yaw, speed))
    actor_pos[name] = pos_list


# ── Animate Actors at Smooth 24 fps (or every 2 frames for idle, every frame for lips/blinks/moves!) ──
BLINK_PERIODS = {"Ryan": 3.7, "Noor": 4.3, "Dadu": 5.1, "Milo": 4.8}
BLINK_OFFSETS = {"Ryan": 0.85, "Noor": 2.15, "Dadu": 1.40, "Milo": 2.90}

for idx_actor, (name, d) in enumerate(w.cast.items()):
    if name not in ep["cast"]:
        g_col = b.data.collections["CAST | " + name]
        g_col.hide_render = True
        g_col.hide_viewport = True
        continue

    cat = name == "Milo"
    period = BLINK_PERIODS[name]
    b_off = BLINK_OFFSETS[name]
    phase_seed = idx_actor * 2.17 + 0.4

    # Track accumulated distance for planted stride phase (zero skating!)
    dist_accum = 0.0
    milo_chest_vel_hist = [0.0] * (s.frame_end + 6)
    pos_list = actor_pos[name]

    for f in range(1, s.frame_end + 1):
        t = (f - 1) / float(FPS)
        xx, yy, yaw, speed = pos_list[f - 1]
        if f > 1:
            px, py, _, _ = pos_list[f - 2]
            dist_accum += math.hypot(xx - px, yy - py)
        gz = w.ground_z(xx, yy)

        # Action weights dict
        act = {}
        for act_item in ep["actions"]:
            u, v_t, n, verb = act_item[:4]
            if n == name:
                val = pulse(t, u, v_t, ramp=0.28)
                if val > act.get(verb, 0.0):
                    act[verb] = val

        def g(verb: str) -> float:
            return act.get(verb, 0.0)

        # Natural asynchronous breathing (subtle, NOT synchronized bobbing!)
        breath = sin(1.75 * t + phase_seed) * (0.8 + 0.2 * sin(0.63 * t + phase_seed))
        micro = sin(1.12 * t + phase_seed * 1.9)

        # Individual blink timing (0 = open, 1 = fully closed curved eyelid arc)
        ph_b = (t + b_off) % period
        blink = 0.0
        if 0.0 <= ph_b < 0.16:
            blink = math.sin(pi * (ph_b / 0.16)) ** 1.1

        if cat:
            # ── MILO ANIMATION ──
            # Delayed slow blink action override (Scene 3, 4, 9)
            slow_b = g("slow_blink")
            yawn_w = g("yawn_sleep")
            if slow_b > 0.01:
                blink = max(blink, slow_b)
            if yawn_w > 0.45:
                blink = max(blink, smoothstep((yawn_w - 0.45) / 0.35))

            # Startled hop with soft 4-paw landing
            hop_z = 0.0
            for u, v_t, n, verb in ep["actions"]:
                if n == "Milo" and verb == "startled_hop" and u <= t <= v_t:
                    u_n = (t - u) / max(0.2, v_t - u)
                    if 0.15 < u_n < 0.65:
                        arc = (u_n - 0.15) / 0.50
                        hop_z = 0.42 * math.sin(pi * arc)
                    elif 0.65 <= u_n < 0.85:
                        # Soft landing compression settle
                        hop_z = -0.03 * math.sin(pi * (u_n - 0.65) / 0.20)
                elif n == "Milo" and verb == "jump" and u <= t <= v_t:
                    u_n = (t - u) / max(0.2, v_t - u)
                    hop_z = max(hop_z, 0.48 * max(0.0, math.sin(pi * u_n * 2.0)))

            # Special height offset if Milo sits inside ToyCart (Scene 9 prince!)
            cart_ride = ep.get("milo_in_cart", False)
            extra_z = 0.0
            if cart_ride and "ToyCart" in ep.get("props", {}):
                ct = sample_track(ep["props"]["ToyCart"], t)
                if ct:
                    xx, yy = ct[0] - 0.03, ct[1]
                    gz = ct[2] + 0.22

            crouch_w = g("crouch_curious")
            sit_w = g("sit_proud") + g("prince_bat") + yawn_w * 0.7
            # Subtle settle down when sleeping/crouching
            z_pos = gz + hop_z - 0.06 * crouch_w - 0.07 * yawn_w

            key(d["ROOT"], "location", f, (xx, yy, z_pos))
            rot(d["ROOT"], f, 0, 0, yaw)

            # Record chest movement impulse for 1-beat delayed bell swing!
            milo_chest_vel_hist[f] = speed * 14.0 + hop_z * 45.0 + 18.0 * g("paw_raise") + 22.0 * g("paw_tap") + 20.0 * g("prince_bat")
            delayed_imp = milo_chest_vel_hist[max(0, f - 4)]  # ~1/6s delayed beat!
            rot(d["bell"], f, -8.0 * sin(8.5 * t) * min(1.0, delayed_imp / 18.0) - delayed_imp * 0.45, 5.0 * sin(6.5 * t) * min(1.0, delayed_imp / 18.0), 0)

            # Body posture (crouch, proud straight sit, curled sleep)
            body_pitch = 14.0 * crouch_w - 16.0 * min(1.0, sit_w) + 12.0 * yawn_w
            rot(d["body"], f, body_pitch + 1.5 * breath, 2.0 * micro, 0)

            # Head acting: look behind -> point nose to chest (Scene 4), pop head, curious tilt, yawn
            head_x = 18.0 * g("sniff") - 16.0 * g("paw_raise") - 8.0 * g("sit_proud") + 16.0 * g("point_chest") - 22.0 * yawn_w + 2.0 * breath
            head_y = 14.0 * g("crouch_curious") + 10.0 * g("pop_head") - 12.0 * g("round_eyes") + 3.5 * micro
            head_z = 0.0
            for u, v_t, n, verb in ep["actions"]:
                if n == "Milo" and verb == "point_chest" and u <= t <= v_t:
                    u_n = (t - u) / max(0.3, v_t - u)
                    if u_n < 0.48:
                        head_z = 58.0 * math.sin(pi * (u_n / 0.48))  # Looks behind himself!
                    else:
                        head_x = 34.0 * math.sin(pi * ((u_n - 0.48) / 0.52))  # Points nose down to own chest!
            rot(d["head"], f, head_x, head_y, head_z)

            # Independent Left & Right Ear animations!
            ear_alert = g("crouch_curious") + g("paw_raise") + g("round_eyes")
            ear_sleep = yawn_w
            earL_x = -12.0 * ear_alert + 18.0 * ear_sleep + 6.0 * sin(2.3 * t + 0.5)
            earR_x = -8.0 * ear_alert + 18.0 * ear_sleep + 7.0 * sin(1.9 * t + 2.1)
            earL_y = 16.0 + 8.0 * sin(1.5 * t) + 14.0 * ear_sleep
            earR_y = -16.0 - 9.0 * sin(1.8 * t + 1.4) - 14.0 * ear_sleep
            rot(d["earL"], f, earL_x, earL_y, 0)
            rot(d["earR"], f, earR_x, earR_y, 0)

            # Curved eyelid blink + dilated round eyes in Scene 7!
            ey_sc = 1.0 + 0.26 * g("round_eyes")
            for side in "LR":
                key(d["eye" + side], "scale", f, (ey_sc, 1.0, ey_sc))
                rot(d["lidUp" + side], f, -96.0 * (1.0 - blink) + 4.0 * blink, 0, 0)
                rot(d["lidLo" + side], f, 96.0 * (1.0 - blink) - 4.0 * blink, 0, 0)

            # Sleepy yawn mouth opening (first half of yawn_sleep)
            ym = 0.0
            for u, v_t, n, verb in ep["actions"]:
                if n == "Milo" and verb == "yawn_sleep" and u <= t <= v_t:
                    u_n = (t - u) / max(0.3, v_t - u)
                    if u_n < 0.45:
                        ym = math.sin(pi * (u_n / 0.45))
            if ym > 0.03:
                key(d["mouth"], "scale", f, (0.65 + 0.45 * ym, 1.0, 0.25 + 1.05 * ym))
            else:
                key(d["mouth"], "scale", f, (0.001, 0.001, 0.001))

            # 3-segment slow expressive tail-tip motion!
            rot(d["tail"], f, -8.0 * crouch_w, 9.0 * sin(1.2 * t), 14.0 * sin(1.5 * t))
            rot(d["tailMid"], f, 5.0 * sin(1.3 * t + 0.8), 10.0 * sin(1.6 * t + 0.6), 16.0 * sin(1.8 * t + 0.7))
            rot(d["tailTip"], f, 6.0 * sin(1.6 * t + 1.5), 12.0 * sin(2.1 * t + 1.3), 22.0 * sin(2.2 * t + 1.2))

            # 4 legs: planted walking stride, raised paw (Sc 1), paw tap (Sc 8), prince wheel bat (Sc 9)
            stride_m = sin(dist_accum * 8.5) * min(1.0, speed * 1.6)
            paw_r = g("paw_raise")
            paw_t = g("paw_tap") * abs(sin(9.0 * t))
            bat_w = g("prince_bat") * max(0.0, sin(6.5 * t))
            rot(d["legLF"], f, -75.0 * hop_z + 28.0 * stride_m - 62.0 * paw_r - 54.0 * paw_t - 58.0 * bat_w, 0, 0)
            rot(d["legRF"], f, -75.0 * hop_z - 28.0 * stride_m - 12.0 * sit_w, 0, 0)
            rot(d["legLB"], f, 28.0 * hop_z - 28.0 * stride_m + 32.0 * min(1.0, sit_w), 0, 0)
            rot(d["legRB"], f, 28.0 * hop_z + 28.0 * stride_m + 32.0 * min(1.0, sit_w), 0, 0)
            continue

        # ── HUMAN CHARACTER ANIMATION (Ryan, Noor, Dadu) ──
        expr = eval_expression(name, t)
        sp_w, m_open, m_wide, m_round, m_spread = eval_mouth_shape(name, t)
        cur_spk = active_speaker_at(t)

        # Planted stride without skating: stride angle directly linked to distance traveled!
        walk_w = min(1.0, speed * 1.4)
        stride = sin(dist_accum * 4.8) * walk_w
        crouch_h = g("crouch")
        root_z = gz + 0.028 * (stride ** 2) * walk_w - 0.34 * crouch_h
        key(d["ROOT"], "location", f, (xx, yy, root_z))
        rot(d["ROOT"], f, 0, 0, yaw)

        for j_s, side in [(-1, "R"), (1, "L")]:
            ang = j_s * stride
            hip_x = 26.0 * ang - 48.0 * crouch_h
            knee_x = max(0.0, -24.0 * ang) + 82.0 * crouch_h
            foot_x = -20.0 * ang - 34.0 * crouch_h
            rot(d["hip" + side], f, hip_x, 0, 0)
            rot(d["knee" + side], f, knee_x, 0, 0)
            rot(d["foot" + side], f, foot_x, 0, 0)

        # Body weight shift, anticipation, lean-in, crouch, apologize bow
        lean = g("lean_in") + g("inspect") + g("look_ground") * 0.7 + g("apologize") * 0.6 + g("down") * 0.5
        body_x = 1.2 * breath + 14.0 * lean + 20.0 * crouch_h - 6.0 * g("hands_hips")
        body_y = 1.6 * micro + 7.0 * g("tilt_head") - 4.0 * g("share")
        body_z = 2.0 * sin(0.9 * t + phase_seed) + (6.0 * sin(5.0 * t) * g("knock"))
        rot(d["body"], f, body_x, body_y, body_z)

        # Look-before-turn: compute desired gaze target (ahead by +0.25s for eyes, current for head!)
        def look_target_yaw_pitch(t_eval: float):
            for lk in ep.get("looks", []):
                la, lb, ln, tyaw, tpitch = lk[:5]
                if ln == name:
                    w_l = pulse(t_eval, la, lb, ramp=0.22)
                    if w_l > 0.01:
                        return tyaw * w_l, tpitch * w_l
            # Automatic subtle listener reaction toward whoever is speaking!
            spk_now = active_speaker_at(t_eval)
            if spk_now and spk_now != name and spk_now in actor_pos:
                fi_e = max(0, min(s.frame_end - 1, round(t_eval * FPS)))
                sx, sy, _, _ = actor_pos[spk_now][fi_e]
                dx, dy = sx - xx, sy - yy
                ang_to = math.degrees(math.atan2(dx, -dy)) - yaw
                # Wrap [-180, 180]
                ang_to = ((ang_to + 180.0) % 360.0) - 180.0
                return max(-26.0, min(26.0, ang_to * 0.45)), 0.0
            return 0.0, 0.0

        # Eyes lead the head by 0.22 seconds!
        eye_yaw, eye_pitch = look_target_yaw_pitch(min(total_s, t + 0.22))
        head_yaw_t, head_pitch_t = look_target_yaw_pitch(t)

        tilt_up = g("dream") + g("cheer")
        nod_v = sin(6.5 * t) * (3.5 * sp_w + 10.0 * g("nod"))
        head_x = (
            1.4 * breath + nod_v + head_pitch_t
            + 18.0 * (g("down") + g("look_ground") + g("apologize") * 0.7)
            - 14.0 * tilt_up + 8.0 * g("inspect")
        )
        head_y = 2.2 * micro + 22.0 * g("tilt_head") - 9.0 * g("ask") + 6.0 * g("curiosity")
        head_z = head_yaw_t + 2.5 * sin(0.8 * t + phase_seed) + (10.0 if name == "Ryan" else -10.0) * g("ask")
        rot(d["head"], f, head_x, head_y, head_z)

        # Eyes (gaze + curved eyelid blink + expression squint/widen), Brows, Cheeks
        raise_one = g("raise_brow")
        puff_w = g("puff_cheeks")
        for j_s, side in [(-1, "R"), (1, "L")]:
            # Gaze shift
            gx_off = max(-0.024, min(0.024, eye_yaw * 0.00085))
            gz_off = max(-0.022, min(0.022, (-eye_pitch + 14.0 * tilt_up - 14.0 * g("down")) * 0.0009))
            key(d["look" + side], "location", f, (gx_off, -0.040, gz_off))

            # Curved eyelid blink & expression lid openness (NEVER scales eye!)
            up_open = -96.0 - expr["lid_open"]
            up_ang = up_open * (1.0 - blink) + 5.0 * blink
            lo_open = 96.0 - expr["lo_push"]
            lo_ang = lo_open * (1.0 - blink) - 5.0 * blink
            rot(d["lidUp" + side], f, up_ang, 0, 0)
            rot(d["lidLo" + side], f, lo_ang, 0, 0)

            # Brows (single raised eyebrow support on L side!)
            bz = expr["bL_z" if side == "L" else "bR_z"] + (0.048 * raise_one if side == "L" else -0.012 * raise_one) + 0.010 * sp_w
            br = expr["bL_r" if side == "L" else "bR_r"] + (14.0 * raise_one if side == "L" else -4.0 * raise_one)
            key(d["brow" + side], "location", f, (j_s * 0.241, -0.508, 0.168 + bz))
            rot(d["brow" + side], f, 0, br, 0)

            # Cheeks (lift on delight/suppressed laugh, puff out on puff_cheeks!)
            cs = expr["chk_s"] + 0.45 * puff_w
            cz = expr["chk_z"] + 0.010 * puff_w
            key(d["cheek" + side], "location", f, (j_s * 0.382, -0.464 - 0.015 * puff_w, -0.192 + cz))
            key(d["cheek" + side], "scale", f, (cs, cs + 0.5 * puff_w, cs))

        # ── Multi-shape Lip-Sync & Expression Mouth (silent characters stay cleanly still!) ──
        if sp_w > 0.04 and m_open > 0.05:
            # Open articulated cavity + framing lip ring (wide, small, round, spread!)
            sx = 0.72 + 0.34 * m_spread - 0.26 * m_round + 0.16 * m_wide
            sz = 0.20 + 0.85 * m_open + 0.22 * m_wide + 0.12 * m_round
            key(d["mouth"], "scale", f, (sx, 1.0, sz))
            key(d["lipRing"], "scale", f, (sx, 1.0, sz))
            key(d["smile"], "scale", f, (0.001, 0.001, 0.001))
            key(d["frown"], "scale", f, (0.001, 0.001, 0.001))
        else:
            key(d["mouth"], "scale", f, (0.001, 0.001, 0.001))
            key(d["lipRing"], "scale", f, (0.001, 0.001, 0.001))
            if expr["frown"] > expr["smile"] + 0.15:
                key(d["smile"], "scale", f, (0.001, 0.001, 0.001))
                key(d["frown"], "scale", f, (0.85 + 0.25 * expr["frown"], 1.0, 0.90 + 0.20 * expr["frown"]))
            else:
                sm_s = max(0.65, expr["smile"])
                key(d["smile"], "scale", f, (sm_s, 1.0, 0.80 + 0.28 * sm_s))
                key(d["frown"], "scale", f, (0.001, 0.001, 0.001))

        # ── Arms, Elbows, Wrists & Mitten Fingers Acting ──
        for j_s, side in [(-1, "R"), (1, "L")]:
            is_R = side == "R"
            is_L = side == "L"
            hold = any(n == name and side == which and a <= t < b_t for a, b_t, n, which in ep.get("holds", []))

            ax = -4.0 - 22.0 * j_s * stride + 2.5 * breath * j_s
            ay = -j_s * 12.0
            az = 0.0
            ex = -10.0
            ey = 0.0
            f_curl = 0.0

            # Named expressive acting gestures
            if g("ask") > 0 and is_R:
                w_a = g("ask")
                ax -= 38 * w_a; ay -= j_s * 24 * w_a; ex -= 48 * w_a
            if g("point") > 0 and is_R:
                w_a = g("point")
                ax -= 56 * w_a; ay -= j_s * 14 * w_a; ex -= 24 * w_a
            if g("count") > 0 and is_R:
                w_a = g("count")
                ax -= 46 * w_a; ex -= 56 * w_a; az += 14 * sin(6.5 * t) * w_a
            if g("pinch") > 0 and is_R:
                w_a = g("pinch")
                ax -= 58 * w_a; ex -= 46 * w_a; f_curl = 38 * w_a
            if g("steady_lid") > 0:
                w_a = g("steady_lid")
                ax -= 48 * w_a; ex -= 36 * w_a; ay += j_s * 10 * w_a
            if g("apologize") > 0:
                w_a = g("apologize")
                ax -= 28 * w_a; ay += j_s * 16 * w_a; ex -= 64 * w_a
            if g("share") > 0 or g("show") > 0 or g("carry_hamper") > 0 or g("hold_bowl") > 0:
                w_a = max(g("share"), g("show"), g("carry_hamper"), g("hold_bowl"))
                ax -= 48 * w_a; ay += j_s * 14 * w_a; ex -= 44 * w_a
            if g("pull_cart") > 0 and is_R:
                w_a = g("pull_cart")
                ax += 26 * w_a; ex -= 22 * w_a; f_curl = 40 * w_a
            if g("hands_hips") > 0:
                w_a = g("hands_hips")
                ax -= 8 * w_a; ay -= j_s * 34 * w_a; ex -= 62 * w_a; ey += j_s * 42 * w_a
            if g("fold_arms") > 0:
                w_a = g("fold_arms")
                ax -= 36 * w_a; ay += j_s * 24 * w_a; ex -= 78 * w_a; ey += j_s * 34 * w_a
            if g("knock") > 0 and is_R:
                w_a = g("knock")
                tap = abs(sin(12.5 * t))
                ax -= (54 + 14 * tap) * w_a; ex -= (46 + 18 * tap) * w_a; f_curl = 45 * w_a
            if g("remove_crown") > 0 and is_R:
                w_a = g("remove_crown")
                ax -= 95 * w_a; ay -= j_s * 24 * w_a; ex -= 64 * w_a
            if g("lift_cover") > 0 and is_R:
                w_a = g("lift_cover")
                ax -= 62 * w_a; ex -= 32 * w_a; f_curl = 32 * w_a
            if g("tongs_pack") > 0 and is_R:
                w_a = g("tongs_pack")
                ax -= 52 * w_a; ex -= 38 * w_a; ay += j_s * 12 * sin(2.4 * t) * w_a
            if g("draw_card") > 0:
                w_a = g("draw_card")
                if is_L:
                    ax -= 44 * w_a; ex -= 52 * w_a
                else:
                    ax -= 48 * w_a; ex -= 58 * w_a; az += 10 * sin(8 * t) * w_a
            if g("sip_water") > 0 and is_R:
                w_a = g("sip_water")
                ax -= 58 * w_a; ex -= 78 * w_a; ay += j_s * 16 * w_a
            if g("eat_bite") > 0 and is_R:
                w_a = g("eat_bite")
                ax -= 56 * w_a; ex -= 74 * w_a; ay += j_s * 14 * w_a
            if g("cheer") > 0 or g("wave") > 0:
                w_a = max(g("cheer"), g("wave") * (1.0 if is_R else 0.0))
                ax -= 24 * w_a; ay -= j_s * (86 + 10 * sin(8.5 * t)) * w_a; ex -= 20 * w_a
            if g("remember") > 0:
                w_a = g("remember")
                ax -= 32 * w_a; ex -= 56 * w_a

            if hold:
                ax = -50.0; ay = -j_s * 8.0; ex = -52.0; ey = 0.0; f_curl = 36.0

            rot(d["arm" + side], f, ax, ay, az)
            rot(d["elbow" + side], f, ex, ey, 0)
            rot(d["fingers" + side], f, f_curl, 0, 0)


# ── Animate Props, Physical Wheel Rotations, Skirt/Lid/Sail & Attachments ──
# 1. Keyframed world tracks
for pname, track in ep.get("props", {}).items():
    if pname not in P:
        continue
    po = P[pname]
    po.hide_render = False
    po.hide_viewport = False
    for f in range(1, s.frame_end + 1):
        t = (f - 1) / float(FPS)
        v = sample_track(track, t)
        if v is None:
            continue
        key(po, "location", f, (v[0], v[1], v[2]))
        rot(po, f, v[3], v[4], v[5])

# 2. Automatic exact wheel rotation on ToyCart (plus optional free rear-wheel spin for Scene 9!)
if "ToyCart" in ep.get("props", {}):
    cart_track = ep["props"]["ToyCart"]
    w_radius = 0.11
    prev_x = sample_track(cart_track, 0.0)[0]
    roll_deg = float(ep.get("wheel_start_deg", 165.0))  # Starts with blue paint mark nicely visible near bottom-front!
    free_rear_spins = ep.get("free_rear_wheel_spins", [])
    rear_extra_deg = 0.0

    for f in range(1, s.frame_end + 1):
        t = (f - 1) / float(FPS)
        v = sample_track(cart_track, t)
        dx = v[0] - prev_x
        prev_x = v[0]
        roll_deg += math.degrees(dx / w_radius)

        # Scene 9: Milo bats ONLY the free blue-marked rear wheel while front wheel stays chocked!
        rear_delta = 0.0
        for sa, sb, total_spin_deg in free_rear_spins:
            if sa <= t <= sb:
                u = (t - sa) / max(0.1, sb - sa)
                rear_delta += total_spin_deg * smoothstep(u)
            elif t > sb:
                rear_delta += total_spin_deg

        for wn in ("wheelFL", "wheelFR", "wheelBR"):
            rot(P[wn], f, 0, roll_deg, 0)
        rot(P["wheelBL"], f, 0, roll_deg + rear_delta, 0)

# 3. Articulated sub-prop tracks (HamperSkirtFront, HamperLid, SailBend, RibbonTrail, TrayCover, RyanCover, BlueBowlLid)
for sub_name, strack in ep.get("subprops", {}).items():
    if sub_name not in P:
        continue
    so = P[sub_name]
    for f in range(1, s.frame_end + 1):
        t = (f - 1) / float(FPS)
        v = sample_track(strack, t)
        if v is None:
            continue
        if len(v) == 3:
            rot(so, f, v[0], v[1], v[2])
        elif len(v) == 6:
            key(so, "location", f, (v[0], v[1], v[2]))
            rot(so, f, v[3], v[4], v[5])

# 4. Gentle natural wind flutter on RibbonTrail & SailBend when PaperMoonSail is unfolded
if ep.get("wind_flutter", False):
    for f in range(1, s.frame_end + 1):
        t = (f - 1) / float(FPS)
        gust = 1.0
        for ga, gb, gmult in ep.get("wind_gusts", []):
            gust += (gmult - 1.0) * pulse(t, ga, gb, ramp=0.25)
        if "RibbonTrail" in P:
            rot(P["RibbonTrail"], f, 4.0 * sin(5.5 * t) * gust, -6.0 * gust, 10.0 * sin(4.2 * t) * gust)
        if "SailBend" in P and "SailBend" not in ep.get("subprops", {}):
            rot(P["SailBend"], f, 2.5 * sin(3.8 * t) * gust, 10.0 * gust + 5.0 * sin(4.8 * t) * gust, 0)

# 5. Visibility swaps (e.g. ThirdPithaBox enters hamper only after Scene 7; StarPithaRyan5 -> StarPithaRyan4 at bite!)
for pname, vtrack in ep.get("prop_visibility", {}).items():
    if pname not in P:
        continue
    po = P[pname]
    po.hide_render = False
    po.hide_viewport = False
    for f in range(1, s.frame_end + 1):
        t = (f - 1) / float(FPS)
        vis = True
        for vt, flag in vtrack:
            if t >= vt:
                vis = bool(flag)
        sc = (1.0, 1.0, 1.0) if vis else (0.0001, 0.0001, 0.0001)
        key(po, "scale", f, sc)

# 6. Hand / Head Socket Attachments (cleanly binds props to grips or crown sockets with identity inverse!)
for att in ep.get("attachments", []):
    t_a, t_b, pname, actor_n, sock_n, loc_off, rot_off, sc_val = att
    if pname not in P or actor_n not in w.cast or sock_n not in w.cast[actor_n]:
        continue
    po = P[pname]
    sock = w.cast[actor_n][sock_n]
    po.hide_render = False
    po.hide_viewport = False
    po.location = (0, 0, 0)
    po.rotation_euler = (0, 0, 0)
    con = po.constraints.new("CHILD_OF")
    con.target = sock
    con.inverse_matrix.identity()
    con.influence = 0.0
    for f in range(1, s.frame_end + 1):
        t = (f - 1) / float(FPS)
        if t_a <= t <= t_b:
            con.influence = 1.0
            key(po, "location", f, loc_off)
            rot(po, f, rot_off[0], rot_off[1], rot_off[2])
            key(po, "scale", f, (sc_val, sc_val, sc_val))
        else:
            con.influence = 0.0
            key(po, "location", f, (0, 28, -12))
            key(po, "scale", f, (0.0001, 0.0001, 0.0001))
        con.keyframe_insert(data_path="influence", frame=f)


# ── Add Synced Dialogue+Foley Audio into Blender VSE for Instant Scrubbing! ──
mix_wav = out / "Mix.wav"
if mix_wav.is_file():
    if not s.sequence_editor:
        s.sequence_editor_create()
    try:
        rel_audio = "//Mix.wav"
        s.sequence_editor.sequences.new_sound(name="SequenceMix", filepath=rel_audio, channel=1, frame_start=1)
        s.use_audio_scrub = True
        s.sync_mode = "AUDIO_SYNC"
    except Exception as ex:
        print("VSE audio warning:", ex)


# ── Configure Viewport & Save Editable .blend ──
for area in b.context.screen.areas:
    if area.type == "VIEW_3D":
        area.spaces.active.region_3d.view_perspective = "CAMERA"
        area.spaces.active.overlay.show_overlays = False
s.frame_set(1)
b.context.preferences.filepaths.save_version = 0
b.ops.wm.save_as_mainfile(filepath=str(out / "Episode.blend"), compress=True)
print(f"Built {out / 'Episode.blend'} ({s.frame_end} frames @ {FPS}fps, lighting={ep.get('lighting')})")
