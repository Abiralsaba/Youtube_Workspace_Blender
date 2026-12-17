# Directing a new episode

Start with hello.json, which is short enough to read in one pass. Keep a separate file per scene and preserve your raw voice recordings. Output and recording folders are keyed by the episode id. Change the id immediately after duplicating a scene.

### Coordinates and timing

The ground is Z=0. X goes right on screen for a front camera. Positive Y moves into the village. A character faces toward negative Y at 0° and toward positive X at 90°. The children stand about 2.6 units tall and Dadu is 22% taller. Allow roughly 1.5 units between heads. The two gold lanterns hang at X ±2.87, Y 2, Z 3.10. Each has a soft orange body with dark caps. For close-ups, move the camera closer or raise the lens value and aim near the eyes. Check the near foreground for accidental occlusions.

Use seconds throughout JSON. Frame 1 represents 0 seconds. The 24 fps scene keys most poses every other frame. Place cuts on multiples of 0.125 s to line up with the draft at 8 fps. Pose changes at cuts are visible if you move the camera timing alone.

### Episode fields

| Key | Contents |
|---|---|
| id, title, seconds | Lowercase id matching filename without extension, title, positive whole seconds |
| cast | Map of actor to [x, y, yawDegrees]. Omit an actor to hide it. |
| shots | [start, label, cameraXYZ, aimXYZ, lensMm, pushFraction]. Begin at zero. A push of 0.08 moves 8% of the distance toward the aim point while refocusing. |
| lines | [start, end, speaker, Bangla text, English text]. Sorted without overlap. Human speakers only. Use the meow effect for Milo. |
| actions | [start, end, actor, action]. Motions ease in and out. Use the verbs below. |
| moves | Optional tracks by actor. Each key is [seconds, x, y, yawDegrees]. Start at 0. Position and angle interpolate. Add stationary keys during pauses. A track overrides the static cast position. |
| holds | Optional [start, end, actor, L or R] entries. Raises the corresponding forearm. |
| props | Object with Wallet or Kite tracks. Each key is [time, x, y, z, EulerX, EulerY, EulerZ] in degrees. Use {} for none. |
| sounds | Optional [time, effect] entries with chime, pluck, meow or whoosh. |

### Performance controls

**Ryan, Noor, Dadu** can look down with `down`, glance up with `dream`, tilt their heads and gesture with `ask`, raise the right arm with `point`, present with `show`, lift both arms with `remember`, or use `nod` and `cheer`. **Milo** uses `sniff` and `jump`. Two hops happen in the last half of the jump window. Use a window of 3–7 seconds for readable motion. Idle movement, blinks and dialogue mouth keys are automatic. Use separate angles and pauses so the viewer can follow each decision.

The rigs use a hierarchy of rigid parts with named pivot objects. There are no skinned bone armatures, inverse kinematics, cloth simulation or automated finger grasping. The controls are intended for stylized toy-like acting. Walks use procedural strides and can slide. Refine foot contacts manually. Prop holds are staged by hand in world coordinates. The pilot cuts on the pickup and handover, and the kite flight is stylized. When moving an actor, reposition their props and adjust those cuts too.

In Blender, expand CAST collections in the Outliner. Move the root to stage a character. Rotate body, head, armL, elbowL or handL in local space, with R on the opposite side. Use hip, knee and foot pivots for legs. LookL/R control pupil position. Scale eyeL/R locally on Z to blink. Mouth scale controls opening. Reduce smile scale when opening the mouth. Milo has head, tail and legLF/RF/LB/RB. Select the part in the Outliner and press I over the 3D view to key poses. Use a saved manual copy. For clean pose work, append a CAST collection from Courtyard.blend into a separate scene. Ryan starts in a greeting pose in that file. The four GLBs contain the static nested models in that pose, without animation tracks.

### Extending the kit

The first argument to world.py's ball, box and line functions is the parent object or None for world space. Colors are six hex digits. Build each new prop in props(), add it to the returned tuple, unpack it in build.py and library.py, and extend the allowed names in lantern.py. Use distinctive character silhouettes and avoid using new random materials each frame. Existing scripts are local and deterministic.

For a new location, duplicate the project and change the environment in scene(). Keep light and render settings or move those to a separate function. Test the central two-shot, a wide, and a detail insert. Check the output before spending time rendering every frame.
