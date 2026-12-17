"""Lantern Lane v2 | Upgraded 3D cast, facial/eyelid/mouth rigs, Milo, veranda courtyard, and Episode 01 props.

Preserves original character silhouettes and colors while adding:
- Curved upper/lower eyelid arcs (no eye-squashing blinks) and independent gaze/brows/cheeks
- Anchored multi-shape mouth controls (closed, small, wide, round, spread, smile, frown)
- Clearance fixes: Dadu's moustache clear of lips, glasses clear of eyes; Noor's scarf clear of cheeks
- Mitten/finger shapes and hand grip sockets for prop constraints
- Milo separate left/right ears, 3-segment tail, delayed bell pivot, curved eyelids, yawn mouth
- Village courtyard with shallow slope, shaded veranda, low food table, carved wooden gate,
  neighbour doorway/path, clean woven mat, warm glowing windows, lanterns, and 5 time-of-day lighting states
- Custom Episode 01 mystery & iftar props (red 4-wheel cart w/ blue rear wheel mark, wooden chock,
  yellow hamper w/ fabric skirt/lift & blue ribbon, turquoise paper moon-and-star sail + folded crown,
  pithas, separate covered plate, clean tongs, Noor's card, Dadu's cloth, covered blue bowl, star pithas,
  track marks & paw prints, and Scene 9 iftar table set).
"""
from __future__ import annotations

import math
import random
from math import cos, pi, radians as rad, sin

import bpy as b
from mathutils import Vector

s = b.context.scene
materials = {}
shapes = {}
cast = {}
set_refs = {}
prop_refs = {}
G = None

# Palette
milk = "FFF1CF"
ink = "251629"
coal = "382532"
gold = "FFBB43"
rust = "BC4C28"
cream = "FFF6E7"


def reset_scene():
    global s, materials, shapes, cast, set_refs, prop_refs, G
    b.ops.wm.read_factory_settings(use_empty=True)
    s = b.context.scene
    b.context.preferences.edit.use_global_undo = False
    materials = {}
    shapes = {}
    cast = {}
    set_refs = {}
    prop_refs = {}
    G = None


def ground_z(x: float, y: float = 0.0) -> float:
    """Shallow courtyard slope running gently down from veranda/table (X=-2.5) toward mat/gate (X=+2.0)."""
    # Linear shallow slope ~2.2 degrees across courtyard play zone, smoothly flattened outside
    clamped_x = max(-3.0, min(2.6, x))
    return (2.2 - clamped_x) * 0.022


def group(name: str):
    global G
    G = b.data.collections.new(name)
    s.collection.children.link(G)
    return G


def mat(c: str, style: str = "clay", emit: float = 0.0, alpha: float = 1.0):
    key = (c, style, round(emit, 2), round(alpha, 2))
    if key in materials:
        return materials[key]
    m = b.data.materials.new(f"LL_{c}_{style}")
    rgb = [(int(c[i:i + 2], 16) / 255.0) ** 2.2 for i in (0, 2, 4)] + [1.0]
    m.diffuse_color = rgb
    m.use_nodes = True
    nt = m.node_tree
    bs = nt.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value = rgb

    # Soft restrained specular & roughness per material class
    if style == "eye":
        bs.inputs["Roughness"].default_value = 0.06
        if "Specular IOR Level" in bs.inputs:
            bs.inputs["Specular IOR Level"].default_value = 0.65
    elif style == "metal":
        bs.inputs["Metallic"].default_value = 0.72
        bs.inputs["Roughness"].default_value = 0.28
    elif style == "ceramic":
        bs.inputs["Roughness"].default_value = 0.24
        if "Specular IOR Level" in bs.inputs:
            bs.inputs["Specular IOR Level"].default_value = 0.48
    elif style == "paper":
        bs.inputs["Roughness"].default_value = 0.84
        if "Specular IOR Level" in bs.inputs:
            bs.inputs["Specular IOR Level"].default_value = 0.16
    elif style in ("fabric", "wood", "plaster", "sand", "mat"):
        bs.inputs["Roughness"].default_value = 0.82 if style in ("fabric", "mat") else 0.78
        if "Specular IOR Level" in bs.inputs:
            bs.inputs["Specular IOR Level"].default_value = 0.20
        # Restrained procedural micro-texture (subtle bump + slight color variation)
        tc = nt.nodes.new("ShaderNodeTexCoord")
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = {
            "fabric": 42.0,
            "mat": 55.0,
            "wood": 14.0,
            "plaster": 9.0,
            "sand": 24.0,
        }[style]
        noise.inputs["Detail"].default_value = 5.0
        noise.inputs["Roughness"].default_value = 0.62
        if style == "wood":
            mp = nt.nodes.new("ShaderNodeMapping")
            mp.inputs["Scale"].default_value = (1.0, 7.0, 1.0)
            nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
            nt.links.new(mp.outputs["Vector"], noise.inputs["Vector"])
        else:
            nt.links.new(tc.outputs["Object"], noise.inputs["Vector"])

        # Gentle color variation (+/- 4%)
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.inputs["Factor"].default_value = 0.08 if style != "wood" else 0.14
        mix.inputs[6].default_value = rgb
        dark_rgb = [v * 0.78 for v in rgb[:3]] + [1.0]
        mix.inputs[7].default_value = dark_rgb
        nt.links.new(noise.outputs["Fac"], mix.inputs["Factor"])
        nt.links.new(mix.outputs[2], bs.inputs["Base Color"])

        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = {
            "fabric": 0.08,
            "mat": 0.14,
            "wood": 0.10,
            "plaster": 0.09,
            "sand": 0.07,
        }[style]
        bump.inputs["Distance"].default_value = 0.012
        nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bs.inputs["Normal"])
    else:
        bs.inputs["Roughness"].default_value = 0.32 if c in ("251629", "332338") else 0.74
        if "Specular IOR Level" in bs.inputs:
            bs.inputs["Specular IOR Level"].default_value = 0.25

    if emit > 0.0:
        if "Emission Color" in bs.inputs:
            bs.inputs["Emission Color"].default_value = rgb
            bs.inputs["Emission Strength"].default_value = emit

    if alpha < 0.99:
        bs.inputs["Alpha"].default_value = alpha
        if hasattr(m, "blend_method"):
            try:
                m.blend_method = "BLEND"
            except Exception:
                pass

    materials[key] = m
    return m


def obj(n: str, p, v, mesh=None):
    if p:
        n = p.name.split(".")[0] + "." + n
    o = b.data.objects.new(n, mesh)
    G.objects.link(o)
    o.parent = p
    o.location = v
    if not mesh:
        o.empty_display_type = "PLAIN_AXES"
        o.empty_display_size = 0.075
    return o


def geo(c: str, vs, fs, smooth: bool = True, style: str = "clay", emit: float = 0.0, alpha: float = 1.0):
    me = b.data.meshes.new("LL_" + c)
    me.from_pydata(vs, [], fs)
    me.update()
    for f in me.polygons:
        f.use_smooth = smooth
    me.materials.append(mat(c, style=style, emit=emit, alpha=alpha))
    return me


def ring(p, n: str, v, rows, c: str, N: int = 32, style: str = "clay", emit: float = 0.0, cap_bottom=True, cap_top=True):
    vs = []
    fs = []
    for j, row in enumerate(rows):
        z, x, y, *off = row
        yo = off[0] if off else 0.0
        for i in range(N):
            a = i * 2 * pi / N
            vs.append((x * cos(a), y * sin(a) + yo, z))
            if j:
                u = (j - 1) * N + i
                w = (j - 1) * N + (i + 1) % N
                fs.append((u, w, w + N, u + N))
    if cap_bottom:
        fs.append(tuple(reversed(range(N))))
    if cap_top:
        fs.append(tuple(range(len(vs) - N, len(vs))))
    return obj(n, p, v, geo(c, vs, fs, smooth=True, style=style, emit=emit))


def ball(p, n: str, v, scale, c: str, r=(0, 0, 0), N: int = 24, style: str = "clay", emit: float = 0.0, alpha: float = 1.0):
    key = ("ball", c, N, style, round(emit, 2), round(alpha, 2))
    if key not in shapes:
        vs = [(0, 0, -1)]
        fs = []
        for j in range(1, N // 2):
            a = pi * (j / (N // 2) - 0.5)
            for i in range(N):
                h = i * 2 * pi / N
                vs.append((cos(a) * cos(h), cos(a) * sin(h), sin(a)))
                u = 1 + (j - 1) * N + i
                w = 1 + (j - 1) * N + (i + 1) % N
                if j == 1:
                    fs.append((0, w, u))
                else:
                    fs.append((u - N, w - N, w, u))
        top = len(vs)
        vs.append((0, 0, 1))
        for i in range(N):
            fs.append((top - N + i, top - N + (i + 1) % N, top))
        shapes[key] = geo(c, vs, fs, smooth=True, style=style, emit=emit, alpha=alpha)
    o = obj(n, p, v, shapes[key])
    o.scale = scale
    o.rotation_euler = r
    return o


def dome_lid(p, n: str, v, scale, c: str, upper: bool = True, N: int = 20, style: str = "clay"):
    """Curved eyelid shell hemisphere (covers front half of eyeball cleanly when rotated)."""
    key = ("lid", c, upper, N, style)
    if key not in shapes:
        vs = []
        fs = []
        rows = 6
        # Hemisphere spanning front (-Y) and either upper (+Z) or lower (-Z), wrapping 100 deg for seamless closed cover
        for j in range(rows + 1):
            frac = j / rows
            if upper:
                lat = -0.04 + frac * (pi * 0.56)
            else:
                lat = 0.04 - frac * (pi * 0.56)
            for i in range(N + 1):
                # Front arc from -pi to 0 around -Y
                lon = -pi + (i / N) * pi
                vs.append((cos(lat) * cos(lon), cos(lat) * sin(lon), sin(lat)))
        stride = N + 1
        for j in range(rows):
            for i in range(N):
                a = j * stride + i
                b_i = a + 1
                c_i = a + stride + 1
                d_i = a + stride
                fs.append((a, b_i, c_i, d_i) if upper else (a, d_i, c_i, b_i))
        shapes[key] = geo(c, vs, fs, smooth=True, style=style)
    o = obj(n, p, v, shapes[key])
    o.scale = scale
    return o


def box(p, n: str, v, size, c: str, B: float = 0.025, r=(0, 0, 0), style: str = "clay", emit: float = 0.0, alpha: float = 1.0):
    x, y, z = [u / 2.0 for u in size]
    vs = [(a * x, d * y, h * z) for h in (-1, 1) for a, d in [(-1, -1), (1, -1), (1, 1), (-1, 1)]]
    fs = [(3, 2, 1, 0), (4, 5, 6, 7)] + [(i, (i + 1) % 4, (i + 1) % 4 + 4, i + 4) for i in range(4)]
    o = obj(n, p, v, geo(c, vs, fs, False, style=style, emit=emit, alpha=alpha))
    o.rotation_euler = r
    if B:
        m = o.modifiers.new("Soft edges", "BEVEL")
        m.width = B
        m.segments = 3
        m.harden_normals = True
    return o


def line(p, n: str, pts, c: str, w: float, closed: bool = False, style: str = "clay"):
    d = b.data.curves.new(n, "CURVE")
    d.dimensions = "3D"
    d.resolution_u = 8
    d.bevel_depth = w
    d.bevel_resolution = 3
    d.use_fill_caps = True
    q = d.splines.new("BEZIER")
    q.bezier_points.add(len(pts) - 1)
    q.use_cyclic_u = closed
    for a, t in zip(q.bezier_points, pts):
        a.co = t
        a.handle_left_type = "AUTO"
        a.handle_right_type = "AUTO"
    d.materials.append(mat(c, style=style))
    return obj(n, p, (0, 0, 0), d)


def hoop(p, n: str, x, y, z, a, h, c: str, w: float, tilt=0.0):
    return line(p, n, [(x + a * cos(i * pi / 6), y + tilt * cos(i * pi / 6), z + h * sin(i * pi / 6)) for i in range(12)], c, w, True, style="metal")


def cylinder(p, n: str, v, radius: float, height: float, c: str, N: int = 24, r=(0, 0, 0), style: str = "wood", emit: float = 0.0):
    o = ring(p, n, v, [(-height / 2.0, radius, radius), (height / 2.0, radius, radius)], c, N=N, style=style, emit=emit)
    o.rotation_euler = r
    return o


def contact_shadow(p, n: str, v, sx: float, sy: float):
    """Subtle grounded shadow disc directly under shoes/paws/wheels for crisp contact grounding."""
    o = ball(p, n, v, (sx, sy, 0.004), "523C28", N=16, style="sand", alpha=0.35)
    o.visible_shadow = False
    return o


def human(name: str, skin: str, shirt: str, light: str, legs: str):
    group("CAST | " + name)
    D = cast[name] = {}
    root = D["ROOT"] = obj(name, None, (0, 0, 0))
    dad = name == "Dadu"
    girl = name == "Noor"
    hair = "E3DACC" if dad else "372131"

    # Ground contact shadow anchor (moves with root XY)
    D["shadow"] = contact_shadow(root, "groundShadow", (0, -0.02, 0.004), 0.44, 0.34)

    # Legs & planted shoes
    for j in [-1, 1]:
        k = "L" if j > 0 else "R"
        u = D["hip" + k] = obj("hip" + k, root, (j * 0.186, 0, 0.72))
        ball(u, "trouser", (0, 0, -0.137), (0.148, 0.15, 0.249), legs, style="fabric")
        l = D["knee" + k] = obj("knee" + k, u, (0, 0, -0.298))
        ball(l, "shin", (0, 0, -0.126), (0.127, 0.128, 0.213), legs, style="fabric")
        ball(l, "sock", (0, 0, -0.203), (0.13, 0.132, 0.05), milk, style="fabric")
        f = D["foot" + k] = obj("foot" + k, l, (0, 0, -0.268))
        ball(f, "shoe", (0, -0.049, -0.013), (0.156, 0.222, 0.126), "7E3927" if dad else "A94234" if girl else "204055")
        ball(f, "sole", (0, -0.05, -0.088), (0.158, 0.226, 0.064), milk)
        line(f, "trim", [(-0.083, -0.18, 0.056), (0, -0.19, 0.08), (0.083, -0.18, 0.056)], gold, 0.018)

    body = D["body"] = obj("body", root, (0, 0, 0.676))
    hem = -0.24 if girl else -0.116
    ring(
        body, "tunic", (0, 0, 0),
        [(hem, 0.393, 0.282), (hem + 0.02, 0.413, 0.30), (0.19, 0.349, 0.267), (0.45, 0.342, 0.23), (0.57, 0.293, 0.192), (0.61, 0.17, 0.15)],
        shirt, style="fabric",
    )
    ring(body, "border", (0, 0, 0), [(hem + 0.037, 0.414, 0.301), (hem + 0.071, 0.408, 0.299)], light, style="fabric")
    if girl:
        for i in range(-4, 5):
            a = i * 0.282
            ball(body, "embroidery", (0.395 * sin(a), -0.294 * cos(a), hem + 0.119), (0.022, 0.021, 0.022), gold, N=12)
    box(body, "placket", (0, -0.261, 0.31), (0.092, 0.035, 0.413), light, 0.015, (-0.146, 0, 0), style="fabric")
    for i in range(3):
        ball(body, "button", (0, -0.295 + 0.014 * i, 0.204 + 0.105 * i), (0.027, 0.021, 0.027), gold, N=16, style="metal")
    ball(body, "neck", (0, 0, 0.6), (0.171, 0.162, 0.178), skin)
    ring(body, "collar", (0, 0, 0.565), [(0, 0.224, 0.207), (0.078, 0.19, 0.176)], light, style="fabric")

    # Articulated arms + mitten/finger hands + grip sockets
    for j in [-1, 1]:
        k = "L" if j > 0 else "R"
        a = D["arm" + k] = obj("arm" + k, body, (j * 0.333, 0, 0.494))
        a.rotation_euler.y = -j * 0.20
        ball(a, "sleeve", (0, 0, -0.105), (0.129, 0.145, 0.217), shirt, style="fabric")
        e = D["elbow" + k] = obj("elbow" + k, a, (0, 0, -0.269))
        ball(e, "lowerSleeve", (0, 0, -0.086), (0.113, 0.122, 0.179), shirt, style="fabric")
        ball(e, "cuff", (0, 0, -0.195), (0.116, 0.127, 0.064), light, style="fabric")
        f = D["hand" + k] = obj("hand" + k, e, (0, 0, -0.221))
        ball(f, "palm", (0, 0, -0.068), (0.096, 0.095, 0.112), skin)
        # Articulated mitten finger pad + thumb for pinching, pointing, counting, steadying
        fing = D["fingers" + k] = obj("fingers" + k, f, (0, -0.015, -0.128))
        ball(fing, "mitten", (0, 0, -0.036), (0.076, 0.056, 0.075), skin)
        # Subtle index finger bump for pointing/counting
        ball(fing, "indexTip", (-j * 0.038, -0.018, -0.062), (0.030, 0.030, 0.056), skin)
        thumb = D["thumb" + k] = obj("thumb" + k, f, (-j * 0.058, -0.068, -0.058))
        ball(thumb, "thumbMesh", (0, 0, -0.018), (0.044, 0.048, 0.076), skin, (-0.38, 0, 0))
        D["grip" + k] = obj("grip" + k, f, (0, -0.06, -0.11))

    # Head & face hierarchy
    pivot = D["head"] = obj("head", body, (0, 0, 0.64))
    h = D["faceRoot"] = obj("face", pivot, (0, 0, 0.494))
    if girl:
        # Adjusted scarf & lining cleanly clear of Noor's cheeks & chin
        ball(h, "veil", (0, 0.085, -0.08), (0.745, 0.660, 0.812), "704096", N=40, style="fabric")
        ring(h, "cape", (0, 0, 0), [(-0.864, 0.41, 0.27), (-0.79, 0.504, 0.356), (-0.52, 0.635, 0.464), (-0.25, 0.68, 0.514)], "8753B5", style="fabric")
        ball(h, "scarf", (0, -0.055, -0.575), (0.625, 0.505, 0.235), "A87ADA", style="fabric")
        ball(h, "lining", (0, -0.165, -0.010), (0.692, 0.558, 0.702), "D6A6F4", N=40, style="fabric")
        ball(h, "bonnet", (0, -0.130, -0.025), (0.642, 0.552, 0.652), "573169", N=40, style="fabric")
    else:
        ball(h, "hair", (0, 0.079, 0.188), (0.689, 0.575, 0.574), hair, N=36)
        for j in [-1, 1]:
            ball(h, "ear", (j * 0.635, 0, -0.054), (0.127, 0.099, 0.142), skin)
            ball(h, "innerEar", (j * 0.683, -0.082, -0.064), (0.057, 0.019, 0.076), "CA6951")
            ball(h, "sideburn", (j * 0.579, -0.041, 0.154), (0.108, 0.17, 0.243), hair)

    a = D["features"] = obj("features", h, (0, -0.312 if girl else 0, -0.048 if girl else 0))
    if girl:
        a.scale = (0.914, 0.98, 0.919)
    ball(a, "skin", (0, 0, 0), (0.648, 0.567, 0.615), skin, N=48)
    ball(a, "chin", (0, -0.047, -0.146), (0.608, 0.531, 0.446), skin, N=40)

    if dad:
        # Beard positioned cleanly below mouth so lower lip never clips
        ball(a, "beard", (0, -0.125, -0.308), (0.580, 0.468, 0.405), hair, N=40)
        for i in range(-3, 4):
            ball(a, "curl", (i * 0.116, -0.398 + 0.015 * i * i, -0.535 + 0.019 * i * i), (0.137, 0.145, 0.177), hair)
        ring(h, "tupi", (0, 0, 0.395), [(0, 0.625, 0.554), (0.05, 0.65, 0.574), (0.23, 0.574, 0.52), (0.301, 0.496, 0.434), (0.338, 0.19, 0.17), (0.34, 0.01, 0.01)], cream, style="fabric")
        ring(h, "weave", (0, 0, 0.44), [(0, 0.652, 0.578), (0.043, 0.641, 0.565)], "DEAD65", style="fabric")
        for i in range(-6, 7):
            t = i * 0.23
            ball(h, "stitch", (0.61 * sin(t), -0.558 * cos(t), 0.554), (0.027, 0.023, 0.041), "DEAD65", N=12)

    if name == "Ryan":
        for i in range(-3, 4):
            t = i * 0.284
            ball(h, "lock", (0.623 * sin(t), -0.458 * cos(t), 0.415 + 0.064 * sin(4 * t)), (0.191, 0.153, 0.169 + 0.041 * cos(4 * t)), hair, (0.05, -0.45, 0))
        ball(h, "quiff", (-0.106, -0.217, 0.595), (0.401, 0.298, 0.206), hair, (0, -0.28, 0))
        for i in [-1, 1]:
            ball(h, "tuft", (0.15 * i, 0, 0.671), (0.083, 0.138, 0.214), hair, (0.2, i * 0.69, 0))
        # Crown socket atop Ryan's curls for Scene 5-6 crooked paper crown
        D["crownSocket"] = obj("crownSocket", h, (0.02, -0.10, 0.72))

    if girl:
        for i in range(5):
            ball(h, "petal", (0.49 + 0.077 * sin(i * 1.257), -0.495, -0.47 + 0.077 * cos(i * 1.257)), (0.06, 0.038, 0.061), milk)
        ball(h, "brooch", (0.49, -0.543, -0.47), (0.058, 0.029, 0.058), gold)

    # Eyes with curved upper & lower eyelid shells + independent gaze + cheeks + brows
    lid_skin = skin
    for j in [-1, 1]:
        k = "L" if j > 0 else "R"
        eye = D["eye" + k] = obj("eye" + k, a, (j * 0.238, -0.525, -0.036))
        eye.rotation_euler.z = j * 0.29
        ball(eye, "eyeWhite", (0, 0, 0), (0.118, 0.056, 0.145), cream, style="eye")
        gaze = D["look" + k] = obj("look" + k, eye, (0, -0.040, 0))
        ball(gaze, "iris", (0, 0, 0), (0.092, 0.044, 0.120), "633224", style="eye")
        ball(gaze, "pupil", (0, -0.020, 0.010), (0.076, 0.044, 0.100), ink, style="eye")
        ball(gaze, "glint", (-0.030, -0.062, 0.060), (0.030, 0.012, 0.032), "FFFFFF", N=16, style="eye", emit=0.35)
        ball(gaze, "spark", (0.031, -0.060, -0.026), (0.014, 0.009, 0.014), cream, N=12, style="eye", emit=0.25)

        # Curved eyelid arcs pivoting cleanly around eye center (Y=0.118 cleanly clears pupil & glint at -0.108!)
        up_piv = D["lidUp" + k] = obj("lidUp" + k, eye, (0, 0.004, 0.002))
        dome_lid(up_piv, "upperLid", (0, 0, 0), (0.132, 0.118, 0.164), lid_skin, upper=True)
        # Clean curved upper lash line tucked neatly inside eye width
        line(up_piv, "lash", [(-0.092, -0.072, 0.004), (0, -0.120, 0.006), (0.092, -0.072, 0.004)], coal, 0.008)
        up_piv.rotation_euler.x = rad(-96)  # Fully tucked back when eyes open

        lo_piv = D["lidLo" + k] = obj("lidLo" + k, eye, (0, 0.004, -0.002))
        dome_lid(lo_piv, "lowerLid", (0, 0, 0), (0.130, 0.114, 0.156), lid_skin, upper=False)
        lo_piv.rotation_euler.x = rad(96)  # Fully tucked down when eyes open

        # Brow pivot (supports height & tilt independently per side for raised single eyebrow!)
        brow = D["brow" + k] = obj("brow" + k, a, (j * 0.241, -0.508, 0.168))
        line(brow, "browArc", [(-0.095, -0.024 * j, -0.006), (0, -0.016, 0.020), (0.095, 0.038 * j, -0.014)], "69555A" if dad else hair, 0.024)

        # Articulated cheek pivot (can lift for smiles/suppressed laugh or puff out in Scene 7!)
        chk = D["cheek" + k] = obj("cheek" + k, a, (j * 0.382, -0.464, -0.192))
        ball(chk, "cheekBlush", (0, 0, 0), (0.096, 0.028, 0.050), "EB816A", (0, 0, j * 0.60))

        if dad:
            # Glasses rims pushed cleanly forward clear of eyes & eyelids!
            hoop(a, "rim", j * 0.244, -0.668, -0.030, 0.196, 0.196, "493143", 0.018, 0.032 * j)
            line(a, "temple", [(j * 0.432, -0.630, 0), (j * 0.608, -0.31, 0.022), (j * 0.664, 0, 0.035)], "493143", 0.017, style="metal")

    if dad:
        line(a, "bridge", [(-0.054, -0.702, -0.024), (0, -0.715, 0.004), (0.054, -0.702, -0.024)], coal, 0.015, style="metal")
        # Moustache raised clearly above lips & mouth opening (zero collision!)
        for j in [-1, 1]:
            ball(a, "moustache", (0.118 * j, -0.600, -0.198), (0.150, 0.070, 0.054), "FFFAEC", (0, j * 0.20, 0))

    ball(a, "nose", (0, -0.578, -0.132), (0.098 if dad else 0.064, 0.064, 0.055), "CF7453" if dad else skin)

    # Upgraded anchored multi-shape Mouth System (no disappearing mouth, no floating!)
    my = -0.592 if dad else -0.540
    mz = -0.328 if dad else -0.278
    m_root = D["mouthRoot"] = obj("mouthRoot", a, (0, my, mz))

    # Open cavity (scaled smoothly from closed -> small -> wide / round / spread)
    mouth = D["mouth"] = obj("mouth", m_root, (0, 0.008, 0))
    ball(mouth, "inside", (0, 0.004, 0), (0.112, 0.036, 0.072), "5E2330")
    ball(mouth, "tongue", (0, -0.018, -0.032), (0.074, 0.014, 0.028), "EF7978")
    ball(mouth, "teeth", (0, -0.018, 0.038), (0.086, 0.012, 0.024), cream)
    mouth.scale = (0.001, 0.001, 0.001)

    # Lip ring that frames open mouth cleanly so cavity never floats
    lip_ring = D["lipRing"] = obj("lipRing", m_root, (0, -0.006, 0))
    hoop(lip_ring, "lipRim", 0, 0, 0, 0.104, 0.066, "7C3132", 0.014, 0.0)
    lip_ring.scale = (0.001, 0.001, 0.001)

    # Closed smile lip curve (visible when lips closed or smiling/suppressed laugh)
    smile = D["smile"] = obj("smile", m_root, (0, -0.010, 0))
    line(smile, "lips", [(-0.112, 0.012, 0.024), (0, -0.010, -0.018), (0.112, 0.012, 0.024)], "742C2D", 0.016)

    # Concern / sheepish / serious closed mouth curve (flat or slight downturn)
    frown = D["frown"] = obj("frown", m_root, (0, -0.010, -0.004))
    line(frown, "frownLips", [(-0.095, 0.010, -0.016), (0, -0.010, 0.010), (0.095, 0.010, -0.016)], "742C2D", 0.015)
    frown.scale = (0.001, 0.001, 0.001)

    root.scale = (1.0, 1.0, 1.0) if not dad else (1.22, 1.22, 1.22)
    return D


def kitten():
    group("CAST | Milo")
    D = cast["Milo"] = {}
    root = D["ROOT"] = obj("Milo", None, (0, 0, 0))
    fur = "F18A2B"

    D["shadow"] = contact_shadow(root, "miloShadow", (0, 0.0, 0.004), 0.30, 0.34)

    for i in [-1, 1]:
        for j in [-1, 1]:
            k = ("L" if i > 0 else "R") + ("F" if j < 0 else "B")
            leg = D["leg" + k] = obj("leg" + k, root, (i * 0.148, j * 0.171, 0.249))
            ball(leg, "leg", (0, 0, -0.08), (0.095, 0.094, 0.155), fur, style="fabric")
            ball(leg, "paw", (0, -0.032, -0.18), (0.10, 0.123, 0.073), milk)

    body = D["body"] = obj("body", root, (0, 0, 0.30))
    ball(body, "fur", (0, 0.028, 0.054), (0.274, 0.344, 0.31), fur, style="fabric")

    # 3-segment articulated tail for slow expressive tail-tip motion
    t0 = D["tail"] = obj("tail", body, (0, 0.26, 0.04))
    line(t0, "tailSeg0", [(0, 0, 0), (0.08, 0.14, 0.12), (0.16, 0.19, 0.24)], fur, 0.060)
    t1 = D["tailMid"] = obj("tailMid", t0, (0.16, 0.19, 0.24))
    line(t1, "tailSeg1", [(0, 0, 0), (0.10, 0.03, 0.14), (0.15, -0.01, 0.24)], fur, 0.056)
    t2 = D["tailTip"] = obj("tailTip", t1, (0.15, -0.01, 0.24))
    ball(t2, "tip", (0.02, -0.01, 0.04), (0.068, 0.068, 0.105), cream)

    # Green collar & separate swinging bell pivot (moves a beat after chest!)
    ball(body, "band", (0, -0.145, 0.208), (0.289, 0.251, 0.094), "178577", style="fabric")
    bell = D["bell"] = obj("bell", body, (0, -0.355, 0.188))
    ball(bell, "bellSphere", (0, -0.042, -0.034), (0.060, 0.054, 0.060), gold, style="metal")

    h = D["head"] = obj("head", body, (0, -0.191, 0.445))
    ball(h, "face", (0, 0, 0), (0.416, 0.34, 0.334), fur, N=36, style="fabric")

    # Crown socket for Scene 9 folded paper crescent crown
    D["crownSocket"] = obj("crownSocket", h, (0, -0.03, 0.34))

    for j in [-1, 1]:
        k = "L" if j > 0 else "R"
        # Separately articulated left & right ears!
        ear = D["ear" + k] = obj("ear" + k, h, (j * 0.245, 0, 0.173))
        ear.rotation_euler.y = j * 0.283
        ring(ear, "outer", (0, 0, 0), [(0, 0.151, 0.123), (0.266, 0.024, 0.029), (0.278, 0.008, 0.01)], fur)
        ring(ear, "inner", (0, -0.056, 0.024), [(0, 0.108, 0.076), (0.201, 0.009, 0.013)], "E77965")

        ball(h, "patch", (j * 0.084, -0.296, -0.107), (0.13, 0.056, 0.095), cream)

        e = D["eye" + k] = obj("eye" + k, h, (j * 0.166, -0.304, 0.016))
        ball(e, "pupil", (0, 0, 0), (0.064, 0.036, 0.088), ink, style="eye")
        ball(e, "glint", (-0.016, -0.034, 0.034), (0.019, 0.010, 0.019), cream, style="eye", emit=0.35)
        # Curved fur-colored upper + lower eyelids for Milo's slow blink (Y=0.056 clears glint at -0.044)
        mlid = D["lidUp" + k] = obj("lidUp" + k, e, (0, 0.004, 0.002))
        dome_lid(mlid, "miloLidUp", (0, 0, 0), (0.076, 0.058, 0.104), fur, upper=True, N=16)
        mlid.rotation_euler.x = rad(-96)
        mlid_lo = D["lidLo" + k] = obj("lidLo" + k, e, (0, 0.004, -0.002))
        dome_lid(mlid_lo, "miloLidLo", (0, 0, 0), (0.074, 0.056, 0.100), fur, upper=False, N=16)
        mlid_lo.rotation_euler.x = rad(96)

        for q in [-1, 1]:
            line(h, "whisker", [(j * 0.172, -0.326, -0.098), (j * 0.311, -0.307, -0.097 + q * 0.042), (j * 0.464, -0.279, -0.11 + q * 0.069)], coal, 0.005)

    for i in [-1, 0, 1]:
        ball(h, "stripe", (0.094 * i, -0.255, 0.209), (0.03, 0.018, 0.089), rust, (-0.66, 0, 0))
    ball(h, "nose", (0, -0.361, -0.068), (0.046, 0.025, 0.028), coal)

    # Small cat mouth for sleepy yawn in Scene 9
    mm = D["mouth"] = obj("miloMouth", h, (0, -0.342, -0.142))
    ball(mm, "miloInside", (0, 0, 0), (0.052, 0.022, 0.056), "8A3442")
    ball(mm, "miloTongue", (0, -0.014, -0.024), (0.034, 0.010, 0.020), "EF7978")
    mm.scale = (0.001, 0.001, 0.001)
    return D


def actors_v2():
    human("Ryan", "C88054", "098A87", "6CD6BA", "203748")
    human("Noor", "DF9669", "783C9D", "DBABEF", "443666")
    human("Dadu", "B86D45", "FFE1A3", "BE7133", "976342")
    kitten()


# Lighting presets advancing smoothly from late afternoon -> blue twilight with warm windows & lanterns
LIGHTING_PRESETS = {
    "afternoon_warm": {
        "sky_hex": "9CE5E7",
        "world_rgb": (0.76, 0.87, 1.0, 1.0),
        "world_str": 0.78,
        "key_pos": (-4.5, -5.0, 6.2),
        "key_energy": 680.0,
        "key_rgb": (1.0, 0.87, 0.68),
        "fill_pos": (3.2, -2.5, 4.8),
        "fill_energy": 420.0,
        "fill_rgb": (0.88, 0.93, 1.0),
        "rim_energy": 280.0,
        "rim_rgb": (1.0, 0.90, 0.68),
        "lantern_emit": 0.45,
        "lantern_light": 12.0,
        "window_hex": "3B5A64",
        "window_emit": 0.05,
        "exposure": -0.28,
    },
    "golden_late": {
        "sky_hex": "F3C892",
        "world_rgb": (0.95, 0.80, 0.64, 1.0),
        "world_str": 0.68,
        "key_pos": (-6.0, -4.2, 4.4),
        "key_energy": 740.0,
        "key_rgb": (1.0, 0.78, 0.48),
        "fill_pos": (3.5, -2.8, 4.5),
        "fill_energy": 340.0,
        "fill_rgb": (0.76, 0.86, 1.0),
        "rim_energy": 320.0,
        "rim_rgb": (1.0, 0.78, 0.45),
        "lantern_emit": 1.4,
        "lantern_light": 38.0,
        "window_hex": "7D6E52",
        "window_emit": 0.25,
        "exposure": -0.30,
    },
    "sunset_amber": {
        "sky_hex": "E99B72",
        "world_rgb": (0.86, 0.62, 0.56, 1.0),
        "world_str": 0.56,
        "key_pos": (-6.5, -3.5, 3.6),
        "key_energy": 680.0,
        "key_rgb": (1.0, 0.68, 0.38),
        "fill_pos": (3.8, -3.2, 4.4),
        "fill_energy": 320.0,
        "fill_rgb": (0.62, 0.74, 0.98),
        "rim_energy": 340.0,
        "rim_rgb": (1.0, 0.72, 0.40),
        "lantern_emit": 2.8,
        "lantern_light": 75.0,
        "window_hex": "F5B952",
        "window_emit": 0.95,
        "exposure": -0.25,
    },
    "dusk_blue": {
        "sky_hex": "5C6D9C",
        "world_rgb": (0.34, 0.44, 0.72, 1.0),
        "world_str": 0.46,
        "key_pos": (-4.0, -4.5, 4.8),
        "key_energy": 420.0,
        "key_rgb": (1.0, 0.78, 0.50),
        "fill_pos": (3.8, -3.4, 5.0),
        "fill_energy": 320.0,
        "fill_rgb": (0.45, 0.60, 0.96),
        "rim_energy": 260.0,
        "rim_rgb": (1.0, 0.80, 0.46),
        "lantern_emit": 4.8,
        "lantern_light": 135.0,
        "window_hex": "FFC55C",
        "window_emit": 2.4,
        "exposure": -0.18,
    },
    "blue_twilight": {
        "sky_hex": "24355E",
        "world_rgb": (0.16, 0.25, 0.52, 1.0),
        "world_str": 0.38,
        "key_pos": (-3.0, -4.2, 4.5),
        "key_energy": 360.0,
        "key_rgb": (1.0, 0.80, 0.50),
        "fill_pos": (3.5, -3.2, 5.2),
        "fill_energy": 290.0,
        "fill_rgb": (0.38, 0.54, 0.96),
        "rim_energy": 260.0,
        "rim_rgb": (1.0, 0.82, 0.48),
        "lantern_emit": 6.5,
        "lantern_light": 185.0,
        "window_hex": "FFD16E",
        "window_emit": 3.4,
        "exposure": -0.12,
    },
}


def scene_v2(lighting: str = "afternoon_warm"):
    lp = LIGHTING_PRESETS[lighting]
    group("SET | Banyan courtyard v2")
    R = random.Random(58)
    green = ["78B442", "409458", "A5C946", "32866B"]

    # Earth & shallow-sloped courtyard sand pad
    earth = ball(None, "earth", (0, 0, -0.42), (26, 26, 0.363), "AACC66", N=64, style="sand")
    # Sloped courtyard ground plane matching ground_z(x, y) cleanly across [-6..+6, -4.5..+4.5]
    vs_g = []
    fs_g = []
    nx, ny = 24, 16
    for iy in range(ny + 1):
        yv = -4.5 + 9.0 * (iy / ny)
        for ix in range(nx + 1):
            xv = -6.5 + 13.0 * (ix / nx)
            # Soft rounded edge drop-off far outside courtyard center
            edge = max(0.0, ((xv / 6.2) ** 2 + (yv / 4.2) ** 2) - 0.85)
            zv = ground_z(xv, yv) - edge * 0.25
            vs_g.append((xv, yv, zv))
    for iy in range(ny):
        for ix in range(nx):
            a = iy * (nx + 1) + ix
            fs_g.append((a, a + 1, a + nx + 2, a + nx + 1))
    obj("courtyard", None, (0, 0, 0), geo("F1C786", vs_g, fs_g, smooth=True, style="sand"))

    # Sky backdrop (non-shadow-casting so EEVEE Next keeps sky & clouds clean!)
    sky = box(None, "sky", (0, 14, 4.5), (76, 0.3, 28), lp["sky_hex"], 0, style="paper", emit=0.35 if lighting == "blue_twilight" else 0.15)
    sky.visible_shadow = False

    # Twilight tiny crescent moon & stars in sky during dusk/twilight!
    if lighting in ("dusk_blue", "blue_twilight"):
        moon = ball(None, "skyMoon", (-3.8, 12.6, 5.2), (0.38, 0.08, 0.38), "FFF4C2", N=24, emit=2.8)
        moon.visible_shadow = False
        moon_cut = ball(None, "skyMoonShadow", (-3.64, 12.48, 5.27), (0.34, 0.10, 0.34), lp["sky_hex"], N=24, emit=0.35)
        moon_cut.visible_shadow = False
        for sx, sz in [(-5.8, 5.6), (-1.9, 5.8), (2.4, 5.4), (5.1, 5.7), (0.6, 6.0)]:
            st = ball(None, "skyStar", (sx, 12.7, sz), (0.045, 0.045, 0.045), "FFF7D1", N=10, emit=3.5)
            st.visible_shadow = False

    for i in range(-6, 7):
        hill = ball(None, "hills", (i * 2, 9.5, R.uniform(-1, 0)), (3, 1, R.uniform(2.7, 4.5)), "4C8A78" if lighting == "blue_twilight" else "6BB99C")
        hill.visible_shadow = False
        for j in range(3):
            cl = ball(None, "cloud", (i * 3 + j * 0.59, 11.4, 4.5 + sin(i * 7) + 0.34 * (j % 2)), (1.0, 0.4, 0.55), "7C8AA8" if lighting == "blue_twilight" else cream, emit=0.12)
            cl.visible_shadow = False

    # Courtyard warm sand flecks
    for i in range(70):
        x = R.uniform(-5.5, 5.5)
        y = R.uniform(-2.8, 2.8)
        if -2.1 < x < 2.2 and -1.2 < y < 1.1:
            continue
        fl = ball(None, "fleck", (x, y, ground_z(x, y) + 0.002), (R.uniform(0.045, 0.15), 0.045, 0.006), R.choice(["E4AB68", "FFDF97"]), N=10, style="sand")
        fl.visible_shadow = False

    # Two village houses (Left = Family home w/ shaded veranda; Right = Neighbour Salma Khala & Sami's house w/ Sami's window!)
    for j in [-1, 1]:
        home = obj("house" + str(j), None, (j * 3.95, 4.15, 0))
        home.rotation_euler.z = -j * 0.195
        wall = "FFAC60" if j == -1 else "F47C54"
        box(home, "limewash", (0, 0, 1.53), (3.82, 2.78, 3.22), wall, 0.068, style="plaster")
        box(home, "foundation", (0, 0, 0.126), (4.22, 3.48, 0.31), "B76243", style="plaster")
        for k in [-1, 1]:
            box(home, "post", (k * 1.73, -1.61, 1.467), (0.142, 0.144, 2.82), milk, style="wood")
            for z in [0.342, 2.52]:
                box(home, "postBand", (k * 1.73, -1.61, z), (0.195, 0.201, 0.123), "27938B")
            box(home, "roof", (0, k * 0.866, 3.215), (4.48, 2.106, 0.155), "196A70", 0.052, (-k * 0.464, 0, 0))
            for i in range(-11, 12):
                ball(home, "roofRib", (i * 0.194, k * 0.87, 3.291), (0.047, 1.077, 0.068), "2E8B88", (-k * 0.464, 0, 0), N=12)
        for i in range(-10, 11):
            ball(home, "fret", (i * 0.21, -1.78, 2.711), (0.116, 0.052, 0.122), milk, N=14)
        x = j * 0.88
        box(home, "jamb", (x, -1.44, 1.289), (1.137, 0.121, 2.234), milk, style="wood")
        box(home, "door", (x, -1.516, 1.25), (0.931, 0.109, 2.12), "126368", style="wood")
        for i in range(-2, 3):
            box(home, "panel", (x + i * 0.174, -1.574, 1.24), (0.145, 0.027, 1.89), "128884", 0.009, style="wood")
        ball(home, "knob", (x + 0.32, -1.644, 1.31), (0.065, 0.075, 0.067), gold, style="metal")
        box(home, "window", (-x, -1.397, 1.63), (1.095, 0.126, 1.262), milk, style="wood")
        for i in [-1, 1]:
            box(home, "shutter", (-x + i * 0.603, -1.534, 1.63), (0.313, 0.121, 1.253), "11757D", style="wood")
            for k in [-1, 1]:
                box(home, "glass", (-x + i * 0.205, -1.47, 1.63 + k * 0.262), (0.363, 0.06, 0.478), lp["window_hex"], 0.005, style="ceramic", emit=lp["window_emit"])

        # Shaded wooden veranda extending in front of Left (Family) house
        if j == -1:
            ver = obj("veranda", home, (0.25, -2.30, 0))
            box(ver, "verandaDeck", (0, 0, 0.08), (3.70, 1.55, 0.16), "C98957", 0.025, style="wood")
            for vx in (-1.65, 0.0, 1.65):
                box(ver, "verandaPost", (vx, -0.68, 1.35), (0.11, 0.11, 2.52), "9A5E36", 0.012, style="wood")
            box(ver, "verandaAwning", (0, -0.08, 2.58), (3.85, 1.75, 0.10), "1F7B7C", 0.025, (rad(12), 0, 0), style="wood")
            for ri in range(-7, 8):
                box(ver, "verandaSlat", (ri * 0.24, -0.08, 2.64), (0.06, 1.72, 0.04), "2F9692", 0.008, (rad(12), 0, 0))

    # Back fence
    for i in range(-9, 10):
        box(None, "fence", (i * 0.286, 3.85, 0.46), (0.223, 0.14, 1.07 + 0.066 * cos(i)), "F4CB83", 0.05, style="wood")
    for z in [0.2, 0.74]:
        box(None, "rail", (0, 3.76, z), (5.7, 0.102, 0.107), "BC7543", style="wood")

    # ── NEW: Low Carved Wooden Iftar Food Table (left courtyard / veranda front) ──
    tx, ty = -1.65, 0.72
    tz = ground_z(tx, ty)
    tbl = set_refs["table"] = obj("FoodTable", None, (tx, ty, tz))
    box(tbl, "tableTop", (0, 0, 0.76), (1.52, 0.88, 0.08), "9C5B33", 0.020, style="wood")
    box(tbl, "tableApron", (0, 0, 0.68), (1.36, 0.72, 0.10), "7E4726", 0.012, style="wood")
    for lx in (-0.64, 0.64):
        for ly in (-0.32, 0.32):
            box(tbl, "tableLeg", (lx, ly, 0.36), (0.09, 0.09, 0.72), "7E4726", 0.015, style="wood")
            contact_shadow(tbl, "legShadow", (lx, ly, 0.004), 0.10, 0.10)
    # Clean cream/teal woven table runner
    box(tbl, "tableRunner", (0, 0, 0.805), (1.26, 0.56, 0.012), "FBF2DC", 0.004, style="fabric")
    for rx in (-0.54, 0.54):
        box(tbl, "runnerStripe", (rx, 0, 0.812), (0.07, 0.56, 0.006), "1B8A84", 0.002, style="fabric")

    # ── NEW: Clean Woven Mat (Madur) near the gate where runaway hamper stops ──
    mx, my = 1.38, -0.35
    mz = ground_z(mx, my)
    mat_o = set_refs["wovenMat"] = obj("WovenMat", None, (mx, my, mz + 0.008))
    mat_o.rotation_euler.y = rad(1.26)  # Matches courtyard slope angle cleanly!
    box(mat_o, "matBase", (0, 0, 0), (1.42, 1.04, 0.014), "E8C784", 0.005, style="mat")
    for sy in (-0.38, 0.0, 0.38):
        box(mat_o, "matStripe", (0, sy, 0.008), (1.38, 0.06, 0.004), "1B8A84", 0.001, style="mat")
    for sx in (-0.64, 0.64):
        box(mat_o, "matTrim", (sx, 0, 0.008), (0.06, 1.02, 0.004), "B84A32", 0.001, style="mat")

    # ── NEW: Small Low Courtyard Parking Step Lip (for Scene 9 free rear wheel!) ──
    # Placed under the front axle (+X) of the parked cart so front wheel is chocked on stone while
    # the blue-marked rear wheel (-X) overhangs the left edge free to spin when Milo bats it!
    stx, sty = 1.25, 0.32
    stz = ground_z(stx, sty)
    step = set_refs["cartStep"] = obj("CartStep", None, (stx, sty, stz))
    box(step, "stonePad", (0.28, 0, 0.025), (0.78, 0.88, 0.05), "D5B58B", 0.014, style="plaster")

    # ── NEW: Carved Wooden Gate & Stepping-Stone Path to Neighbour's Doorway ──
    gx, gy = 3.15, 0.15
    gz = ground_z(gx, gy)
    gate = set_refs["gate"] = obj("CarvedGate", None, (gx, gy, gz))
    gate.rotation_euler.z = rad(-12)  # Slight angle toward camera for readable 3/4 framing
    # Two stout carved wooden gate posts
    for py in (-0.82, 0.82):
        box(gate, "gatePost", (0, py, 1.15), (0.22, 0.22, 2.30), "7B4323", 0.022, style="wood")
        ball(gate, "postFinial", (0, py, 2.38), (0.14, 0.14, 0.16), "C58845", style="wood")
    # Decorative arched header beam
    box(gate, "gateHeader", (0, 0, 2.22), (0.24, 1.88, 0.18), "7B4323", 0.022, style="wood")
    box(gate, "gateHeaderTrim", (0, 0, 2.10), (0.26, 1.62, 0.07), "C98D46", 0.010, style="wood")
    # Low solid gate door (height 1.38 so adult hand & Dadu can exchange bowls over the gate ledge!)
    box(gate, "gateDoor", (0, 0, 0.68), (0.10, 1.44, 1.32), "9A572F", 0.016, style="wood")
    box(gate, "gateLedge", (0, 0, 1.36), (0.20, 1.48, 0.08), "7B4323", 0.014, style="wood")
    # Carved lower panels (including the panel Milo taps with his paw in Scene 8!)
    for py in (-0.36, 0.36):
        box(gate, "gatePanelTop", (-0.055, py, 0.96), (0.03, 0.54, 0.44), "B86E3E", 0.008, style="wood")
        box(gate, "gatePanelBot", (-0.055, py, 0.36), (0.03, 0.54, 0.44), "B86E3E", 0.008, style="wood")
    ball(gate, "gateLatch", (-0.08, 0.0, 1.12), (0.045, 0.045, 0.045), gold, style="metal")
    # Hanging gate lantern on a small carved bracket clear of the gate post
    box(gate, "gateBracket", (-0.18, -0.82, 2.08), (0.34, 0.06, 0.06), "7B4323", 0.008, style="wood")
    line(gate, "gateLanternCord", [(-0.30, -0.82, 2.08), (-0.30, -0.82, 1.92)], coal, 0.010)
    ball(gate, "gateLantern", (-0.30, -0.82, 1.76), (0.12, 0.12, 0.18), gold, emit=lp["lantern_emit"])
    for q in (-1, 1):
        ball(gate, "gateLanternCap", (-0.30, -0.82, 1.76 + q * 0.16), (0.09, 0.09, 0.035), rust)
    # Warm stepping stones leading from courtyard through gate to neighbour's doorway
    for si, (sx, sy) in enumerate([(2.25, -0.15), (2.75, 0.00), (3.55, 0.30), (4.15, 0.55)]):
        st = ball(None, f"stepStone{si}", (sx, sy, ground_z(sx, sy) + 0.012), (0.28, 0.22, 0.024), "D8BC94", N=14, style="plaster")
        st.visible_shadow = False

    # Distant turquoise mosque dome and slim minaret
    for x, y, z, r in [(0, 7.6, 2.24, 1.17), (1.42, 7.64, 3.23, 0.28)]:
        ring(None, "tower", (x, y, 0), [(-0.1, r, r), (z, r, r)], "FFE0A1", style="plaster")
        ring(None, "balcony", (x, y, z), [(-0.13, 1.08 * r, 1.08 * r), (0.012, r, r)], milk, style="plaster")
        ring(None, "dome", (x, y, z), [(a * r, d * r, d * r) for a, d in [(0, 0.82), (0.13, 0.937), (0.288, 0.97), (0.57, 0.866), (0.77, 0.664), (1, 0.284), (1.23, 0.015)]], "1FA49F", style="ceramic")
        ball(None, "finial", (x, y, z + 1.25 * r), (0.055, 0.055, 0.19), gold, style="metal")

    # Mango trees framing the courtyard
    for i in [-1, 1]:
        for x, y, z in [(4.55, 0.85, 3.55), (2.35, 4.95, 3.95), (5.85, 1.65, 4.4)]:
            line(None, "bark", [(x * i, y, 0), ((x + 0.166) * i, y, 1.63), (x * i, y, z)], "945231", 0.22, style="wood")
            for k in range(12):
                ball(None, "leaf", (x * i + R.uniform(-1, 1), y + R.uniform(-0.72, 0.72), z + R.uniform(-0.41, 0.79)), (0.86, 0.78, 0.866), R.choice(green))

    # Bushes/hedges around perimeter (kept clear of gate & camera paths)
    for i in range(44):
        x = R.uniform(-6, 6)
        y = R.choice([R.uniform(1.3, 2.8), R.uniform(-3.4, -2.4)])
        if abs(x) < 2.65 or (x > 2.0 and -1.2 < y < 1.5):
            continue
        ball(None, "hedge", (x, y, 0.063), (0.52, 0.44, R.uniform(0.27, 0.55)), R.choice(green), N=14)
        for k in range(2):
            ball(None, "flower", (x + R.uniform(-0.32, 0.32), y - 0.38, R.uniform(0.25, 0.44)), (0.06, 0.065, 0.06), R.choice([milk, "FF5D46", gold]), N=10)

    # Festive bunting & glowing Ramadan lanterns
    line(None, "twine", [(-5, 2.2, 4.45), (0, 2.2, 3.22), (5, 2.2, 4.45)], "895333", 0.012)
    for i in range(-9, 10):
        x = i * 0.48
        z = 3.22 + 0.050 * x * x
        obj("bunting", None, (x, 2.2, z), geo(["E65046", "00A59B", "FFC43F", milk][i % 4], [(-0.161, 0, -0.016 * x), (0, 0, -0.27), (0.161, 0, 0.016 * x)], [(0, 1, 2)], False, style="paper"))

    lantern_positions = [(-2.87, 2.2, 3.12), (0.0, 2.2, 2.86), (2.87, 2.2, 3.12), (-2.05, 1.55, 2.38)]
    for li, (lx, ly, lz) in enumerate(lantern_positions):
        line(None, f"cord{li}", [(lx, ly, lz + 0.40), (lx, ly, lz + 0.16)], coal, 0.011)
        ball(None, f"lantern{li}", (lx, ly, lz), (0.155, 0.155, 0.235), gold, emit=lp["lantern_emit"])
        for q in [-1, 1]:
            ball(None, f"cap{li}_{q}", (lx, ly, lz + q * 0.205), (0.12, 0.12, 0.045), rust)

    # ── Stage Lighting (consistent EEVEE Next / Cycles look across shots) ──
    group("STAGE | Lighting")
    world = s.world = b.data.worlds.new(f"Sky_{lighting}")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = lp["world_rgb"]
    world.node_tree.nodes["Background"].inputs[1].default_value = lp["world_str"]

    def add_area_light(name, v, power, size, color, target=(0, 0, 1.1), shadow=True):
        d = b.data.lights.new(name, "AREA")
        o = obj(name, None, v, d)
        o.rotation_euler = (Vector(target) - Vector(v)).to_track_quat("-Z", "Y").to_euler()
        d.energy = power
        d.shape = "DISK"
        d.size = size
        d.color = color
        d.use_shadow = shadow
        return o

    add_area_light("KeyLight", lp["key_pos"], lp["key_energy"], 3.8, lp["key_rgb"], shadow=True)
    add_area_light("FillLight", lp["fill_pos"], lp["fill_energy"], 4.8, lp["fill_rgb"], shadow=False)
    add_area_light("RimLight", (0.5, 4.5, 4.6), lp["rim_energy"], 3.5, lp["rim_rgb"], target=(0, 0, 1.2), shadow=False)

    # Warm point lights inside courtyard lanterns (shadow=False for silky clean EEVEE Next & 4x faster renders!)
    for li, (lx, ly, lz) in enumerate(lantern_positions + [(gx, gy - 0.80, gz + 1.84)]):
        ld = b.data.lights.new(f"LanternGlow{li}", "POINT")
        ld.energy = lp["lantern_light"]
        ld.color = (1.0, 0.72, 0.32)
        ld.shadow_soft_size = 0.35
        ld.use_shadow = False
        obj(f"LanternGlow{li}", None, (lx, ly, lz - 0.08), ld)

    # Clean, noise-free EEVEE Next stylized settings
    s.render.engine = "BLENDER_EEVEE_NEXT"
    s.eevee.taa_render_samples = 8
    s.eevee.use_raytracing = False
    s.eevee.use_shadows = True
    s.eevee.shadow_ray_count = 1
    s.eevee.shadow_step_count = 4
    s.render.resolution_x = 1920
    s.render.resolution_y = 1080
    s.render.resolution_percentage = 100
    s.render.fps = 24
    s.view_settings.view_transform = "AgX"
    s.view_settings.look = "AgX - Medium High Contrast"
    s.view_settings.exposure = lp["exposure"]
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_mode = "RGB"


def make_crescent_pitha(parent, name: str, loc, scale=(1, 1, 1), plump: bool = False):
    """Build a cute golden crescent-shaped date pitha; plump=True makes Ryan's lopsided bulging one!"""
    root = obj(name, parent, loc)
    root.scale = scale
    pts_n = 11
    for i in range(pts_n):
        u = i / (pts_n - 1)  # 0..1
        ang = -0.95 + u * 1.90
        r_arc = 0.082
        px = r_arc * sin(ang)
        py = -r_arc * (1.0 - cos(ang)) * 0.85
        taper = math.sin(pi * u) ** 0.65
        if plump:
            # Lopsided extra-chubby tummy with slight asymmetry!
            asym = 1.0 + 0.24 * math.sin(pi * (u ** 0.72))
            rad_xy = (0.022 + 0.048 * taper) * asym
            rad_z = (0.018 + 0.036 * taper) * asym
            px *= 1.05
        else:
            rad_xy = 0.016 + 0.028 * taper
            rad_z = 0.014 + 0.022 * taper
        ball(root, f"crumb{i}", (px, py, 0), (rad_xy, rad_xy * 0.92, rad_z), "D68938" if not plump else "CC7D2E", N=12, style="fabric")
    # Pleated golden edge crimp
    for i in range(1, pts_n - 1):
        u = i / (pts_n - 1)
        ang = -0.82 + u * 1.64
        r_arc = 0.105 if not plump else 0.120
        ball(root, f"crimp{i}", (r_arc * sin(ang), -r_arc * (1.0 - cos(ang)) * 0.85 - 0.015, 0.004), (0.010, 0.012, 0.008), "E9A958", N=8)
    if plump:
        # Visible dark rich sweet date filling peeking slightly at the plump seam!
        for dx in (-0.022, 0.0, 0.024):
            ball(root, "dateFill", (dx, -0.048, 0.008), (0.016, 0.014, 0.013), "5A2718", N=10)
    return root


def make_star_pitha(parent, name: str, loc, bitten: bool = False):
    """5-pointed golden star-shaped pitha (or 4-pointed with tiny bite mark at s09_004!)."""
    root = obj(name, parent, loc)
    ball(root, "starCenter", (0, 0, 0), (0.056, 0.056, 0.024), "DF9A44", N=16, style="fabric")
    for k in range(5):
        if bitten and k == 0:
            # Tiny bite mark on right-front point: shorter nibbled stub + dark date filling peek!
            ang = k * 2 * pi / 5
            ball(root, "biteFill", (0.050 * cos(ang), 0.050 * sin(ang), 0), (0.016, 0.022, 0.014), "5A2718", N=10)
            continue
        ang = k * 2 * pi / 5
        ball(root, f"pt{k}", (0.068 * cos(ang), 0.068 * sin(ang), 0), (0.042, 0.024, 0.020), "E3A14A", (0, 0, ang), N=12, style="fabric")
    return root


def props_v2():
    """Construct all custom Episode 01 mystery & iftar props with independent pivots."""
    group("PROPS | Episode 01 Iftar Cart")
    P = prop_refs

    # ── 1. Handmade Low Red 4-Wheel Toy Cart (with unmistakable BLUE paint mark on rear wheel!) ──
    cart = P["ToyCart"] = obj("ToyCart", None, (0, 0, 0))
    # Red wooden bed deck (deck top at Z=0.22)
    box(cart, "deck", (0, 0, 0.18), (0.76, 0.56, 0.08), "C9322B", 0.018, style="wood")
    # Low side rails
    for sy in (-0.25, 0.25):
        box(cart, "rail", (0, sy, 0.24), (0.74, 0.04, 0.07), "DF4336", 0.010, style="wood")
    for sx in (-0.35, 0.35):
        box(cart, "endRail", (sx, 0, 0.24), (0.04, 0.52, 0.07), "DF4336", 0.010, style="wood")
    # Wooden axles
    for ax in (-0.24, 0.24):
        cylinder(cart, "axle", (ax, 0, 0.11), 0.022, 0.62, "7D4927", N=14, r=(rad(90), 0, 0), style="wood")
    # Small pull cord handle at front (+X)
    line(cart, "pullCord", [(0.38, 0, 0.19), (0.54, 0, 0.16), (0.64, 0, 0.20)], "D9B27C", 0.012)
    cylinder(cart, "pullHandle", (0.66, 0, 0.20), 0.020, 0.16, "C9322B", N=12, r=(rad(90), 0, 0), style="wood")
    contact_shadow(cart, "cartShadow", (0, 0, 0.004), 0.44, 0.34)

    # 4 independently rotating wheels (radius = 0.11, center at Z=0.11 so bottom touches Z=0!)
    # Front is +X (toward gate), Rear is -X; -Y faces front camera!
    wheel_specs = [
        ("wheelFL", 0.24, -0.31, False),
        ("wheelFR", 0.24, 0.31, False),
        ("wheelBL", -0.24, -0.31, True),   # <-- BLUE PAINT MARK ON THIS REAR WHEEL!
        ("wheelBR", -0.24, 0.31, False),
    ]
    for wname, wx, wy, has_blue in wheel_specs:
        wp = P[wname] = obj(wname, cart, (wx, wy, 0.11))
        # Red wooden wheel disc
        cylinder(wp, "tire", (0, 0, 0), 0.11, 0.056, "B92924", N=24, r=(rad(90), 0, 0), style="wood")
        cylinder(wp, "hub", (0, -0.024 if wy < 0 else 0.024, 0), 0.036, 0.024, "F5C869", N=16, r=(rad(90), 0, 0), style="wood")
        # Spokes so rotation is unmistakably readable!
        for sa in (0, 90):
            box(wp, f"spoke{sa}", (0, -0.022 if wy < 0 else 0.022, 0), (0.16, 0.014, 0.018), "E8A948", 0.003, (0, rad(sa), 0))
        if has_blue:
            # Bright unmistakable cobalt-blue paint spot on rim & face of rear wheel!
            box(wp, "blueSpotFace", (0.0, -0.030, 0.064), (0.068, 0.018, 0.066), "1B75E5", 0.006)
            box(wp, "blueSpotRim", (0.0, 0.0, 0.104), (0.064, 0.060, 0.022), "1B75E5", 0.005)

    # ── 2. Removable Wooden Wheel Chock (triangular wedge) ──
    chock = P["WoodChock"] = obj("WoodChock", None, (0, 0, 0))
    # Triangular prism wedge sitting cleanly at Z=0
    vs_c = [(-0.075, -0.048, 0), (0.075, -0.048, 0), (-0.075, 0.048, 0), (0.075, 0.048, 0), (-0.075, -0.048, 0.088), (-0.075, 0.048, 0.088)]
    fs_c = [(0, 2, 3, 1), (0, 1, 4), (2, 5, 3), (0, 4, 5, 2), (1, 3, 5, 4)]
    obj("chockMesh", chock, (0, 0, 0), geo("D9A562", vs_c, fs_c, False, style="wood"))
    contact_shadow(chock, "chockShadow", (0, 0, 0.003), 0.10, 0.08)

    # ── 3. Clean Closed Yellow Iftar Hamper w/ Loose Fabric Skirt, Liftable Front Flap & Blue Ribbon ──
    hamper = P["YellowHamper"] = obj("YellowHamper", None, (0, 0, 0))
    # Woven yellow hamper basket body (base sits at Z=0 relative to hamper origin)
    box(hamper, "basket", (0, 0, 0.24), (0.72, 0.52, 0.44), "F0BD46", 0.036, style="mat")
    # Subtle warm woven horizontal bands
    for hz in (0.14, 0.26, 0.38):
        box(hamper, f"weave{hz}", (0, 0, hz), (0.74, 0.54, 0.030), "D89F2F", 0.008, style="mat")
    # Side carrying handles
    for sx in (-0.37, 0.37):
        line(hamper, f"handle{sx}", [(sx, -0.10, 0.34), (sx + (0.05 if sx > 0 else -0.05), 0, 0.39), (sx, 0.10, 0.34)], "A66A24", 0.016, style="wood")

    # Hinged Lid (pivots along back edge +Y)
    lid = P["HamperLid"] = obj("HamperLid", hamper, (0, 0.26, 0.46))
    box(lid, "lidTop", (0, -0.26, 0.035), (0.76, 0.56, 0.075), "F5C854", 0.025, style="mat")
    # Blue ribbon closing the lid + bow + loose trailing ribbon end sideways!
    rib = P["HamperRibbon"] = obj("HamperRibbon", lid, (0, -0.26, 0.076))
    box(rib, "ribStrapX", (0, 0, -0.02), (0.78, 0.07, 0.09), "2676C6", 0.008, style="fabric")
    box(rib, "ribStrapY", (0, 0, -0.02), (0.07, 0.58, 0.09), "2676C6", 0.008, style="fabric")
    for sgn in (-1, 1):
        ball(rib, f"bowLoop{sgn}", (sgn * 0.09, 0, 0.045), (0.095, 0.042, 0.055), "348CE0", (0, sgn * -0.28, 0), N=16, style="fabric")
    ball(rib, "bowKnot", (0, 0, 0.038), (0.042, 0.042, 0.038), "1F64AD", N=14, style="fabric")
    trail = P["RibbonTrail"] = obj("RibbonTrail", rib, (0.06, -0.04, 0.02))
    line(trail, "ribTail", [(0, 0, 0), (0.18, -0.14, -0.04), (0.34, -0.22, -0.12), (0.46, -0.18, -0.15)], "348CE0", 0.018, style="fabric")

    # Loose decorative yellow fabric skirt hanging down cleanly OUTSIDE all 4 wheels (wheels reach Y=-0.348!)
    skirt_back = P["HamperSkirtBack"] = obj("HamperSkirtBack", hamper, (0, 0, 0.05))
    # Back, left, right skirt drapes
    box(skirt_back, "skirtBack", (0, 0.365, -0.14), (0.84, 0.03, 0.30), "F7D269", 0.010, style="fabric")
    box(skirt_back, "skirtLeft", (-0.42, 0.0, -0.14), (0.03, 0.74, 0.30), "F7D269", 0.010, style="fabric")
    box(skirt_back, "skirtRight", (0.42, 0.0, -0.14), (0.03, 0.74, 0.30), "F7D269", 0.010, style="fabric")
    # Decorative scalloped lower border
    box(skirt_back, "skirtTrimL", (-0.425, 0.0, -0.27), (0.035, 0.74, 0.035), "2676C6", 0.004, style="fabric")
    box(skirt_back, "skirtTrimR", (0.425, 0.0, -0.27), (0.035, 0.74, 0.035), "2676C6", 0.004, style="fabric")

    # Front articulated skirt flap at Y=-0.370: 0 deg COMPLETELY hides red wheels & blue spot; +36 deg peeks blue wheel; +82 deg reveals all 4 wheels!
    skirt_front = P["HamperSkirtFront"] = obj("HamperSkirtFront", hamper, (0, -0.370, 0.05))
    box(skirt_front, "skirtFrontCloth", (0, 0, -0.145), (0.86, 0.032, 0.30), "F7D269", 0.012, style="fabric")
    box(skirt_front, "skirtFrontTrim", (0, -0.006, -0.275), (0.86, 0.036, 0.036), "2676C6", 0.005, style="fabric")

    # Sealed containers inside hamper (visible when Dadu inspects in Sc 6 & adds Ryan's 3rd pitha in Sc 7!)
    box(hamper, "sealedBoxMain", (-0.08, 0, 0.30), (0.38, 0.34, 0.16), "EAE2CF", 0.020, style="ceramic")
    box(hamper, "sealedLidMain", (-0.08, 0, 0.39), (0.40, 0.36, 0.035), "2C9C95", 0.010, style="ceramic")
    P["ThirdPithaBox"] = box(hamper, "thirdPithaBox", (0.20, 0, 0.31), (0.18, 0.22, 0.12), "FBF5E6", 0.016, style="ceramic")

    # ── 4. Large Lightweight Turquoise Paper Moon-and-Star Sail + Folded Paper Crown ──
    sail = P["PaperMoonSail"] = obj("PaperMoonSail", None, (0, 0, 0))
    cylinder(sail, "bambooStick", (0, 0, 0.38), 0.015, 0.78, "C99B5B", N=10, style="wood")
    bend = P["SailBend"] = obj("SailBend", sail, (0, 0, 0.34))
    # Big lightweight turquoise crescent paper moon (catches breeze like a sail!)
    for i in range(15):
        u = i / 14.0
        ang = -1.35 + u * 2.70
        r_m = 0.42
        mx_p = -0.10 + r_m * cos(ang) * 0.75
        mz_p = 0.44 + r_m * sin(ang)
        thick = 0.035 + 0.105 * (math.sin(pi * u) ** 0.75)
        ball(bend, f"moonArc{i}", (mx_p, 0, mz_p), (thick, 0.016, thick * 0.85), "26B3A8", N=12, style="paper")
    # Hanging golden star inside crescent
    line(bend, "starString", [(0.08, 0, 0.76), (0.08, 0, 0.56)], gold, 0.006)
    make_star_pitha(bend, "paperStar", (0.08, 0, 0.50))  # Re-colored golden star
    for ch in P["PaperMoonSail"].children_recursive:
        if "paperStar" in ch.name and ch.data and hasattr(ch.data, "materials"):
            ch.data.materials[0] = mat(gold, style="paper")

    # Separate folded crooked paper crown (clear folded turquoise paper crescent crown!)
    crown = P["PaperCrown"] = obj("PaperCrown", None, (0, 0, 0))
    ring(crown, "crownBand", (0, 0, 0), [(0, 0.24, 0.20), (0.09, 0.25, 0.21)], "26B3A8", N=20, style="paper", cap_bottom=False, cap_top=False)
    for i in range(9):
        u = i / 8.0
        ang = -1.15 + u * 2.30
        ball(crown, f"crownArc{i}", (0.22 * sin(ang), -0.19 * cos(ang), 0.10 + 0.11 * math.sin(pi * u)), (0.052, 0.022, 0.068), "26B3A8", N=10, style="paper")
    ball(crown, "crownStar", (0, -0.22, 0.22), (0.044, 0.018, 0.044), gold, N=10, style="paper")

    # ── 5. Pithas, Separate Covered Plate, Serving Tray & Clean Tongs ──
    tray = P["PithaTray"] = obj("PithaTray", None, (0, 0, 0))
    cylinder(tray, "trayDisc", (0, 0, 0.015), 0.25, 0.026, "EBD8B7", N=28, style="ceramic")
    P["NeatPitha1"] = make_crescent_pitha(tray, "NeatPitha1", (-0.09, -0.02, 0.052), scale=(1.0, 1.0, 1.0), plump=False)
    P["NeatPitha2"] = make_crescent_pitha(tray, "NeatPitha2", (0.09, 0.02, 0.052), scale=(1.0, 1.0, 1.0), plump=False)
    P["TrayCover"] = ring(tray, "TrayCover", (0, 0, 0.028), [(0, 0.24, 0.24), (0.09, 0.21, 0.21), (0.16, 0.11, 0.11), (0.18, 0.02, 0.02)], "FAF2DF", N=24, style="ceramic")
    ball(P["TrayCover"], "trayKnob", (0, 0, 0.195), (0.032, 0.032, 0.028), gold, style="metal")

    # Ryan's separate covered plate + funny plump lopsided pitha!
    rplate = P["RyanPlate"] = obj("RyanPlate", None, (0, 0, 0))
    cylinder(rplate, "plateDisc", (0, 0, 0.012), 0.17, 0.022, "F3E7CC", N=24, style="ceramic")
    P["RyanPitha"] = make_crescent_pitha(rplate, "RyanPitha", (0, 0, 0.055), scale=(1.15, 1.15, 1.15), plump=True)
    rcov = P["RyanCover"] = ring(rplate, "RyanCover", (0, 0, 0.022), [(0, 0.165, 0.165), (0.08, 0.145, 0.145), (0.135, 0.075, 0.075), (0.15, 0.018, 0.018)], "DCEFE9", N=24, style="ceramic")
    ball(rcov, "plateKnob", (0, 0, 0.165), (0.028, 0.028, 0.024), gold, style="metal")

    # Clean metallic serving tongs for Dadu (Scene 7)
    tongs = P["CleanTongs"] = obj("CleanTongs", None, (0, 0, 0))
    line(tongs, "tongL", [(0, 0, 0), (-0.03, -0.14, -0.02), (-0.04, -0.26, -0.04)], "CED8DE", 0.010, style="metal")
    line(tongs, "tongR", [(0, 0, 0), (0.03, -0.14, -0.02), (0.04, -0.26, -0.04)], "CED8DE", 0.010, style="metal")

    # ── 6. Noor's Greeting Card & Dadu's Clean Cloth ──
    card = P["NoorCard"] = obj("NoorCard", None, (0, 0, 0))
    box(card, "cardPaper", (0, 0, 0), (0.22, 0.010, 0.16), "FFF8E6", 0.003, style="paper")
    # Drawn crescent moon + two cute surprised eyes on card face
    ball(card, "cardMoon", (-0.04, -0.008, 0.01), (0.036, 0.004, 0.036), "26B3A8", N=14, style="paper")
    ball(card, "cardEyeL", (0.03, -0.008, 0.02), (0.016, 0.004, 0.018), ink, N=12)
    ball(card, "cardEyeR", (0.07, -0.008, 0.02), (0.016, 0.004, 0.018), ink, N=12)

    cloth = P["DaduCloth"] = obj("DaduCloth", None, (0, 0, 0))
    box(cloth, "towelFold", (0, 0, 0), (0.26, 0.05, 0.22), "FAF4E4", 0.015, style="fabric")
    box(cloth, "towelStripe", (0, -0.026, -0.06), (0.26, 0.008, 0.028), "1E8A84", 0.002, style="fabric")

    # ── 7. Off-Screen Neighbour Salma Khala's Adult Hand (Scene 8 gate exchange) ──
    khand = P["KhalaHand"] = obj("KhalaHand", None, (0, 0, 0))
    ball(khand, "khalaSleeve", (0.26, 0, 0), (0.22, 0.11, 0.11), "B94B63", style="fabric")
    ball(khand, "khalaCuff", (0.11, 0, 0), (0.05, 0.105, 0.105), gold, style="fabric")
    ball(khand, "khalaPalm", (-0.02, 0, 0), (0.11, 0.09, 0.075), "C98258")
    ball(khand, "khalaThumb", (-0.04, -0.06, 0.04), (0.05, 0.04, 0.04), "C98258")

    # ── 8. Neighbour's Covered Blue Bowl + Two Star Pithas + Star Card (Scenes 8 & 9) ──
    bbowl = P["BlueBowl"] = obj("BlueBowl", None, (0, 0, 0))
    # Hollow open ceramic blue bowl (cap_top=False so star pithas shine inside when lid lifts!)
    ring(bbowl, "bowlBody", (0, 0, 0), [(0, 0.14, 0.14), (0.06, 0.22, 0.22), (0.14, 0.24, 0.24), (0.155, 0.23, 0.23), (0.14, 0.21, 0.21), (0.05, 0.18, 0.18)], "2662A6", N=28, style="ceramic", cap_top=False)
    cylinder(bbowl, "bowlFloor", (0, 0, 0.055), 0.18, 0.02, "FAF0DC", N=24, style="ceramic")
    ring(bbowl, "bowlGoldRim", (0, 0, 0.148), [(0, 0.244, 0.244), (0.016, 0.240, 0.240), (0.016, 0.220, 0.220)], gold, N=28, style="metal", cap_bottom=False, cap_top=False)
    blid = P["BlueBowlLid"] = ring(bbowl, "BlueBowlLid", (0, 0, 0.16), [(0, 0.235, 0.235), (0.06, 0.195, 0.195), (0.11, 0.085, 0.085), (0.125, 0.02, 0.02)], "3577C2", N=28, style="ceramic")
    ball(blid, "blueKnob", (0, 0, 0.14), (0.032, 0.032, 0.026), gold, style="metal")
    # Star card tied to the blue bowl showing two golden stars!
    scard = P["StarCard"] = obj("StarCard", bbowl, (0, -0.245, 0.10))
    box(scard, "starCardPaper", (0, 0, 0), (0.19, 0.010, 0.13), "FFF9E8", 0.003, style="paper")
    for sx in (-0.044, 0.044):
        st_m = make_star_pitha(scard, f"drawnStar{sx}", (sx, -0.010, 0))
        st_m.scale = (0.36, 0.36, 0.22)
        st_m.rotation_euler.x = rad(90)
    # Two star pithas sitting visibly inside hollow blue bowl!
    P["StarPithaNoor"] = make_star_pitha(bbowl, "StarPithaNoor", (-0.075, -0.02, 0.115), bitten=False)
    P["StarPithaRyan5"] = make_star_pitha(bbowl, "StarPithaRyan5", (0.075, 0.02, 0.115), bitten=False)
    P["StarPithaRyan4"] = make_star_pitha(bbowl, "StarPithaRyan4", (0.075, 0.02, 0.115), bitten=True)

    # ── 9. Scene 9 Family Iftar Table Set (water pitcher, tumblers, dates) ──
    iset = P["IftarTableSet"] = obj("IftarTableSet", None, (0, 0, 0))
    # Brass water pitcher
    ring(iset, "pitcher", (-0.42, 0.12, 0), [(0, 0.09, 0.09), (0.12, 0.13, 0.13), (0.24, 0.07, 0.07), (0.31, 0.09, 0.09)], "D9A443", N=20, style="metal")
    # Three clean water tumblers
    for ti, (gx_t, gy_t) in enumerate([(-0.22, -0.14), (0.05, -0.16), (0.32, -0.12)]):
        ring(iset, f"cup{ti}", (gx_t, gy_t, 0), [(0, 0.045, 0.045), (0.11, 0.055, 0.055)], "D4EEF2", N=16, style="ceramic")
    # Small bowl of Ramadan dates
    ring(iset, "dateBowl", (0.38, 0.10, 0), [(0, 0.08, 0.08), (0.06, 0.13, 0.13)], "B85C3A", N=20, style="ceramic")
    for di in range(7):
        ang = di * 2 * pi / 7
        ball(iset, f"date{di}", (0.38 + 0.045 * cos(ang), 0.10 + 0.045 * sin(ang), 0.055), (0.026, 0.018, 0.018), "5B2B1B", (0, 0, ang), N=10)

    # ── 10. Twin Wheel Tracks & Milo Paw Prints on Courtyard Dust (Scene 4 detective clue!) ──
    tracks = P["TrackMarks"] = obj("TrackMarks", None, (0, 0, 0))
    for ty_off in (-0.30, 0.30):
        pts = [(x, -0.35 + ty_off, ground_z(x, -0.35 + ty_off) + 0.005) for x in (-0.9, -0.2, 0.4, 0.95)]
        tr = line(tracks, f"wheelTrack{ty_off}", pts, "BD8C54", 0.022, style="sand")
        tr.visible_shadow = False
    for pi_i, px in enumerate([-0.55, -0.25, 0.05, 0.35, 0.65]):
        py = -0.82 + (0.07 if pi_i % 2 else -0.05)
        pp = ball(tracks, f"pawPrint{pi_i}", (px, py, ground_z(px, py) + 0.005), (0.040, 0.048, 0.005), "AD7B45", N=10, style="sand")
        pp.visible_shadow = False

    return P


def camera_v2(pos, target, lens: float = 54.0, fstop: float = 2.8):
    """Create a shot camera with clean focus on faces (softened DOF f/2.8 so key faces stay crisp!)."""
    d = b.data.cameras.new("Lens")
    cam = obj("Camera", None, pos, d)
    cam.rotation_euler = (Vector(target) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
    d.lens = lens
    d.clip_end = 140.0
    d.dof.use_dof = True
    d.dof.focus_distance = (Vector(target) - Vector(pos)).length
    d.dof.aperture_fstop = fstop  # Much cleaner than f/0.37 so both children stay in sharp focus!
    s.camera = cam
    return cam
