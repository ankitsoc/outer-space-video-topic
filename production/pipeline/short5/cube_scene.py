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
ap.add_argument("--first", type=int, default=None)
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
p.inputs["Base Color"].default_value = (0.011, 0.0095, 0.008, 1)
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
    tex = bpy.data.textures.new("grain", "VORONOI"); tex.noise_scale = 0.0003
    dp = c.modifiers.new("dp", "DISPLACE"); dp.texture = tex; dp.strength = S * 0.018
    tex2 = bpy.data.textures.new("chips", "CLOUDS"); tex2.noise_scale = 0.0035; tex2.noise_depth = 3
    dp2 = c.modifiers.new("dp2", "DISPLACE"); dp2.texture = tex2; dp2.strength = S * 0.035; dp2.texture_coords = "OBJECT"; dp2.mid_level = 0.6
    dp.texture_coords = "OBJECT"
    m, n, l, p = mat("sugar")
    p.inputs["Base Color"].default_value = (0.95, 0.94, 0.92, 1)
    p.inputs["Subsurface Weight"].default_value = 0.5
    p.inputs["Subsurface Radius"].default_value = (0.0015, 0.0015, 0.0013)
    p.inputs["Subsurface Scale"].default_value = 0.5
    p.inputs["Specular IOR Level"].default_value = 0.9
    p.inputs["IOR"].default_value = 1.54
    tc = n.new("ShaderNodeTexCoord")
    # granules: two voronoi scales; each crystal gets a random tilted facet normal
    vor = n.new("ShaderNodeTexVoronoi"); vor.inputs["Scale"].default_value = 2200
    vor.inputs["Randomness"].default_value = 1.0
    l.new(tc.outputs["Object"], vor.inputs["Vector"])
    vor2 = n.new("ShaderNodeTexVoronoi"); vor2.inputs["Scale"].default_value = 5200
    l.new(tc.outputs["Object"], vor2.inputs["Vector"])
    # roughness: most crystals glossy (glints), some matte
    mr = n.new("ShaderNodeMapRange"); mr.inputs[1].default_value = 0.0; mr.inputs[2].default_value = 1.0
    mr.inputs[3].default_value = 0.05; mr.inputs[4].default_value = 0.55
    sep = n.new("ShaderNodeSeparateColor"); l.new(vor.outputs["Color"], sep.inputs[0])
    l.new(sep.outputs[0], mr.inputs[0]); l.new(mr.outputs[0], p.inputs["Roughness"])
    # facet normal: perturb with cell colour (random direction) + fine bump from distance
    sub = n.new("ShaderNodeVectorMath"); sub.operation = "SUBTRACT"
    l.new(vor.outputs["Color"], sub.inputs[0]); sub.inputs[1].default_value = (0.5, 0.5, 0.5)
    sc_ = n.new("ShaderNodeVectorMath"); sc_.operation = "SCALE"; sc_.inputs["Scale"].default_value = 1.05
    l.new(sub.outputs[0], sc_.inputs[0])
    geo = n.new("ShaderNodeNewGeometry")
    add = n.new("ShaderNodeVectorMath"); add.operation = "ADD"
    l.new(geo.outputs["Normal"], add.inputs[0]); l.new(sc_.outputs[0], add.inputs[1])
    nrm = n.new("ShaderNodeVectorMath"); nrm.operation = "NORMALIZE"; l.new(add.outputs[0], nrm.inputs[0])
    bump = n.new("ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.8
    bump.inputs["Distance"].default_value = 0.0003
    hsum = n.new("ShaderNodeMath"); hsum.operation = "ADD"
    l.new(vor.outputs["Distance"], hsum.inputs[0]); l.new(vor2.outputs["Distance"], hsum.inputs[1])
    l.new(hsum.outputs[0], bump.inputs["Height"]); l.new(nrm.outputs[0], bump.inputs["Normal"])
    l.new(bump.outputs["Normal"], p.inputs["Normal"])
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
    area("key", (-0.16, -0.06, 0.05), (0, 0, 0.006), 2.2, 0.015, (1.0, 0.86, 0.70))
    area("rim", (0.10, 0.14, 0.05), (0, 0, 0.008), 2.0, 0.04, (0.35, 0.50, 1.0))
    area("fill", (0.15, -0.15, 0.10), (0, 0, 0.006), 0.07, 0.25, (0.8, 0.85, 1.0))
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
    # stainless kitchen scale, front LCD, cube enters from above and lands at 1.8 s
    W, D, H = 0.18, 0.18, 0.024
    bpy.ops.mesh.primitive_cube_add(location=(0, 0, H / 2)); base = bpy.context.object
    base.scale = (W / 2, D / 2, H / 2); bpy.ops.object.transform_apply(scale=True)
    bv = base.modifiers.new("bv", "BEVEL"); bv.width = 0.008; bv.segments = 8
    m, n, l, p = mat("plastic"); p.inputs["Base Color"].default_value = (0.52, 0.52, 0.51, 1)
    p.inputs["Roughness"].default_value = 0.45; base.data.materials.append(m)
    bpy.ops.object.shade_smooth()
    # brushed steel platform
    bpy.ops.mesh.primitive_cube_add(location=(0, 0.012, H + 0.002)); top = bpy.context.object
    top.scale = (W / 2 - 0.008, D / 2 - 0.026, 0.002); bpy.ops.object.transform_apply(scale=True)
    bv = top.modifiers.new("bv", "BEVEL"); bv.width = 0.003; bv.segments = 4
    m, n, l, p = mat("steel"); p.inputs["Base Color"].default_value = (0.78, 0.78, 0.78, 1)
    p.inputs["Metallic"].default_value = 1.0; p.inputs["Roughness"].default_value = 0.28
    p.inputs["Anisotropic"].default_value = 0.0
    tc = n.new("ShaderNodeTexCoord"); mp = n.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1, 400, 1)
    nz = n.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 3; nz.inputs["Detail"].default_value = 6
    l.new(tc.outputs["Object"], mp.inputs[0]); l.new(mp.outputs[0], nz.inputs["Vector"])
    bp = n.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.12
    l.new(nz.outputs["Fac"], bp.inputs["Height"]); l.new(bp.outputs["Normal"], p.inputs["Normal"])
    top.data.materials.append(m); bpy.ops.object.shade_smooth()
    TOPZ = H + 0.004
    # LCD window on the front strip
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, -D / 2 + 0.011, H + 0.0003)); lcd = bpy.context.object
    lcd.scale = (0.07, 0.013, 1)
    m, n, l, p = mat("lcdglass"); p.inputs["Base Color"].default_value = (0.012, 0.016, 0.014, 1)
    p.inputs["Roughness"].default_value = 0.08; lcd.data.materials.append(m)
    bpy.ops.object.text_add(location=(0.0, -D / 2 + 0.0065, H + 0.0006)); txt = bpy.context.object
    txt.data.align_x = "CENTER"; txt.data.size = 0.011; txt.data.body = "0.0 g"
    m, n, l, p = mat("seg"); p.inputs["Base Color"].default_value = (0, 0, 0, 1)
    p.inputs["Emission Color"].default_value = (0.55, 1.0, 0.75, 1); p.inputs["Emission Strength"].default_value = 9
    txt.data.materials.append(m)
    # small printed button labels for realism
    for x, lab in ((-0.058, "ON/OFF"), (0.058, "TARE")):
        bpy.ops.object.text_add(location=(x, -D / 2 + 0.006, H + 0.0004)); b = bpy.context.object
        b.data.align_x = "CENTER"; b.data.size = 0.004; b.data.body = lab
        mb, nb, lb, pb = mat("ink"); pb.inputs["Base Color"].default_value = (0.25, 0.25, 0.25, 1)
        b.data.materials.append(mb)
    cube = make_cube((0, 0.02, TOPZ + S / 2)); cube.rotation_euler = (0, 0, math.radians(14))
    FR = 90; land = 54
    cube.location.z = TOPZ + S / 2 + 0.16; cube.keyframe_insert("location", frame=36)
    cube.location.z = TOPZ + S / 2; cube.keyframe_insert("location", frame=land)
    for fc in ease_all(cube):
        for k in fc.keyframe_points:
            k.interpolation = "QUAD"; k.easing = "EASE_IN"
    area("key", (-0.30, -0.25, 0.35), (0, 0, 0.02), 6.0, 0.30, (1.0, 0.90, 0.78))
    area("rim", (0.25, 0.30, 0.15), (0, 0, 0.02), 7.0, 0.15, (0.45, 0.58, 1.0))
    area("top", (0.0, 0.05, 0.45), (0, 0, 0.0), 2.0, 0.4, (1, 1, 1))
    cam = camera(70, 16)
    foc = empty_at((0, -0.035, H + 0.004)); cam.data.dof.focus_object = foc
    key_cam(cam, 1, (0.0, -0.36, 0.135), (0, -0.03, 0.028))
    key_cam(cam, FR, (0.0, -0.32, 0.12), (0, -0.028, 0.028))
    ease_all(cam)
    def readout(f):
        if f < land: return "0.0 g"
        t = (f - land) // 2
        seq = ["16.4 g", "8.31 kg", "Err", "Err", "", "Err", "Err", "", "Err", "Err", "", "Err"]
        return seq[min(t, len(seq) - 1)]
    def jolt(f):
        t = f - land
        return {0: -0.0018, 1: 0.0012, 2: -0.0008, 3: 0.0005, 4: -0.0002}.get(t, 0.0)
    def dip(f):  # platform presses down
        t = f - land
        return -0.0015 if t >= 0 else 0.0
    handlers.append(("txt", txt, readout)); handlers.append(("jolt", cam, jolt))
    handlers.append(("dip", top, dip)); handlers.append(("dip", cube, dip))
    sc.frame_start, sc.frame_end = 1, FR

os.makedirs(a.out, exist_ok=True)
frames = [a.still] if a.still else range(a.first or sc.frame_start, sc.frame_end + 1, a.step)
for f in frames:
    sc.frame_set(f)
    for kind, obj, fn in handlers:
        if kind == "txt": obj.data.body = fn(f)
        if kind == "jolt": obj.location.z += fn(f)
        if kind == "dip":
            if obj.animation_data is None:
                obj["z0"] = obj.get("z0", obj.location.z); obj.location.z = obj["z0"] + fn(f)
            else:
                obj.location.z += fn(f)
    if os.environ.get("DBG"):
        for o in sc.objects: print("OBJ", o.name, o.type, tuple(round(v,4) for v in o.location), tuple(round(v,4) for v in o.dimensions), getattr(o.data,"body",""))
    sc.render.filepath = os.path.join(a.out, f"{shot}_{f:04d}.png")
    bpy.ops.render.render(write_still=True)
    print("done", f, flush=True)
