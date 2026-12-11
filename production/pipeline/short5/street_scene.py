"""Street -> sky pull-out for Short 5 v3 (Blender bpy, Cycles).
Stylised walkers and cyclists on a sunny sidewalk (tilt-shift miniature look);
camera starts just above one walker and rockets straight up over a city grid.
usage: python street_scene.py out_dir [--still F] [--res 720] [--samples 24] [--first N] [--step N]
"""
import bpy, math, random, sys, os, argparse
from mathutils import Vector

ap = argparse.ArgumentParser()
ap.add_argument("out"); ap.add_argument("--still", type=int); ap.add_argument("--res", type=int, default=720)
ap.add_argument("--samples", type=int, default=24); ap.add_argument("--first", type=int, default=1)
ap.add_argument("--step", type=int, default=1)
a = ap.parse_args(sys.argv[1:])
FPS = 30; NF = 48
rnd = random.Random(21)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = a.samples
sc.cycles.use_denoising = True; sc.cycles.max_bounces = 4
sc.render.resolution_x = a.res; sc.render.resolution_y = int(a.res * 16 / 9); sc.render.fps = FPS
sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"
sc.frame_start, sc.frame_end = 1, NF
sc.render.use_persistent_data = True
sc.view_settings.exposure = -0.9

# sky + sun
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
nt = w.node_tree; bg = nt.nodes["Background"]
sky = nt.nodes.new("ShaderNodeTexSky")
try:
    sky.sky_type = "NISHITA"; sky.sun_elevation = math.radians(38); sky.sun_rotation = math.radians(140)
except Exception:
    pass
nt.links.new(sky.outputs[0], bg.inputs[0]); bg.inputs[1].default_value = 0.35
bpy.ops.object.light_add(type="SUN"); sun = bpy.context.object
sun.data.energy = 3.0; sun.data.angle = math.radians(1.5); sun.data.color = (1.0, 0.95, 0.88)
sun.rotation_euler = (math.radians(52), 0, math.radians(140))

MATS = {}
def mat(name, col, rough=0.6, metal=0.0):
    if name in MATS: return MATS[name]
    m = bpy.data.materials.new(name); m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*col, 1); p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    MATS[name] = m; return m

def box(name, loc, size, m, parent=None):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc); o = bpy.context.object; o.name = name
    o.scale = size; o.data.materials.append(m)
    if parent: o.parent = parent
    return o
def cyl(loc, r, h, m, rot=(0, 0, 0), parent=None, verts=16):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=h, location=loc, rotation=rot)
    o = bpy.context.object; o.data.materials.append(m)
    if parent: o.parent = parent
    for pl in o.data.polygons: pl.use_smooth = True
    return o
def sph(loc, r, m, parent=None, scale=(1, 1, 1)):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=12, radius=r, location=loc)
    o = bpy.context.object; o.data.materials.append(m); o.scale = scale
    if parent: o.parent = parent
    for pl in o.data.polygons: pl.use_smooth = True
    return o
def empty(loc, parent=None):
    bpy.ops.object.empty_add(location=loc); o = bpy.context.object
    if parent: o.parent = parent
    return o

# ---------------- ground: road, bike lane, curbs, sidewalks ----------------
asph = mat("asphalt", (0.045, 0.045, 0.05), 0.85)
conc = mat("concrete", (0.55, 0.53, 0.5), 0.8)
paint = mat("paint", (0.9, 0.88, 0.8), 0.6)
grass = mat("grass", (0.10, 0.22, 0.06), 0.9)
bikel = mat("bikelane", (0.35, 0.12, 0.08), 0.85)
L = 900
box("road", (0, 0, -0.05), (7, L, 0.1), asph)
for xs in (-1, 1):
    box("bike", (xs * 2.9, 0, 0.002), (1.2, L, 0.004), bikel)
    box("curb", (xs * 3.6, 0, 0.07), (0.2, L, 0.14), conc)
    box("walk", (xs * 5.6, 0, 0.06), (3.8, L, 0.12), conc)
    box("verge", (xs * 7.9, 0, 0.05), (0.8, L, 0.1), grass)
for y in range(-450, 450, 6):
    box("dash", (0, y, 0.003), (0.12, 2.6, 0.006), paint)
# sidewalk paving seams for scale cues
for y in range(-60, 60, 2):
    for xs in (-1, 1):
        box("seam", (xs * 5.6, y, 0.121), (3.8, 0.02, 0.002), mat("seamc", (0.42, 0.41, 0.39), 0.9))
# ground plane for the wider city
base = box("cityground", (0, 0, -0.12), (3000, 3000, 0.1), mat("cityg", (0.30, 0.30, 0.29), 0.9))

# ---------------- buildings (near facades + far city grid) ----------------
def facade_mat(name, base_col, glass_col):
    if name in MATS: return MATS[name]
    m = bpy.data.materials.new(name); m.use_nodes = True; n = m.node_tree.nodes; l = m.node_tree.links
    p = n["Principled BSDF"]
    br = n.new("ShaderNodeTexBrick"); br.inputs["Scale"].default_value = 1.0
    br.inputs["Mortar Size"].default_value = 0.12; br.offset = 0.0; br.squash = 1.0
    tc = n.new("ShaderNodeTexCoord"); mp = n.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (0.32, 0.32, 0.30)
    l.new(tc.outputs["Object"], mp.inputs[0]); l.new(mp.outputs[0], br.inputs["Vector"])
    br.inputs["Color1"].default_value = (*glass_col, 1); br.inputs["Color2"].default_value = (*glass_col, 1)
    br.inputs["Mortar"].default_value = (*base_col, 1)
    l.new(br.outputs["Color"], p.inputs["Base Color"])
    rr = n.new("ShaderNodeMapRange"); rr.inputs[3].default_value = 0.15; rr.inputs[4].default_value = 0.7
    l.new(br.outputs["Fac"], rr.inputs[0]); l.new(rr.outputs[0], p.inputs["Roughness"])
    MATS[name] = m; return m
FAC = [facade_mat(f"fac{i}", c, g) for i, (c, g) in enumerate([
    ((0.62, 0.58, 0.52), (0.10, 0.14, 0.18)), ((0.45, 0.30, 0.22), (0.12, 0.15, 0.2)),
    ((0.75, 0.74, 0.72), (0.15, 0.2, 0.26)), ((0.35, 0.36, 0.38), (0.08, 0.11, 0.15))])]
roofm = mat("roof", (0.25, 0.25, 0.25), 0.9)
for xs in (-1, 1):
    y = -120
    while y < 160:
        wdt = rnd.uniform(12, 24); h = rnd.uniform(12, 45)
        b = box("bld", (xs * (8.3 + 9), y + wdt / 2, h / 2), (18, wdt - 0.6, h), rnd.choice(FAC))
        y += wdt
# far city grid (blocks of 80 m with streets)
for gx in range(-6, 7):
    for gy in range(-6, 8):
        if gx in (0,) : continue
        cx, cy = gx * 90, gy * 90
        for k in range(rnd.randint(2, 4)):
            sx = rnd.uniform(18, 38); sy = rnd.uniform(18, 38); h = rnd.uniform(10, 90)
            ox = rnd.uniform(-25, 25); oy = rnd.uniform(-25, 25)
            box("cb", (cx + ox, cy + oy, h / 2), (sx, sy, h), rnd.choice(FAC))
        if rnd.random() < 0.25:   # occasional park
            box("park", (cx, cy, 0.0), (70, 70, 0.05), grass)

# ---------------- trees along the verge ----------------
bark = mat("bark", (0.18, 0.12, 0.08), 0.9)
leafs = [mat(f"leaf{i}", c, 0.8) for i, c in enumerate([(0.08, 0.2, 0.05), (0.12, 0.26, 0.06), (0.1, 0.18, 0.07)])]
for xs in (-1, 1):
    for y in range(-80, 120, 9):
        yy = y + rnd.uniform(-1, 1)
        cyl((xs * 7.9, yy, 1.4), 0.12, 2.8, bark)
        for j in range(3):
            sph((xs * 7.9 + rnd.uniform(-0.5, 0.5), yy + rnd.uniform(-0.5, 0.5), 3.4 + rnd.uniform(-0.3, 0.6)),
                rnd.uniform(1.0, 1.5), rnd.choice(leafs), scale=(1, 1, 0.85))

# ---------------- 2D illustrated people & cyclists (sprite cut-outs in the 3D street) ----------------
SPR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sprites")
IMG = {}
def img(name):
    if name not in IMG:
        IMG[name] = bpy.data.images.load(os.path.join(SPR, name + ".png")); IMG[name].alpha_mode = "STRAIGHT"
    return IMG[name]
def sprite_card(height):
    bpy.ops.mesh.primitive_plane_add(size=1); o = bpy.context.object
    for v in o.data.vertices:                      # stand it up: plane in XZ, bottom at z=0, facing -Y
        x, y = v.co.x, v.co.y; v.co.x = x * height * 0.5; v.co.y = 0.0; v.co.z = (y + 0.5) * height
    m = bpy.data.materials.new("spr"); m.use_nodes = True; nt = m.node_tree; p = nt.nodes["Principled BSDF"]
    tx = nt.nodes.new("ShaderNodeTexImage"); tx.interpolation = "Smart"
    nt.links.new(tx.outputs["Color"], p.inputs["Base Color"]); nt.links.new(tx.outputs["Alpha"], p.inputs["Alpha"])
    p.inputs["Roughness"].default_value = 1.0
    # keep the illustration's flat colours readable: a little self-illumination
    nt.links.new(tx.outputs["Color"], p.inputs["Emission Color"]); p.inputs["Emission Strength"].default_value = 0.25
    o.data.materials.append(m); o["tex"] = tx.name
    return o, tx
walkers = []
def person(x, y, heading, speed, phase, k):
    o, tx = sprite_card(1.78 * rnd.uniform(0.93, 1.06))
    walkers.append(dict(root=o, tx=tx, x=x, y=y, h=heading, v=speed, ph=phase, k=k))
HERO_X, HERO_Y = 5.2, 0.0
person(HERO_X, HERO_Y, 0.0, 1.35, 0.0, 0)
for i in range(46):
    side = rnd.choice((-1, 1)); lane = rnd.uniform(4.1, 7.1)
    y = rnd.uniform(-40, 60)
    if abs(side * lane - HERO_X) < 0.8 and abs(y - HERO_Y) < 3: continue
    d = rnd.choice((0.0, math.pi))
    person(side * lane, y, d, rnd.uniform(1.1, 1.6), rnd.uniform(0, 6.28), rnd.randrange(10))
riders = []
for i, (x, y, h, v) in enumerate([(2.9, -12, 0.0, 5.0), (-2.9, 18, math.pi, 4.6), (2.9, 6, 0.0, 4.2), (-2.9, -25, math.pi, 5.3), (2.9, 30, 0.0, 4.8)]):
    o, tx = sprite_card(1.75)
    riders.append(dict(root=o, tx=tx, x=x, y=y, h=h, v=v, k=i % 4))

# ---------------- cars ----------------
cars = []
tire = mat("tire", (0.02, 0.02, 0.02), 0.7)
for (x, y, h, v, c) in [(1.2, -30, 0.0, 9.0, (0.7, 0.05, 0.05)), (-1.2, 25, math.pi, 8.0, (0.85, 0.85, 0.88)), (1.2, 22, 0.0, 8.5, (0.05, 0.1, 0.25))]:
    root = empty((x, y, 0.0)); root.rotation_euler = (0, 0, h)
    body = mat(f"car{len(cars)}", c, 0.25, 0.6)
    box("cb", (0, 0, 0.55), (1.8, 4.3, 0.7), body, parent=root)
    box("cab", (0, -0.2, 1.1), (1.6, 2.2, 0.55), mat("glass", (0.03, 0.04, 0.05), 0.05), parent=root)
    for wx in (-0.85, 0.85):
        for wy in (-1.35, 1.35):
            cyl((wx, wy, 0.32), 0.32, 0.22, tire, rot=(0, math.radians(90), 0), parent=root)
    cars.append(dict(root=root, x=x, y=y, h=h, v=v))

# ---------------- camera: miniature close-up -> straight up over the city ----------------
bpy.ops.object.camera_add(); cam = bpy.context.object; sc.camera = cam
cam.data.sensor_width = 36; cam.data.clip_end = 5000; cam.data.dof.use_dof = True

def ease(x):
    x = min(1, max(0, x)); return x * x * x * (x * (6 * x - 15) + 10)

def update(f):
    t = (f - 1) / FPS
    camxy = cam.location.copy()
    for p in walkers:
        dy = p["v"] * t
        dirv = Vector((math.sin(-p["h"]), math.cos(p["h"]), 0))
        px, py = p["x"] + dirv.x * dy, p["y"] + dirv.y * dy
        p["root"].location = (px, py, 0.12)
        to_cam = Vector((camxy.x - px, camxy.y - py, 0))
        p["root"].rotation_euler = (0, 0, math.atan2(to_cam.x, -to_cam.y))
        view = "back" if dirv.dot(-to_cam) > 0 else "front"
        fi = int((dy / 1.4 + p["ph"] / 6.283) * 12) % 12
        p["tx"].image = img(f"p{p['k']}_{view}_{fi:02d}")
    for r in riders:
        dirv = Vector((math.sin(-r["h"]), math.cos(r["h"]), 0)); d = r["v"] * t
        px, py = r["x"] + dirv.x * d, r["y"] + dirv.y * d
        r["root"].location = (px, py, 0.0)
        to_cam = Vector((camxy.x - px, camxy.y - py, 0))
        r["root"].rotation_euler = (0, 0, math.atan2(to_cam.x, -to_cam.y))
        fi = int(d / 2.1 * 12) % 12
        r["tx"].image = img(f"c{r['k']}_{fi:02d}")
    for c in cars:
        dirv = Vector((math.sin(-c["h"]), math.cos(c["h"]), 0)); d = c["v"] * t
        c["root"].location = (c["x"] + dirv.x * d, c["y"] + dirv.y * d, 0)
    # camera: hero position now
    hero = walkers[0]["root"].location
    u = ease((f - 1) / (NF - 1))
    h0, h1 = 3.4, 420.0
    hgt = h0 * (h1 / h0) ** u
    tgt = Vector((hero.x, hero.y + 0.4, 1.0 * (1 - u)))
    # start oblique behind-side of the hero, end straight overhead
    back = Vector((1.6, -2.6, 0)) * (1 - u) ** 2
    loc = Vector((tgt.x + back.x, tgt.y + back.y, hgt))
    cam.location = loc
    up = Vector((0, 1, 0))
    cam.rotation_euler = (tgt - loc).to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = 40 - 12 * u
    cam.data.dof.focus_distance = (tgt - loc).length
    cam.data.dof.aperture_fstop = 1.4 + 30 * u       # strong miniature blur at the start

os.makedirs(a.out, exist_ok=True)
frames = [a.still] if a.still else range(a.first, NF + 1, a.step)
for f in frames:
    sc.frame_set(f); update(f); update(f)
    sc.render.filepath = os.path.join(a.out, f"st_{f:04d}.png")
    bpy.ops.render.render(write_still=True)
    print("done", f, flush=True)
