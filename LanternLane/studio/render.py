"""Render frame ranges from an editable .blend file without overriding the scene's chosen render engine."""
import sys
from pathlib import Path

import bpy as b

s = b.context.scene
folder, pct, spp, step, start, end = sys.argv[sys.argv.index("--") + 1:]
pct_i = int(pct)
spp_i = int(spp)
step_i = int(step)
start_i = int(start)
end_i = int(end)

s.render.resolution_percentage = pct_i
s.render.image_settings.file_format = "PNG"
s.render.image_settings.compression = 1
s.render.use_persistent_data = True

# Respect whichever engine the .blend scene was configured to use!
if s.render.engine == "BLENDER_EEVEE_NEXT":
    # Preserve EEVEE Next raytracing/shadow choices; only cap samples if caller asked lower for draft
    s.eevee.taa_render_samples = max(4, min(spp_i, s.eevee.taa_render_samples)) if spp_i < 16 else max(8, spp_i)
elif s.render.engine == "CYCLES":
    s.cycles.samples = spp_i
    try:
        prefs = b.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "METAL"
        prefs.get_devices()
        if any(d.type == "METAL" for d in prefs.devices):
            for dev in prefs.devices:
                dev.use = (dev.type == "METAL")
            s.cycles.device = "GPU"
    except Exception:
        pass
    s.cycles.use_denoising = spp_i >= 8

d = Path(folder)
d.mkdir(exist_ok=True, parents=True)
for f in range(start_i, min(end_i, s.frame_end) + 1, step_i):
    path = d / ("%05d.png" % f)
    if path.exists():
        continue
    s.frame_set(f)
    s.render.filepath = str(path.resolve())
    b.ops.render.render(write_still=True)
