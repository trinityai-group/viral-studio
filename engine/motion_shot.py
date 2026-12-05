"""Trinity Motion — Blender (headless): one photo + its depth map -> a cinematic camera move.

  blender -b -P motion_shot.py -- <photo> <depth.png> <out_dir> <preset> <frames> <width> <height>

The photo is laid on a plane and pushed into 3D by its depth map (2.5D parallax), then a camera
flies a preset path over it. Nothing is invented: only what is in the photo moves.
Presets (Higgsfield-style names): dolly_in, dolly_out, crash_zoom, dolly_zoom, orbit_left,
orbit_right, crane_up, crane_down, drone_push, parallax_sway.
"""
import math
import sys

import bpy

argv = sys.argv[sys.argv.index("--") + 1:]
photo, depth, out_dir, preset = argv[0], argv[1], argv[2], argv[3]
FR, W, H = int(argv[4]), int(argv[5]), int(argv[6])

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "BLENDER_EEVEE"
sc.render.resolution_x, sc.render.resolution_y = W, H
sc.render.fps = 30
sc.frame_start, sc.frame_end = 1, FR
sc.render.image_settings.file_format = "JPEG"
sc.render.image_settings.quality = 93
sc.render.filepath = out_dir.rstrip("/") + "/f_"
sc.view_settings.view_transform = "Standard"           # the photo's own colours, no tone-mapping
sc.world = bpy.data.worlds.new("w")
sc.world.color = (0, 0, 0)

img = bpy.data.images.load(photo)
asp = img.size[0] / img.size[1]
bpy.ops.mesh.primitive_plane_add(size=2)                 # plane: photo aspect, 2 units high
pl = bpy.context.object
pl.scale = (asp, 1, 1)
bpy.ops.object.transform_apply(scale=True)
sub = pl.modifiers.new("sub", "SUBSURF")
sub.subdivision_type = "SIMPLE"
sub.levels = sub.render_levels = 8
tex = bpy.data.textures.new("depth", "IMAGE")
tex.image = bpy.data.images.load(depth)
tex.image.colorspace_settings.name = "Non-Color"
disp = pl.modifiers.new("disp", "DISPLACE")
disp.texture, disp.texture_coords = tex, "UV"
disp.strength, disp.mid_level = 0.5, 0.0
mat = bpy.data.materials.new("m")
mat.use_nodes = True
nt = mat.node_tree
nt.nodes.clear()
ti = nt.nodes.new("ShaderNodeTexImage")
ti.image, ti.extension = img, "EXTEND"
em, out = nt.nodes.new("ShaderNodeEmission"), nt.nodes.new("ShaderNodeOutputMaterial")
nt.links.new(ti.outputs["Color"], em.inputs["Color"])
nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
pl.data.materials.append(mat)

cd = bpy.data.cameras.new("c")
cd.lens, cd.sensor_fit, cd.sensor_height = 50, "VERTICAL", 24
cam = bpy.data.objects.new("c", cd)
sc.collection.objects.link(cam)
sc.camera = cam

# distance at which the photo fills the frame (both ways) with a margin for the moves
out_asp = W / H
k = cd.lens / cd.sensor_height
D = min(2 * 0.84 * k, 2 * 0.84 * asp * k / out_asp)
LIFT = 0.36                                              # the displaced surface sits above the plane
sx = max(0.0, min(asp - 0.75 * out_asp * D / k / 2, 0.5))   # sideways room for orbits/sways

# each preset: list of (frame fraction, (x, y, z-distance factor), (rot x, rot y, rot z), lens)
P = {
    "dolly_in":     [(0, (0, 0, 1.06), (0, 0, 0), 50), (1, (0, 0.02, 0.80), (0.03, 0, 0), 50)],
    "dolly_out":    [(0, (0, 0.02, 0.80), (0.03, 0, 0), 50), (1, (0, 0, 1.06), (0, 0, 0), 50)],
    "crash_zoom":   [(0, (0, 0, 1.06), (0, 0, 0), 50), (0.55, (0, 0, 1.0), (0, 0, 0), 50),
                     (1, (0, 0.01, 0.62), (0, 0, 0), 50)],
    "dolly_zoom":   [(0, (0, 0, 0.78), (0, 0, 0), 38), (1, (0, 0, 1.06), (0, 0, 0), 52)],
    "orbit_left":   [(0, (sx, 0, 0.9), (0, 0.07, 0), 50), (1, (-sx, 0, 0.9), (0, -0.07, 0), 50)],
    "orbit_right":  [(0, (-sx, 0, 0.9), (0, -0.07, 0), 50), (1, (sx, 0, 0.9), (0, 0.07, 0), 50)],
    "crane_up":     [(0, (0, -0.22, 0.9), (-0.06, 0, 0), 50), (1, (0, 0.22, 0.9), (0.06, 0, 0), 50)],
    "crane_down":   [(0, (0, 0.22, 0.9), (0.06, 0, 0), 50), (1, (0, -0.22, 0.9), (-0.06, 0, 0), 50)],
    "drone_push":   [(0, (0, -0.18, 1.05), (-0.10, 0, 0.02), 44), (1, (0, 0.12, 0.74), (0.02, 0, -0.02), 44)],
    "parallax_sway":[(0, (-sx * 0.6, 0, 0.92), (0, -0.04, 0), 50), (0.5, (sx * 0.6, 0.02, 0.9), (0, 0.04, 0), 50),
                     (1, (-sx * 0.6, 0, 0.92), (0, -0.04, 0), 50)],
}
keys = P.get(preset) or P["dolly_in"]
for frac, (x, y, z), (rx, ry, rz), lens in keys:
    f = 1 + round(frac * (FR - 1))
    sc.frame_set(f)
    cam.location = (x, y, D * z + LIFT)
    cam.rotation_euler = (rx, ry, rz)
    cd.lens = lens
    cam.keyframe_insert("location", frame=f)
    cam.keyframe_insert("rotation_euler", frame=f)
    cd.keyframe_insert("lens", frame=f)

# smooth easing (crash zoom: slow start, then a hard punch-in)
for owner in (cam, cd):
    ad = owner.animation_data
    act = ad.action if ad else None
    fcs = getattr(act, "fcurves", None) or []
    for fc in fcs:
        for kp in fc.keyframe_points:
            kp.interpolation = "BEZIER"
            kp.easing = "EASE_IN" if preset == "crash_zoom" else "EASE_IN_OUT"

cd.dof.use_dof = True
cd.dof.focus_distance = D * 0.9 + 0.1
cd.dof.aperture_fstop = 3.2
blur = preset in ("crash_zoom", "orbit_left", "orbit_right")
for holder, attr in ((sc.render, "use_motion_blur"), (sc.eevee, "use_motion_blur")):
    if hasattr(holder, attr):
        setattr(holder, attr, blur)
bpy.ops.render.render(animation=True)
