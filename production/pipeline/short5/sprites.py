"""Draw 2D illustrated characters (walk / pedal cycles) as transparent PNG sprite frames.
Flat colours, soft side shading, dark outline. Front and back views.
usage: python sprites.py out_dir
"""
import math, os, sys, random
from PIL import Image, ImageDraw, ImageFilter

OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
SS = 4                                  # supersampling
W0, H0 = 300, 600                       # final sprite size (person ~ 1.8 m tall)
W, H = W0 * SS, H0 * SS
NF = 12                                 # frames per cycle

SKIN = [(236, 192, 160), (198, 140, 104), (141, 94, 64), (94, 60, 40), (225, 175, 140)]
HAIR = [(30, 22, 18), (60, 40, 25), (120, 80, 40), (20, 20, 22), (160, 140, 120)]
SHIRT = [(196, 52, 46), (40, 90, 170), (238, 200, 70), (46, 130, 90), (235, 235, 230), (30, 30, 36), (220, 120, 40), (120, 60, 150), (90, 160, 200)]
PANTS = [(36, 44, 70), (50, 50, 54), (120, 104, 80), (20, 20, 24), (70, 90, 120)]
SHOES = [(25, 25, 28), (240, 240, 240), (110, 60, 35)]

def shade(c, k): return tuple(max(0, min(255, int(v * k))) for v in c)
def P(x, y): return (x * W, y * H)

def limb(d, a, b, w, col, outline):
    """thick rounded segment a->b (normalised coords)"""
    ax, ay = P(*a); bx, by = P(*b); ww = w * W
    d.line([(ax, ay), (bx, by)], fill=outline, width=int(ww + 2.4 * SS))
    for (x, y) in ((ax, ay), (bx, by)):
        r = (ww + 2.4 * SS) / 2; d.ellipse([x - r, y - r, x + r, y + r], fill=outline)
    d.line([(ax, ay), (bx, by)], fill=col, width=int(ww))
    for (x, y) in ((ax, ay), (bx, by)):
        r = ww / 2; d.ellipse([x - r, y - r, x + r, y + r], fill=col)

def blob(d, box, col, outline, rad=0.3):
    x0, y0 = P(box[0], box[1]); x1, y1 = P(box[2], box[3]); o = 1.2 * SS
    d.rounded_rectangle([x0 - o, y0 - o, x1 + o, y1 + o], radius=int((x1 - x0) * rad + o), fill=outline)
    d.rounded_rectangle([x0, y0, x1, y1], radius=int((x1 - x0) * rad), fill=col)

def person_frame(pal, view, f, gender=0):
    skin, hair, shirt, pants, shoe = pal
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    OL = (28, 26, 30, 255)
    ph = 2 * math.pi * f / NF
    bob = 0.008 * abs(math.sin(ph))
    cx = 0.5; top = 0.03 + bob
    hip_y = top + 0.455; sh_y = top + 0.175
    # legs: back view -> the forward leg's foot rises in the image, the back leg's heel lifts
    for side, sgn in ((-1, 1), (1, -1)):
        s = math.sin(ph) * sgn
        foot_y = 0.975 - 0.05 * max(0, s) - 0.018 * max(0, -s)
        knee_y = hip_y + (foot_y - hip_y) * 0.5 - 0.01 * abs(s)
        hx = cx + side * 0.055; fx = cx + side * (0.06 + 0.01 * s)
        kx = (hx + fx) / 2 + side * 0.004
        col = shade(pants, 0.86 if side < 0 else 1.0)
        limb(d, (hx, hip_y), (kx, knee_y), 0.10, col, OL)
        limb(d, (kx, knee_y), (fx, foot_y - 0.02), 0.088, col, OL)
        # shoe
        sx, sy = P(fx, foot_y - 0.01); rw, rh = 0.05 * W, 0.022 * H
        if view == "back":
            d.ellipse([sx - rw - SS, sy - rh - SS, sx + rw + SS, sy + rh + SS], fill=OL); d.ellipse([sx - rw, sy - rh, sx + rw, sy + rh], fill=shoe + (255,))
        else:
            d.ellipse([sx - rw - SS, sy - rh * 0.9 - SS, sx + rw + SS, sy + rh * 1.2 + SS], fill=OL); d.ellipse([sx - rw, sy - rh * 0.9, sx + rw, sy + rh * 1.2], fill=shoe + (255,))
    # arms (behind torso in back view only partially): swing => vertical foreshortening
    arm_parts = []
    for side, sgn in ((-1, -1), (1, 1)):
        s = math.sin(ph) * sgn
        shx = cx + side * 0.145; hand_y = sh_y + 0.28 - 0.05 * abs(s); hand_x = cx + side * (0.175 + 0.015 * abs(s))
        el_y = sh_y + 0.14; el_x = cx + side * 0.17
        arm_parts.append((side, shx, el_x, el_y, hand_x, hand_y, s))
    # torso
    blob(d, (cx - 0.16, sh_y - 0.02, cx + 0.16, hip_y + 0.02), shirt + (255,), OL, 0.30)
    # side shading (sun from the left => right side darker)
    x0, y0 = P(cx + 0.035, sh_y - 0.005); x1, y1 = P(cx + 0.148, hip_y + 0.018)
    d.rounded_rectangle([x0, y0, x1, y1], radius=int((x1 - x0) * 0.45), fill=shade(shirt, 0.78) + (255,))
    # belt line
    d.line([P(cx - 0.145, hip_y - 0.005), P(cx + 0.145, hip_y - 0.005)], fill=shade(pants, 0.7) + (255,), width=int(0.012 * H))
    for side, shx, el_x, el_y, hand_x, hand_y, s in arm_parts:
        col = shade(shirt, 0.82 if side > 0 else 0.95)
        limb(d, (shx, sh_y + 0.02), (el_x, el_y), 0.08, col, OL)
        limb(d, (el_x, el_y), (hand_x, hand_y - 0.02), 0.066, skin, OL)
        hx_, hy_ = P(hand_x, hand_y - 0.01); r = 0.032 * W
        d.ellipse([hx_ - r - SS, hy_ - r - SS, hx_ + r + SS, hy_ + r + SS], fill=OL); d.ellipse([hx_ - r, hy_ - r, hx_ + r, hy_ + r], fill=skin + (255,))
    # neck + head
    limb(d, (cx, sh_y - 0.03), (cx, sh_y + 0.0), 0.06, shade(skin, 0.85), OL)
    hx, hy = P(cx, top + 0.088); rw, rh = 0.088 * W, 0.058 * H
    d.ellipse([hx - rw - 1.5 * SS, hy - rh - 1.5 * SS, hx + rw + 1.5 * SS, hy + rh + 1.5 * SS], fill=OL)
    if view == "back":
        d.ellipse([hx - rw, hy - rh, hx + rw, hy + rh], fill=hair + (255,))
        # ears
        for sd in (-1, 1):
            ex = hx + sd * rw; d.ellipse([ex - 0.012 * W, hy - 0.012 * H, ex + 0.012 * W, hy + 0.016 * H], fill=skin + (255,), outline=OL)
    else:
        d.ellipse([hx - rw, hy - rh, hx + rw, hy + rh], fill=skin + (255,))
        d.chord([hx - rw, hy - rh, hx + rw, hy + rh * 0.4], 180, 360, fill=hair + (255,))
        # simple eyes (two small dots) — illustrated, not realistic
        for sd in (-1, 1):
            ex, ey = hx + sd * rw * 0.38, hy + rh * 0.12; r = 0.007 * W
            d.ellipse([ex - r, ey - r, ex + r, ey + r], fill=(30, 25, 25, 255))
    if gender == 1 and view == "back":   # longer hair
        d.rounded_rectangle([hx - rw * 0.95, hy, hx + rw * 0.95, hy + rh * 1.6], radius=int(rw * 0.5), fill=hair + (255,), outline=OL, width=int(1.5 * SS))
    return im.resize((W0, H0), Image.LANCZOS)

def cyclist_frame(pal, f):
    skin, hair, shirt, pants, shoe = pal
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    OL = (28, 26, 30, 255); ph = 2 * math.pi * f / NF; cx = 0.5
    # rear wheel (seen from behind: thin tall ellipse) + frame
    wx, wy = P(cx, 0.80); rw, rh = 0.03 * W, 0.17 * H
    d.ellipse([wx - rw - 2 * SS, wy - rh - 2 * SS, wx + rw + 2 * SS, wy + rh + 2 * SS], fill=OL)
    d.ellipse([wx - rw, wy - rh, wx + rw, wy + rh], fill=(55, 55, 60, 255))
    limb(d, (cx, 0.62), (cx, 0.47), 0.03, (170, 30, 30), OL)          # seat post
    limb(d, (cx - 0.2, 0.33), (cx + 0.2, 0.33), 0.025, (60, 60, 64), OL)  # handlebar
    # legs pedalling
    for side, sgn in ((-1, 1), (1, -1)):
        s = math.sin(ph) * sgn
        hip = (cx + side * 0.06, 0.47); knee = (cx + side * 0.10, 0.58 - 0.07 * s); foot = (cx + side * 0.08, 0.76 - 0.08 * s)
        col = shade(pants, 0.86 if side < 0 else 1.0)
        limb(d, hip, knee, 0.08, col, OL); limb(d, knee, foot, 0.07, col, OL)
        fx, fy = P(*foot); r = 0.04 * W; d.ellipse([fx - r, fy - r * 0.6, fx + r, fy + r * 0.6], fill=shoe + (255,), outline=OL)
    # torso leaning forward (shorter from behind)
    blob(d, (cx - 0.15, 0.25, cx + 0.15, 0.49), shirt + (255,), OL, 0.32)
    for side in (-1, 1):
        limb(d, (cx + side * 0.13, 0.28), (cx + side * 0.19, 0.335), 0.065, shade(shirt, 0.9), OL)
    hx, hy = P(cx, 0.2); rw, rh = 0.075 * W, 0.06 * H
    d.ellipse([hx - rw - 1.5 * SS, hy - rh - 1.5 * SS, hx + rw + 1.5 * SS, hy + rh + 1.5 * SS], fill=OL)
    d.ellipse([hx - rw, hy - rh, hx + rw, hy + rh], fill=(240, 240, 240, 255))   # helmet
    d.line([P(cx - 0.05, 0.17), P(cx + 0.05, 0.17)], fill=(40, 40, 44, 255), width=int(0.01 * H))
    return im.resize((W0, H0), Image.LANCZOS)

rnd = random.Random(4)
NP = 10
for k in range(NP):
    pal = (rnd.choice(SKIN), rnd.choice(HAIR), SHIRT[k % len(SHIRT)], rnd.choice(PANTS), rnd.choice(SHOES))
    g = k % 2
    for view in ("back", "front"):
        for f in range(NF):
            person_frame(pal, view, f, g).save(os.path.join(OUT, f"p{k}_{view}_{f:02d}.png"))
for k in range(4):
    pal = (rnd.choice(SKIN), rnd.choice(HAIR), rnd.choice(SHIRT), rnd.choice(PANTS), rnd.choice(SHOES))
    for f in range(NF):
        cyclist_frame(pal, f).save(os.path.join(OUT, f"c{k}_{f:02d}.png"))
print("sprites done")
