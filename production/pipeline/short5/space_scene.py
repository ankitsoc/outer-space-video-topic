"""Neutron star shot for Short 5 v3 (Blender bpy, Cycles, emission-only => fast).
One continuous 6.64 s shot: wide view of a spinning neutron star in a twinkling star field,
camera slowly pulling out; a companion star appears and then explodes.
usage: python space_scene.py out_dir [--still F] [--res 1080] [--samples 16] [--first N] [--step N]
"""
import bpy, bmesh, math, random, sys, os, argparse
from mathutils import Vector

ap = argparse.ArgumentParser()
ap.add_argument("out"); ap.add_argument("--still", type=int); ap.add_argument("--res", type=int, default=1080)
ap.add_argument("--samples", type=int, default=16); ap.add_argument("--first", type=int, default=1)
ap.add_argument("--step", type=int, default=1)
a = ap.parse_args(sys.argv[1:])

FPS = 30; NF = 199
APPEAR = 136; BOOM = 170          # companion fades in, then explodes (frames)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = a.samples
sc.cycles.use_denoising = True; sc.cycles.max_bounces = 0
sc.render.resolution_x = a.res; sc.render.resolution_y = int(a.res * 16 / 9); sc.render.fps = FPS
sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - High Contrast"
sc.frame_start, sc.frame_end = 1, NF
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0, 0, 0, 1)

def emis_mat(name):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(em.outputs[0], out.inputs[0])
    return m, nt, em, out

# ---------------- star field: tiny ico spheres on a big shell ----------------
rnd = random.Random(11)
bm = bmesh.new()
col_layer = bm.loops.layers.color.new("star")
R = 120.0
for i in range(2600):
    # uniform direction
    z = rnd.uniform(-1, 1); t = rnd.uniform(0, 2 * math.pi); r = math.sqrt(1 - z * z)
    d = Vector((r * math.cos(t), r * math.sin(t), z))
    mag = rnd.random() ** 3.2                     # many faint, few bright
    size = 0.05 + 0.10 * mag + rnd.uniform(0, 0.02)
    res = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=size)
    bmesh.ops.translate(bm, verts=res["verts"], vec=d * R)
    tint = rnd.random()
    c = (0.15 + 0.85 * mag, rnd.random(), tint, 1.0)   # r=brightness, g=twinkle phase, b=colour temp
    faces = {f for v in res["verts"] for f in v.link_faces}
    for f in faces:
        for lp in f.loops: lp[col_layer] = c
me = bpy.data.meshes.new("stars"); bm.to_mesh(me); bm.free()
stars = bpy.data.objects.new("stars", me); sc.collection.objects.link(stars)
m, nt, em, out = emis_mat("starmat")
attr = nt.nodes.new("ShaderNodeVertexColor"); attr.layer_name = "star"
sep = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(attr.outputs["Color"], sep.inputs[0])
# twinkle: brightness * (0.75 + 0.25 * sin(frame*rate + phase*2pi))
tval = nt.nodes.new("ShaderNodeValue"); tval.name = "time"
fcur = tval.outputs[0].driver_add("default_value"); fcur.driver.expression = "frame/30"
ph = nt.nodes.new("ShaderNodeMath"); ph.operation = "MULTIPLY"; ph.inputs[1].default_value = 6.283
nt.links.new(sep.outputs[1], ph.inputs[0])
rate = nt.nodes.new("ShaderNodeMath"); rate.operation = "MULTIPLY"; rate.inputs[1].default_value = 5.0
nt.links.new(tval.outputs[0], rate.inputs[0])
ad = nt.nodes.new("ShaderNodeMath"); ad.operation = "ADD"; nt.links.new(rate.outputs[0], ad.inputs[0]); nt.links.new(ph.outputs[0], ad.inputs[1])
sn = nt.nodes.new("ShaderNodeMath"); sn.operation = "SINE"; nt.links.new(ad.outputs[0], sn.inputs[0])
tw = nt.nodes.new("ShaderNodeMath"); tw.operation = "MULTIPLY_ADD"; tw.inputs[1].default_value = 0.28; tw.inputs[2].default_value = 0.72
nt.links.new(sn.outputs[0], tw.inputs[0])
br = nt.nodes.new("ShaderNodeMath"); br.operation = "MULTIPLY"; nt.links.new(sep.outputs[0], br.inputs[0]); nt.links.new(tw.outputs[0], br.inputs[1])
st = nt.nodes.new("ShaderNodeMath"); st.operation = "MULTIPLY"; st.inputs[1].default_value = 7.0
nt.links.new(br.outputs[0], st.inputs[0]); nt.links.new(st.outputs[0], em.inputs["Strength"])
ramp = nt.nodes.new("ShaderNodeValToRGB"); cr = ramp.color_ramp
cr.elements[0].color = (1.0, 0.78, 0.6, 1); cr.elements[1].color = (0.7, 0.82, 1.0, 1)
el = cr.elements.new(0.5); el.color = (1, 1, 1, 1)
nt.links.new(sep.outputs[2], ramp.inputs[0]); nt.links.new(ramp.outputs[0], em.inputs["Color"])
stars.data.materials.append(m)

# ---------------- neutron star ----------------
bpy.ops.mesh.primitive_uv_sphere_add(segments=96, ring_count=48, radius=1.0)
ns = bpy.context.object; bpy.ops.object.shade_smooth()
m, nt, em, out = emis_mat("nsmat")
tc = nt.nodes.new("ShaderNodeTexCoord")
nz = nt.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 5; nz.inputs["Detail"].default_value = 14
nz.inputs["Roughness"].default_value = 0.62
nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
cr_ = nt.nodes.new("ShaderNodeValToRGB"); c = cr_.color_ramp
c.elements[0].position = 0.32; c.elements[0].color = (0.05, 0.14, 0.75, 1)
c.elements[1].position = 0.8; c.elements[1].color = (0.62, 0.80, 1.0, 1)
nt.links.new(nz.outputs["Fac"], cr_.inputs[0])
# limb brightening via fresnel (hot thin atmosphere)
fr = nt.nodes.new("ShaderNodeFresnel"); fr.inputs["IOR"].default_value = 1.6
mx = nt.nodes.new("ShaderNodeMath"); mx.operation = "MULTIPLY_ADD"; mx.inputs[1].default_value = 3.5; mx.inputs[2].default_value = 1.3
nt.links.new(fr.outputs[0], mx.inputs[0])
nt.links.new(cr_.outputs[0], em.inputs["Color"]); nt.links.new(mx.outputs[0], em.inputs["Strength"])
ns.data.materials.append(m)
ns.rotation_euler = (math.radians(18), 0, 0)
ns.keyframe_insert("rotation_euler", frame=1)
ns.rotation_euler = (math.radians(18), 0, math.radians(18 + 140)); ns.keyframe_insert("rotation_euler", frame=NF)
# ---------------- companion star (appears, then explodes) ----------------
CP = Vector((3.6, 1.2, 0.9))
bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32, radius=0.85, location=CP); comp = bpy.context.object
bpy.ops.object.shade_smooth()
m, nt, em, out = emis_mat("compmat")
nz = nt.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 9; nz.inputs["Detail"].default_value = 8
tc = nt.nodes.new("ShaderNodeTexCoord"); nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
cr_ = nt.nodes.new("ShaderNodeValToRGB"); c = cr_.color_ramp
c.elements[0].position = 0.3; c.elements[0].color = (1.0, 0.45, 0.12, 1); c.elements[1].position = 0.75; c.elements[1].color = (1.0, 0.85, 0.55, 1)
nt.links.new(nz.outputs["Fac"], cr_.inputs[0]); nt.links.new(cr_.outputs[0], em.inputs["Color"])
comp.data.materials.append(m)
cstr = em.inputs["Strength"]
comp_em = em
# brightness keys: invisible -> fade in -> flare -> gone
for f, v in ((1, 0.0), (APPEAR, 0.0), (APPEAR + 14, 3.0), (BOOM - 3, 3.5), (BOOM, 120.0), (BOOM + 5, 0.0)):
    cstr.default_value = v; cstr.keyframe_insert("default_value", frame=f)
comp.scale = (0.001,) * 3; comp.keyframe_insert("scale", frame=APPEAR)
comp.scale = (1, 1, 1); comp.keyframe_insert("scale", frame=APPEAR + 14)
comp.scale = (1.15, 1.15, 1.15); comp.keyframe_insert("scale", frame=BOOM)
comp.scale = (0.4, 0.4, 0.4); comp.keyframe_insert("scale", frame=BOOM + 5)

# explosion shell: noisy, semi-transparent, hot -> cooling colours
def shell(name, r_end, dur, col_a, col_b, scale_noise, strength):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=5, radius=1.0, location=CP); s = bpy.context.object
    bpy.ops.object.shade_smooth()
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); em = nt.nodes.new("ShaderNodeEmission")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent"); mix = nt.nodes.new("ShaderNodeMixShader")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nz = nt.nodes.new("ShaderNodeTexNoise"); nz.noise_dimensions = "4D"
    nz.inputs["Scale"].default_value = scale_noise; nz.inputs["Detail"].default_value = 12; nz.inputs["Roughness"].default_value = 0.65
    tv = nt.nodes.new("ShaderNodeValue"); d = tv.outputs[0].driver_add("default_value"); d.driver.expression = "frame/25"
    nt.links.new(tv.outputs[0], nz.inputs["W"]); nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    mr = nt.nodes.new("ShaderNodeMapRange"); mr.inputs[1].default_value = 0.5; mr.inputs[2].default_value = 0.78
    nt.links.new(nz.outputs["Fac"], mr.inputs[0])
    lw = nt.nodes.new("ShaderNodeLayerWeight"); lw.inputs["Blend"].default_value = 0.6
    edge = nt.nodes.new("ShaderNodeMath"); edge.operation = "POWER"; edge.inputs[1].default_value = 1.4
    nt.links.new(lw.outputs["Facing"], edge.inputs[0])
    alpha = nt.nodes.new("ShaderNodeMath"); alpha.operation = "MULTIPLY"
    nt.links.new(mr.outputs[0], alpha.inputs[0]); nt.links.new(edge.outputs[0], alpha.inputs[1])
    fade = nt.nodes.new("ShaderNodeValue"); fade.name = "fade"
    a2 = nt.nodes.new("ShaderNodeMath"); a2.operation = "MULTIPLY"; nt.links.new(alpha.outputs[0], a2.inputs[0]); nt.links.new(fade.outputs[0], a2.inputs[1])
    cr = nt.nodes.new("ShaderNodeValToRGB"); cc = cr.color_ramp
    cc.elements[0].color = col_b; cc.elements[1].color = col_a
    nt.links.new(nz.outputs["Fac"], cr.inputs[0])
    em.inputs["Strength"].default_value = strength
    nt.links.new(cr.outputs[0], em.inputs["Color"])
    nt.links.new(a2.outputs[0], mix.inputs[0]); nt.links.new(tr.outputs[0], mix.inputs[1]); nt.links.new(em.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs[0])
    s.data.materials.append(m)
    fv = fade.outputs[0]
    for f, sv, fa in ((BOOM - 1, 0.01, 0.0), (BOOM, 0.3, 1.0), (BOOM + dur, r_end, 0.55)):
        s.scale = (sv,) * 3; s.keyframe_insert("scale", frame=f)
        fv.default_value = fa; fv.keyframe_insert("default_value", frame=f)
    for fc in s.animation_data.action.layers[0].strips[0].channelbags[0].fcurves if hasattr(s.animation_data.action, "layers") else s.animation_data.action.fcurves:
        for k in fc.keyframe_points: k.interpolation = "QUAD"; k.easing = "EASE_OUT"
    return s
shell("shellA", 7.5, NF - BOOM, (1.0, 0.9, 0.75, 1), (1.0, 0.32, 0.06, 1), 2.6, 14.0)
shell("shellB", 4.5, NF - BOOM, (0.7, 0.82, 1.0, 1), (0.85, 0.2, 0.45, 1), 4.0, 10.0)

# ---------------- camera: wide, continuous pull-out with slow orbit ----------------
bpy.ops.object.camera_add(); cam = bpy.context.object; sc.camera = cam
cam.data.lens = 35; cam.data.sensor_width = 36; cam.data.clip_end = 500
def aim(loc, target):
    cam.location = loc; cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
keys = [(1, (0.0, -9.5, 1.2), (0.5, 0, 0.1)), (NF, (2.6, -21.0, 3.2), (1.6, 0.4, 0.4))]
for f, loc, tgt in keys:
    aim(loc, tgt); cam.keyframe_insert("location", frame=f); cam.keyframe_insert("rotation_euler", frame=f)
act = cam.animation_data.action
fcs = act.layers[0].strips[0].channelbags[0].fcurves if hasattr(act, "layers") else act.fcurves
for fc in fcs:
    for k in fc.keyframe_points: k.interpolation = "SINE"; k.easing = "EASE_IN_OUT"

os.makedirs(a.out, exist_ok=True)
frames = [a.still] if a.still else range(a.first, NF + 1, a.step)
for f in frames:
    sc.frame_set(f)
    sc.render.filepath = os.path.join(a.out, f"ns_{f:04d}.png")
    bpy.ops.render.render(write_still=True)
    print("done", f, flush=True)
