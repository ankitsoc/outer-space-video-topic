"""Photoreal sugar-cube shots for Short 5, rendered with Blender (bpy) Cycles.

usage: python cube_scene.py <shot> <out_dir> [--still FRAME] [--res 1080] [--samples N]
shots: open  (macro push-in on cube, 3s)
       scale (cube drops on kitchen scale, display overloads, 4s)
       close (end push-in, 4s)
"""
import bpy, math, sys, os, argparse
from mathutils import Vector

ap = argparse.ArgumentParser()
ap.add_argument("shot"); ap.add_argument("out")
ap.add_argument("--still", type=int, default=None)
ap.add_argument("--res", type=int, default=1080)
ap.add_argument("--samples", type=int, default=40)
ap.add_argument("--step", type=int, default=1)
a = ap.parse_args(sys.argv[1:])

FPS = 30
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
sc.cycles.samples = a.samples
sc.cycles.use_denoising = True
sc.cycles.max_bounces = 6
sc.render.resolution_x = a.res
sc.render.resolution_y = int(a.res * 16 / 9)
sc.render.fps = FPS
sc.render.film_transparent = False
sc.view_settings.view_transform = "AgX"
sc.view_settings.look = "AgX - Medium High Contrast"

# ---------- world: near-black with faint cool tint ----------
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
bg = w.node_tree.nodes["Background"]
bg.inputs[0].default_value = (0.004, 0.006, 0.012, 1); bg.inputs[1].default_value = 1.0

def mat(name):
    m = bpy.data.materials.new(name); m.use_nodes = True
    return m, m.node_tree.nodes, m.node_tree.links, m.node_tree.nodes["Principled BSDF"]

# ---------- table: dark slate ----------
bpy.ops.mesh.primitive_plane_add(size=2.0)
table = bpy.context.object
m, n, l, p = mat("slate")
p.inputs["Base Color"].default_value = (0.008, 0.008, 0.009, 1)
tc = n.new("ShaderNodeTexCoord")
nz = n.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 60; nz.inputs["Detail"].default_value = 12
ramp = n.new("ShaderNodeMapRange"); ramp.inputs[3].default_value = 0.55; ramp.inputs[4].default_value = 0.9
l.new(tc.outputs["Object"], nz.inputs["Vector"]); l.new(nz.outputs["Fac"], ramp.inputs[0])
l.new(ramp.outputs[0], p.inputs["Roughness"])
bump = n.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.15
l.new(nz.outputs["Fac"], bump.inputs["Height"]); l.new(bump.outputs["Normal"], p.inputs["Normal"])
table.data.materials.append(m)

# ---------- sugar cube ----------
S = 0.016  # 1.6 cm
def make_cube(loc):
    bpy.ops.mesh.primitive_cube_add(size=S, location=loc)
    c = bpy.context.object
    bv = c.modifiers.new("bv", "BEVEL"); bv.width = S * 0.07; bv.segments = 4
    sub = c.modifiers.new("sub", "SUBSURF"); sub.levels = 3; sub.render_levels = 4
    sub.subdivision_type = "SIMPLE"
    tex = bpy.data.textures.new("grain", "VORONOI"); tex.noise_scale = 0.00045
    dp = c.modifiers.new("dp", "DISPLACE"); dp.texture = tex; dp.strength = S * 0.012
    dp.texture_coords = "OBJECT"
    m, n, l, p = mat("sugar")
    p.inputs["Base Color"].default_value = (0.93, 0.92, 0.89, 1)
    p.inputs["Subsurface Weight"].default_value = 0.35
    p.inputs["Subsurface Radius"].default_value = (0.002, 0.002, 0.0018)
    p.inputs["Subsurface Scale"].default_value = 0.6
    tc = n.new("ShaderNodeTexCoord")
    vor = n.new("ShaderNodeTexVoronoi"); vor.inputs["Scale"].default_value = 2600
    l.new(tc.outputs["Object"], vor.inputs["Vector"])
    # sparkly crystal facets: random per-cell roughness + bump
    mr = n.new("ShaderNodeMapRange"); mr.inputs[3].default_value = 0.02; mr.inputs[4].default_value = 0.75
    l.new(vor.outputs["Color"], mr.inputs[0]); l.new(mr.outputs[0], p.inputs["Roughness"])
    p.inputs["Specular IOR Level"].default_value = 0.7
    bump = n.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 1.0
    bump.inputs["Distance"].default_value = 0.0004
    l.new(vor.outputs["Distance"], bump.inputs["Height"]); l.new(bump.outputs["Normal"], p.inputs["Normal"])
    c.data.materials.append(m)
    bpy.ops.object.shade_smooth()
    return c

def area(name, loc, target, energy, size, color):
    bpy.ops.object.light_add(type="AREA", location=loc)
    L = bpy.context.object; L.data.energy = energy; L.data.size = size; L.data.color = color
    d = Vector(target) - Vector(loc); L.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    return L

def camera(lens=100, fstop=2.8):
    bpy.ops.object.camera_add(); cam = bpy.context.object
    cam.data.lens = lens; cam.data.sensor_width = 36
    cam.data.dof.use_dof = True; cam.data.dof.aperture_fstop = fstop
    sc.camera = cam
    return cam

def key_cam(cam, f, loc, aim):
    cam.location = loc
    d = Vector(aim) - Vector(loc); cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    cam.keyframe_insert("location", frame=f); cam.keyframe_insert("rotation_euler", frame=f)

def ease_all(obj, kind="SINE"):
    if obj.animation_data and obj.animation_data.action:
        try:
            curves = obj.animation_data.action.fcurves
        except AttributeError:  # Blender 5 layered actions
            curves = [fc for lay in obj.animation_data.action.layers for st in lay.strips
                      for cb in st.channelbags for fc in cb.fcurves]
        for fc in curves:
            for k in fc.keyframe_points:
                k.interpolation = kind; k.easing = "EASE_IN_OUT"
        return curves
    return []

def empty_at(loc):
    bpy.ops.object.empty_add(location=loc); return bpy.context.object

shot = a.shot
handlers = []

if shot in ("open", "close"):
    cube = make_cube((0, 0, S / 2 + 0.0001)); cube.rotation_euler = (0, 0, math.radians(28))
    area("key", (-0.12, -0.10, 0.14), (0, 0, 0.005), 1.2, 0.08, (1.0, 0.86, 0.70))
    area("rim", (0.10, 0.14, 0.05), (0, 0, 0.008), 2.5, 0.05, (0.35, 0.50, 1.0))
    area("fill", (0.15, -0.15, 0.06), (0, 0, 0.006), 0.08, 0.2, (0.8, 0.85, 1.0))
    cam = camera(100, 6.3)
    foc = empty_at((0, -S * 0.4, S * 0.6)); cam.data.dof.focus_object = foc
    frames = 3 * FPS if shot == "open" else 4 * FPS
    if shot == "open":
        key_cam(cam, 1, (0.0, -0.20, 0.075), (0, 0, S * 0.5))
        key_cam(cam, frames, (0.012, -0.135, 0.050), (0, 0, S * 0.55))
    else:
        key_cam(cam, 1, (-0.045, -0.16, 0.06), (0, 0, S * 0.5))
        key_cam(cam, frames, (-0.010, -0.085, 0.030), (0, 0, S * 0.55))
    ease_all(cam)
    sc.frame_start, sc.frame_end = 1, frames

elif shot == "scale":
    # --- kitchen scale ---
    W, D, H = 0.16, 0.16, 0.022
    bpy.ops.mesh.primitive_cube_add(location=(0, 0, H / 2)); base = bpy.context.object
    base.scale = (W / 2, D / 2, H / 2)
    bpy.ops.object.transform_apply(scale=True)
    bv = base.modifiers.new("bv", "BEVEL"); bv.width = 0.006; bv.segments = 6
    m, n, l, p = mat("abs"); p.inputs["Base Color"].default_value = (0.02, 0.02, 0.022, 1)
    p.inputs["Roughness"].default_value = 0.35; base.data.materials.append(m)
    bpy.ops.object.shade_smooth()
    # glass top
    bpy.ops.mesh.primitive_cube_add(location=(0, 0.01, H + 0.0015)); top = bpy.context.object
    top.scale = (W / 2 - 0.004, D / 2 - 0.016, 0.0015); bpy.ops.object.transform_apply(scale=True)
    bv = top.modifiers.new("bv", "BEVEL"); bv.width = 0.002; bv.segments = 3
    m, n, l, p = mat("glass"); p.inputs["Base Color"].default_value = (0.01, 0.01, 0.012, 1)
    p.inputs["Roughness"].default_value = 0.06; p.inputs["Coat Weight"].default_value = 1.0
    top.data.materials.append(m)
    TOPZ = H + 0.003
    # LCD on front lip
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, -D / 2 + 0.008, TOPZ + 0.0002)); lcd = bpy.context.object
    lcd.scale = (0.064, 0.011, 1)
    m, n, l, p = mat("lcd"); p.inputs["Base Color"].default_value = (0.0, 0.0, 0.0, 1)
    p.inputs["Roughness"].default_value = 0.15; lcd.data.materials.append(m)
    bpy.ops.object.text_add(location=(0, -D / 2 + 0.0047, TOPZ + 0.0004)); txt = bpy.context.object
    txt.data.align_x = "CENTER"; txt.data.size = 0.0085; txt.data.body = "0 g"
    m, n, l, p = mat("seg"); p.inputs["Base Color"].default_value = (0, 0, 0, 1)
    p.inputs["Emission Color"].default_value = (0.35, 0.85, 1.0, 1); p.inputs["Emission Strength"].default_value = 12
    txt.data.materials.append(m)
    # cube drops onto glass
    cube = make_cube((0, 0.015, TOPZ + S / 2)); cube.rotation_euler = (0, 0, math.radians(18))
    land = int(1.0 * FPS)
    cube.location.z = TOPZ + S / 2 + 0.05; cube.keyframe_insert("location", frame=1)
    cube.location.z = TOPZ + S / 2; cube.keyframe_insert("location", frame=land)
    for fc in ease_all(cube):
        for k in fc.keyframe_points:
            k.interpolation = "QUAD"; k.easing = "EASE_IN"
    area("key", (-0.25, -0.20, 0.30), (0, 0, 0.02), 7.0, 0.2, (1.0, 0.88, 0.74))
    area("rim", (0.20, 0.28, 0.10), (0, 0, 0.02), 6.0, 0.10, (0.35, 0.50, 1.0))
    cam = camera(65, 11)
    foc = empty_at((0, -0.03, TOPZ + 0.006)); cam.data.dof.focus_object = foc
    frames = 4 * FPS
    key_cam(cam, 1, (0.03, -0.30, 0.17), (0, -0.01, TOPZ))
    key_cam(cam, frames, (0.012, -0.21, 0.11), (0, -0.02, TOPZ))
    ease_all(cam)
    # camera jolt on impact
    for i, amp in enumerate([0, 0.004, -0.003, 0.002, -0.001, 0]):
        cam.keyframe_insert("location", frame=land + i)  # anchors
    import random; random.seed(3)
    def readout(f):
        if f < land: return "0 g"
        t = f - land
        seq = ["2 g", "380 g", "2.4 kg", "4.9 kg"]
        if t < len(seq): return seq[t]
        return "Err" if (t // 4) % 2 == 0 else ""
    def jolt(f):
        t = f - land
        amps = {0: 0.0, 1: 0.0035, 2: -0.0028, 3: 0.0018, 4: -0.001, 5: 0.0005}
        return amps.get(t, 0.0)
    handlers.append(("txt", txt, readout)); handlers.append(("jolt", cam, jolt))
    sc.frame_start, sc.frame_end = 1, frames

os.makedirs(a.out, exist_ok=True)
frames = [a.still] if a.still else range(sc.frame_start, sc.frame_end + 1, a.step)
for f in frames:
    sc.frame_set(f)
    for kind, obj, fn in handlers:
        if kind == "txt": obj.data.body = fn(f)
        if kind == "jolt": obj.location.z += fn(f)
    if os.environ.get("DBG"):
        for o in sc.objects: print("OBJ", o.name, o.type, tuple(round(v,4) for v in o.location), tuple(round(v,4) for v in o.dimensions), getattr(o.data,"body",""))
    sc.render.filepath = os.path.join(a.out, f"{shot}_{f:04d}.png")
    bpy.ops.render.render(write_still=True)
    print("done", f, flush=True)
