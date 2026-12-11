"""Short 5 v2: real imagery + Blender renders + voice.
usage: python build2.py timing.json voice.wav out.mp4
"""
import json, os, re, subprocess, sys, math, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "src"); FR = os.path.join(HERE, "frames2"); TMP = os.path.join(HERE, "tmp2")
os.makedirs(TMP, exist_ok=True)
cfg = json.load(open(sys.argv[1])); VOICE = sys.argv[2]; OUT = sys.argv[3]
W, H, FPS = 1080, 1920, 30
FONT = os.path.join(HERE, "fonts", "Montserrat-ExtraBold.ttf")
L = cfg["lines"]; l1, l2, l3, l4, l5 = L
TOTAL = round(l5["end"] + cfg.get("tail", 0.6), 3)

def run(cmd, inp=None):
    r = subprocess.run(cmd, capture_output=True, input=inp)
    if r.returncode:
        print(" ".join(map(str, cmd))); print(r.stderr.decode()[-3000:]); sys.exit(1)
    return r

ENC = ["-c:v", "libx264", "-crf", "14", "-preset", "medium", "-pix_fmt", "yuv420p", "-an"]

# ---------------- timeline (seconds) ----------------
T = cfg["cuts"]
segs = [("open", 0.0, T["ns"]), ("ns", T["ns"], T["sun"]), ("sun", T["sun"], T["nyc"]),
        ("nyc", T["nyc"], T["scale"]), ("scale", T["scale"], T["street"]), ("street", T["street"], T["dive"]),
        ("dive", T["dive"], TOTAL)]
FR = os.path.join(HERE, "frames2")

def ease(x):  # smooth in-out
    x = min(1, max(0, x)); return x * x * (3 - 2 * x)
def ease_in(x):
    x = min(1, max(0, x)); return x * x * x
def ease_out(x):
    x = min(1, max(0, x)); return 1 - (1 - x) ** 3

class Still:
    def __init__(self, path, rot=None):
        im = Image.open(path).convert("RGB")
        if rot: im = im.transpose(rot)
        self.im = im
    def __call__(self, i): return self.im

class Video:
    """Sequential frame reader (RGB) from a video file starting at ss seconds."""
    def __init__(self, path, ss=0.0, speed=1.0):
        pr = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                             "-of", "csv=p=0", path], capture_output=True, text=True).stdout.strip().split(",")
        self.w, self.h = int(pr[0]), int(pr[1])
        vf = f"setpts=PTS/{speed},fps={FPS}"
        self.p = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", str(ss), "-i", path, "-vf", vf, "-f", "rawvideo",
                                   "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
        self.last = None; self.idx = -1
    def __call__(self, i):
        while self.idx < i:
            buf = self.p.stdout.read(self.w * self.h * 3)
            if len(buf) < self.w * self.h * 3: break
            self.last = Image.frombytes("RGB", (self.w, self.h), buf); self.idx += 1
        return self.last

def kb_frames(src, n, a, b, curve=ease, bg="blur", overlay=None, t0=0.0):
    """Ken-Burns move over a still or video source; yields W x H PIL frames."""
    first = src(0); iw, ih = first.size
    if bg == "blur":
        scf = max(W / iw, H / ih); bgi = first.resize((int(iw * scf) + 1, int(ih * scf) + 1), Image.LANCZOS)
        bgi = bgi.crop(((bgi.size[0] - W) // 2, (bgi.size[1] - H) // 2, (bgi.size[0] - W) // 2 + W, (bgi.size[1] - H) // 2 + H))
        bgi = bgi.filter(ImageFilter.GaussianBlur(40)).point(lambda v: int(v * 0.35))
    else:
        bgi = Image.new("RGB", (W, H), (0, 0, 0))
    mipcache = {}
    for i in range(n):
        img = src(i)
        if id(img) not in mipcache:
            mips = [img]
            while mips[-1].size[0] > 1200:
                m = mips[-1]; mips.append(m.resize((m.size[0] // 2, m.size[1] // 2), Image.BILINEAR))
            mipcache = {id(img): mips}
        mips = mipcache[id(img)]
        t = curve(i / max(1, n - 1))
        cw = a[2] * (b[2] / a[2]) ** t
        cx = a[0] + (b[0] - a[0]) * t; cy = a[1] + (b[1] - a[1]) * t
        s = W / cw; lvl = 0
        while lvl + 1 < len(mips) and s * (2 ** (lvl + 1)) <= 1.0: lvl += 1
        m = mips[lvl]; f = 2 ** lvl; sm = s * f
        data = (1 / sm, 0, cx / f - W / 2 / sm, 0, 1 / sm, cy / f - H / 2 / sm)
        fr = m.transform((W, H), Image.AFFINE, data, resample=Image.BICUBIC)
        x0 = W / 2 - cx * s; y0 = H / 2 - cy * s; x1 = x0 + iw * s; y1 = y0 + ih * s
        if x0 > 0.5 or y0 > 0.5 or x1 < W - 0.5 or y1 < H - 0.5:
            canvas = bgi.copy(); mask = Image.new("L", (W, H), 0)
            ImageDraw.Draw(mask).rectangle([max(0, x0), max(0, y0), min(W, x1) - 1, min(H, y1) - 1], fill=255)
            canvas.paste(fr, (0, 0), mask); fr = canvas
        if overlay: fr = overlay(fr, t0 + i / FPS, s, cx, cy)
        yield fr

def png_frames(pattern_dir, prefix, idxs):
    for k in idxs:
        im = Image.open(os.path.join(pattern_dir, f"{prefix}_{k:04d}.png")).convert("RGB")
        yield im.resize((W, H), Image.LANCZOS)

def zoom_blur(im, amount):
    """Radial-ish zoom blur: average of slightly scaled copies."""
    if amount <= 0.002: return im
    acc = np.asarray(im, dtype=np.float32); n = 6
    for j in range(1, n):
        sc_ = 1 + amount * j / n
        big = im.resize((int(W * sc_), int(H * sc_)), Image.BILINEAR)
        ox = (big.size[0] - W) // 2; oy = (big.size[1] - H) // 2
        acc += np.asarray(big.crop((ox, oy, ox + W, oy + H)), dtype=np.float32)
    return Image.fromarray((acc / n).clip(0, 255).astype(np.uint8))

def write_seq(out, clips, total_n, fades=()):
    """clips: list of (generator, n_frames). fades: list of overlap frame counts between consecutive clips
    (crossfade with zoom blur). Writes exactly total_n frames."""
    p = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                          "-r", str(FPS), "-i", "-"] + ENC + [out], stdin=subprocess.PIPE)
    written = 0; pending = []
    for ci, (gen, n) in enumerate(clips):
        frames = list(gen)[:n]
        if pending:
            ov = len(pending)
            for j in range(ov):
                al = (j + 1) / (ov + 1)
                blur = 0.12 * math.sin(math.pi * al)
                mixed = Image.blend(zoom_blur(pending[j], blur), zoom_blur(frames[j], blur), al)
                p.stdin.write(mixed.tobytes()); written += 1
            frames = frames[ov:]
        fo = fades[ci] if ci < len(fades) else 0
        body, pending = (frames[:-fo], frames[-fo:]) if fo else (frames, [])
        for fr in body:
            if written < total_n: p.stdin.write(fr.tobytes()); written += 1
    for fr in pending:
        if written < total_n: p.stdin.write(fr.tobytes()); written += 1
    last = fr
    while written < total_n: p.stdin.write(last.tobytes()); written += 1
    p.stdin.close(); p.wait()

# ---------------- build segments ----------------
parts = []
ONLY = os.environ.get("ONLY")
EARTH = os.path.join(SRC, "earth_spin.mp4")
NYC_E = (1910, 370); EC = (1976, 1080)      # New York and globe centre in the 4K NASA frame (t = 0)
for name, a, b in segs:
    d = round(b - a, 3); o = os.path.join(TMP, f"{name}.mp4"); parts.append(o)
    if ONLY and name not in ONLY.split(","): continue
    N = int(round(d * FPS))
    if name == "open":
        # camera rushes in from far away (107 full-rate frames), stretched to the segment
        vf = (f"scale={W}:{H}:flags=lanczos,unsharp=5:5:0.5,setpts={d/(107/30):.4f}*PTS,fps={FPS},setsar=1")
        run(["ffmpeg", "-y", "-v", "error", "-framerate", "30", "-pattern_type", "glob",
             "-i", os.path.join(HERE, "frames_rush", "rush_*.png"), "-vf", vf, "-t", str(d)] + ENC + [o])
    elif name == "ns":
        # Blender neutron-star shot + soft bloom so the stars glow like a long exposure
        vf = (f"scale={W}:{H}:flags=lanczos,format=gbrp,split[a][b];"
              f"[b]curves=all='0/0 0.45/0 1/1',gblur=sigma=28[g];[a][g]blend=all_mode=screen,"
              f"format=yuv420p,fps={FPS},setsar=1")
        run(["ffmpeg", "-y", "-v", "error", "-framerate", "30", "-pattern_type", "glob",
             "-i", os.path.join(HERE, "frames_ns", "ns_*.png"), "-filter_complex", vf, "-t", str(d)] + ENC + [o])
    elif name == "scale":
        off = 1.8 - (cfg["land"] - a)
        tl = cfg["land"] - a   # landing time inside the segment -> screen shake
        shake = (f"crop=iw*0.94:ih*0.94:"
                 f"x='(iw-ow)/2+if(between(t,{tl:.3f},{tl+0.7:.3f}),iw*0.025*sin(95*(t-{tl:.3f}))*exp(-(t-{tl:.3f})*6),0)':"
                 f"y='(ih-oh)/2+if(between(t,{tl:.3f},{tl+0.7:.3f}),ih*0.022*sin(120*(t-{tl:.3f})+1)*exp(-(t-{tl:.3f})*6),0)'")
        vf = (f"scale={W}:{H}:flags=lanczos,unsharp=5:5:0.5,trim=start={max(0, off):.3f},setpts=PTS-STARTPTS,"
              f"tpad=stop_mode=clone:stop_duration=3,{shake},scale={W}:{H}:flags=lanczos,fps={FPS},setsar=1")
        run(["ffmpeg", "-y", "-v", "error", "-framerate", "30", "-pattern_type", "glob",
             "-i", os.path.join(FR, "scale_*.png"), "-vf", vf, "-t", str(d)] + ENC + [o])
    elif name == "sun":
        vf = (f"crop=ih*9/16:ih:(iw-ih*9/16)*0.45:0,scale={W}:{H}:flags=lanczos,"
              f"zoompan=z='1.0+0.0012*on':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s={W}x{H}:fps={FPS},setsar=1")
        run(["ffmpeg", "-y", "-v", "error", "-ss", "13.2", "-i", os.path.join(SRC, "GSFC_20140404_SDO_m11517_Flare.mp4"),
             "-vf", vf, "-t", str(d)] + ENC + [o])
    elif name == "nyc":
        PXKM = 205.0; LINE = 20 * PXKM; LX = 2832 - 1560; CY = 2128
        fnt = ImageFont.truetype(FONT, 64)
        t_grow0 = cfg["km_line"] - a; t_grow1 = t_grow0 + 1.2
        def ov(fr, t, s, cx, cy):
            g = ease((t - t_grow0) / (t_grow1 - t_grow0))
            if g <= 0: return fr
            d_ = ImageDraw.Draw(fr)
            xx = W / 2 + (LX - cx) * s; yc = H / 2 + (CY - cy) * s; half = LINE / 2 * s * g
            col = (255, 225, 0)
            d_.line([(xx, yc - half), (xx, yc + half)], fill=col, width=7)
            for ye in (yc - half, yc + half):
                d_.line([(xx - 24, ye), (xx + 24, ye)], fill=col, width=7)
            if g > 0.55:
                d_.text((xx + 36, yc - 300), "20 KM", font=fnt, fill=col, stroke_width=5, stroke_fill=(0, 0, 0))
            return fr
        z1 = cfg["nyc_zoom_end"] - a; n1 = int(round(z1 * FPS))
        img = Still(os.path.join(SRC, "nyc_rot.jpg"))
        A = (2832 - 1430, 1702, 1000); B = (1416, 2128, 2394)
        write_seq(o, [(kb_frames(img, n1, A, B, overlay=ov), n1),
                      (kb_frames(img, N - n1, B, (1416, 2128, 2300), overlay=ov, t0=z1), N - n1)], N)
    elif name == "street":
        # ⑤ walker on the sidewalk -> camera rockets up -> real ISS photo -> NASA spinning Earth
        n_st = 48; n_ph = 20; n_e = N - n_st - n_ph + 16      # +16 = frames shared by the two crossfades
        st = png_frames(os.path.join(HERE, "frames_st"), "st", range(1, 49))
        ph = kb_frames(Still(os.path.join(SRC, "nyc_rot.jpg")), n_ph, (1416, 2128, 700), (1416, 2128, 2394), curve=ease_in)
        ev = Video(EARTH, ss=0.0)
        er = kb_frames(ev, n_e, (NYC_E[0], NYC_E[1] + 40, 420), (EC[0], EC[1], 2300), curve=ease_out, bg="black")
        write_seq(o, [(st, n_st), (ph, n_ph), (er, n_e)], N, fades=(8, 8))
    elif name == "dive":
        # ⑥ dive back into the Earth -> lands on the sugar cube from the opening
        n_e = int(round(1.15 * FPS)); n_c = N - n_e + 6
        ev = Video(EARTH, ss=1.9)
        er = kb_frames(ev, n_e, (EC[0], EC[1], 2300), (NYC_E[0] + 30, NYC_E[1] + 40, 260), curve=ease_in, bg="black")
        # rush frames played ~1.75x so the cube shot ends on the macro, matching the opening
        idxs = [min(107, 1 + int(round(j * 106 / (n_c - 1)))) for j in range(n_c)]
        cube = png_frames(os.path.join(HERE, "frames_rush"), "rush", idxs)
        write_seq(o, [(er, n_e), (cube, n_c)], N, fades=(6,))
    print("seg", name, d, flush=True)

if ONLY: sys.exit(0)
lst = os.path.join(TMP, "list.txt"); open(lst, "w").write("".join(f"file '{p}'\n" for p in parts))
cat = os.path.join(TMP, "cat.mp4")
run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", cat])

# ---------------- captions ----------------
def syl(w):
    w = re.sub(r"[^a-z0-9]", "", w.lower())
    if w.isdigit(): return 2 * len(w)
    return max(1, len(re.findall(r"[aeiouy]+", w)) - (1 if w.endswith("e") and len(w) > 3 else 0))

# micro-pauses in the voice for snapping chunk boundaries
r = subprocess.run(["ffmpeg", "-i", VOICE, "-af", "silencedetect=noise=-32dB:d=0.07", "-f", "null", "-"],
                   capture_output=True, text=True)
pauses = [(float(a), float(b)) for a, b in zip(re.findall(r"silence_start: ([\d.]+)", r.stderr),
                                                re.findall(r"silence_end: ([\d.]+)", r.stderr))]
def snap(t, lo, hi):
    best = t
    for a, b in pauses:
        mid = (a + b) / 2
        if lo + 0.15 < mid < hi - 0.15 and abs(mid - t) < 0.3 and abs(mid - t) < abs(best - t) + 1e-9:
            best = mid
    return best

def ts(x):
    x = max(0, x); return f"{int(x//3600)}:{int(x%3600//60):02d}:{x%60:05.2f}"

CAPL = []
for ln in L:
    if "text_a" in ln:
        ta = ln["text_a"]; tb = ln["text"][len(ta):].strip()
        CAPL += [{"text": ta, "start": ln["start"], "end": ln["a_end"]}, {"text": tb, "start": ln["b_start"], "end": ln["end"]}]
    else:
        CAPL.append(ln)
KEY = {"mountain", "neutron", "dead", "sun", "20", "billion", "every", "one"}
ev = []
for ln in CAPL:
    words = ln["text"].split()
    chunks, cur = [], []
    for wd in words:
        cur.append(wd)
        if len(cur) == 3 or wd.endswith((",", ".", "—", "…")):
            chunks.append(cur); cur = []
    if cur: chunks.append(cur)
    # no orphans: merge single-word chunks into a neighbour
    i = 0
    while i < len(chunks):
        if len(chunks) > 1 and len(chunks[i]) == 1 and chunks[i][0] != "—":
            if i > 0: chunks[i - 1] += chunks.pop(i); continue
            else: chunks[1] = chunks[0] + chunks[1]; chunks.pop(0); continue
        i += 1
    chunks = [[w for w in c if w != "—"] for c in chunks]
    wts = [sum(syl(w) for w in c) + 0.6 for c in chunks]
    t0 = ln["start"]; span = ln["end"] - ln["start"]; acc = 0; bounds = [t0]
    for w_ in wts[:-1]:
        acc += w_; bounds.append(snap(t0 + span * acc / sum(wts), ln["start"], ln["end"]))
    bounds.append(ln["end"])
    for c, s0, s1 in zip(chunks, bounds[:-1], bounds[1:]):
        txt = " ".join("{\\c&H00E1FF&}" + w.upper() + "{\\c&HFFFFFF&}" if w.strip(",.…").lower() in KEY else w.upper() for w in c)
        ev.append((s0, s1, txt))
# extend each caption to the next one (no flicker gaps under 0.5 s)
for i in range(len(ev) - 1):
    if ev[i + 1][0] - ev[i][1] < 0.5: ev[i] = (ev[i][0], ev[i + 1][0], ev[i][2])

ass = ["[Script Info]", "ScriptType: v4.00+", f"PlayResX: {W}", f"PlayResY: {H}", "WrapStyle: 2", "",
       "[V4+ Styles]",
       "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
       "Style: Cap,Montserrat ExtraBold,80,&H00FFFFFF,&H00FFFFFF,&H00000000,&H78000000,-1,0,0,0,100,100,1,0,1,5,2,2,90,90,520,1",
       "Style: Tag,Montserrat ExtraBold,34,&H00FFFFFF,&H00FFFFFF,&H00000000,&H96000000,-1,0,0,0,100,100,4,0,1,3,0,8,60,60,170,1",
       "Style: Big,Montserrat ExtraBold,96,&H0000E1FF,&H00FFFFFF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,6,2,8,60,60,150,1",
       "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]
for s0, s1, txt in ev:
    low = T["scale"] - 0.05 <= s0 < T["street"]
    pop = "{\\fscx88\\fscy88\\t(0,80,\\fscx100\\fscy100)}"
    ass.append(f"Dialogue: 0,{ts(s0)},{ts(s1)},Cap,,0,0,{230 if low else 0},,{pop}{txt}")
for tag, a, b in [("REAL FOOTAGE  ·  OUR SUN (NASA SDO)", T["sun"], T["nyc"]),
                  ("REAL ISS PHOTO  ·  NEW YORK CITY", T["nyc"], T["scale"])]:
    ass.append(f"Dialogue: 1,{ts(a + 0.15)},{ts(b - 0.1)},Tag,,0,0,0,,{{\\fad(250,150)\\alpha&H30&}}{tag}")
ass.append(f"Dialogue: 2,{ts(cfg['land'] + 0.3)},{ts(T['street'])},Big,,0,0,140,,{{\\fad(120,150)}}≈ 1,000,000,000\\NTONNES")
assf = os.path.join(TMP, "caps.ass"); open(assf, "w").write("\n".join(ass) + "\n")

# ---------------- sound ----------------
sjson = os.path.join(TMP, "snd.json")
json.dump({"total": TOTAL, "whoosh": [0.6, T["street"] + 0.9, T["dive"] + 0.5, T["dive"] + 1.2], "impact": cfg["land"], "boom2": cfg["boom"],
           "err_beeps": [cfg["land"] + 0.12 + 0.27 * i for i in range(4)]}, open(sjson, "w"))
music = os.path.join(TMP, "music.wav")
run([sys.executable, os.path.join(HERE, "sound.py"), sjson, music])

# voice: clean, level, back to 48 kHz (loudnorm upsamples to 192 kHz!), pad to full length
voice48 = os.path.join(TMP, "voice48.wav")
run(["ffmpeg", "-y", "-v", "error", "-i", VOICE, "-af",
     "highpass=f=80,acompressor=threshold=-20dB:ratio=3:attack=5:release=120,"
     "loudnorm=I=-16:TP=-1.5:LRA=9,aresample=48000,apad", "-t", str(TOTAL), "-ar", "48000", "-ac", "2", voice48])

fontdir = os.path.join(HERE, "fonts")
vf = (f"eq=contrast=1.03:saturation=1.02,vignette=PI/5.5,noise=alls=3:allf=t,"
      f"subtitles={assf}:fontsdir={fontdir},format=yuv420p")
af = ("[2:a]asplit=2[v][vk];[1:a]volume=0.5[m];"
      "[m][vk]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=300[md];"
      "[v][md]amix=inputs=2:normalize=0:duration=longest,alimiter=limit=0.95[a]")
run(["ffmpeg", "-y", "-v", "error", "-i", cat, "-i", music, "-i", voice48,
     "-filter_complex", f"[0:v]{vf}[vo];{af}", "-map", "[vo]", "-map", "[a]",
     "-c:v", "libx264", "-crf", "18", "-maxrate", "12M", "-bufsize", "24M", "-preset", "slow", "-profile:v", "high",
     "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-t", str(TOTAL), "-movflags", "+faststart", OUT])

# ---------------- verify ----------------
pr = run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,duration", "-of", "csv=p=0", OUT]).stdout.decode()
durs = {l.split(",")[0]: float(l.split(",")[1]) for l in pr.strip().splitlines()}
assert abs(durs["audio"] - durs["video"]) < 0.15, f"audio/video length mismatch: {durs}"
print("built", OUT, durs)
