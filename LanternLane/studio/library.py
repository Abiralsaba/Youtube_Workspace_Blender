import sys,os
from pathlib import Path
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here))
from world import *
root=here.parent
actors();scene();pose()
w,k=props();w.location=(-2.35,-.4,.12);w.rotation_euler.x=-1.52;k.location=(2.66,.5,2.23);k.rotation_euler.y=.33
b.context.preferences.filepaths.save_version=0
for a in b.context.screen.areas:
    if a.type=='VIEW_3D':a.spaces.active.region_3d.view_perspective='CAMERA';a.spaces.active.overlay.show_overlays=False
b.ops.wm.save_as_mainfile(filepath=str(root/'assets'/'Courtyard.blend'),compress=True)
for name,d in cast.items():
    b.ops.object.select_all(action='DESELECT')
    r=d['ROOT'];old=r.location.copy();z=r.rotation_euler.z;r.location=(0,0,0);r.rotation_euler.z=0
    for o in [r]+list(r.children_recursive):o.select_set(True)
    b.context.view_layer.objects.active=r
    b.ops.export_scene.gltf(filepath=str(root/'assets'/(name+'.glb')),use_selection=True,export_apply=True,export_animations=False)
    r.location=old;r.rotation_euler.z=z
s.cycles.samples=56;s.render.filepath=str(root/'previews'/'Cast.png')
b.ops.render.render(write_still=True)
