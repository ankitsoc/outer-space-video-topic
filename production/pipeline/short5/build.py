"""Assemble Short 5 from renders + NASA clips + (optional) voice.
usage: python build.py timing.json out.mp4 [voice.wav]
timing.json: {"lines":[{"text":..., "start":s, "end":s}, ...], "tail": s}
"""
import json, os, subprocess, sys, math
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "src"); FR = os.path.join(HERE, "frames"); TMP = os.path.join(HERE, "tmp")
os.makedirs(TMP, exist_ok=True)
cfg = json.load(open(sys.argv[1])); OUT = sys.argv[2]
VOICE = sys.argv[3] if len(sys.argv) > 3 else None
L = cfg["lines"]
TOTAL = round(L[-1]["end"] + cfg.get("tail", 0.6), 3)
W, H, FPS = 1080, 1920, 30

def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode: print(" ".join(cmd)); print(r.stderr[-3000:]); sys.exit(1)

# ---------- segment plan (cut on sentence boundaries) ----------
l1, l2, l3, l4, l5 = L
cut_sn = l3.get("split", l3["start"] + 0.40 * (l3["end"] - l3["start"]))        # "...dead star" | "more mass..."
cut_earth = l4.get("split", l4["start"] + 0.55 * (l4["end"] - l4["start"]))  # "...billion tonnes." | "More than..."
SCALE_IN = cfg.get("scale_in", l4["start"])
segs = [
    ("open",  0.0,        l2["start"]),
    ("solo",  l2["start"], l3["start"]),
    ("sn",    l3["start"], cut_sn),
    ("sf",    cut_sn,      SCALE_IN),
    ("scale", SCALE_IN,    cut_earth),
    ("earth", cut_earth,   l5["start"]),
    ("close", l5["start"], TOTAL),
]
VERT = f"scale={W}:{H}:flags=lanczos,setsar=1,fps={FPS}"
def crop_fill(cx=0.5):   # 16:9 4K -> 9:16 fill
    return f"crop=ih*9/16:ih:(iw-ih*9/16)*{cx}:0,{VERT}"

parts = []
for name, a, b in segs:
    d = round(b - a, 3); o = os.path.join(TMP, f"{name}.mp4"); parts.append(o)
    enc = ["-c:v", "libx264", "-crf", "14", "-preset", "medium", "-pix_fmt", "yuv420p", "-an", o]
    if name in ("open", "close"):
        # 15 fps renders -> 30 fps motion-interpolated, stretched to fit
        src_d = 3.0
        rev = ",reverse" if name == "close" else ""
        vf = (f"minterpolate=fps=30:mi_mode=mci:mc_mode=aobmc:vsbmc=1,"
              f"scale={W}:{H}:flags=lanczos,unsharp=5:5:0.6,setpts={d/src_d:.4f}*PTS{rev},fps={FPS},setsar=1")
        run(["ffmpeg", "-y", "-v", "error", "-framerate", "15", "-pattern_type", "glob",
             "-i", os.path.join(FR, "open_*.png"), "-vf", vf, "-t", str(d)] + enc)
    elif name == "scale":
        src_d = 4.0  # drop lands at 1.0 s of the render
        speed = 1.0
        vf = (f"fps=30,scale={W}:{H}:flags=lanczos,unsharp=5:5:0.6,"
              f"setpts={speed:.4f}*PTS,tpad=stop_mode=clone:stop_duration=5,fps={FPS},setsar=1")
        run(["ffmpeg", "-y", "-v", "error", "-framerate", "15", "-pattern_type", "glob",
             "-i", os.path.join(FR, "scale_*.png"), "-vf", vf, "-t", str(d)] + enc)
    elif name == "solo":
        vf = "crop=ih*9/16:ih:(iw-ih*9/16)*0.52:0," + VERT
        run(["ffmpeg", "-y", "-v", "error", "-ss", "2", "-i", os.path.join(SRC, "Solo_NS_2160p60.mp4"),
             "-vf", vf, "-t", str(d)] + enc)
    elif name == "sn":
        # star -> supernova -> remnant with pulsar, compressed into the segment
        s0, s1 = 4.0, 30.0
        vf = f"setpts={d/(s1-s0):.4f}*PTS," + crop_fill(0.5)
        run(["ffmpeg", "-y", "-v", "error", "-ss", str(s0), "-t", str(s1 - s0),
             "-i", os.path.join(SRC, "SN_1080.mp4"), "-vf", vf, "-t", str(d)] + enc)
    elif name == "sf":
        vf = crop_fill(0.53)
        run(["ffmpeg", "-y", "-v", "error", "-ss", "0.5",
             "-i", os.path.join(SRC, "2017_02_NICER_NeutronStar_SanFrancisco_Final_2160p60.mp4"),
             "-vf", vf, "-t", str(d)] + enc)
    elif name == "earth":
        vf = ("crop=1900:ih:(iw-1900)/2:0,pad=1900:1900*16/9:0:(oh-ih)/2:black,"
              "curves=all='0/0 0.08/0.06 0.5/0.62 1/1',eq=saturation=1.12," + VERT +
              ",zoompan=z='1+0.0016*on':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s=1080x1920:fps=30")
        run(["ffmpeg", "-y", "-v", "error", "-ss", "40", "-i", os.path.join(SRC, "earth_night.mp4"),
             "-vf", vf, "-t", str(d)] + enc)
    print("seg", name, d, flush=True)

# ---------- concat with short crossfades into/out of NASA footage ----------
lst = os.path.join(TMP, "list.txt")
open(lst, "w").write("".join(f"file '{p}'\n" for p in parts))
cat = os.path.join(TMP, "cat.mp4")
run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", cat])

# ---------- captions (ASS) ----------
def ts(x):
    x = max(0, x); h = int(x // 3600); m = int(x % 3600 // 60); s = x % 60
    return f"{h}:{m:02d}:{s:05.2f}"
ass = [
    "[Script Info]", "ScriptType: v4.00+", f"PlayResX: {W}", f"PlayResY: {H}", "WrapStyle: 2", "",
    "[V4+ Styles]",
    "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
    "Style: Cap,Montserrat ExtraBold,86,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,6,3,2,80,80,560,1",
    "Style: Big,Montserrat ExtraBold,104,&H0000E1FF,&H00FFFFFF,&H00000000,&H64000000,-1,0,0,0,100,100,0,0,1,7,3,8,60,60,330,1",
    "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
]
KEY = {"mountain", "neutron", "dead", "sun", "20", "kilometres", "billion", "every", "one"}
CAPL = []
for ln in L:
    if "text_a" in ln:
        ta = ln["text_a"]; tb = ln["text"][len(ta):].strip()
        CAPL += [{"text": ta, "start": ln["start"], "end": ln["a_end"]},
                 {"text": tb, "start": ln["b_start"], "end": ln["end"]}]
    else:
        CAPL.append(ln)
for ln in CAPL:
    words = ln["text"].split()
    # 1-3 word chunks, time proportional to characters
    chunks, cur = [], []
    for wd in words:
        cur.append(wd)
        if len(cur) == 3 or wd.endswith((",", ".", "—", "…", "?")) or len(" ".join(cur)) > 14:
            chunks.append(cur); cur = []
    if cur: chunks.append(cur)
    tot = sum(len(" ".join(c)) + 2 for c in chunks)
    t = ln["start"]; span = ln["end"] - ln["start"]
    for c in chunks:
        dd = span * (len(" ".join(c)) + 2) / tot
        txt = []
        for wd in c:
            clean = wd.strip(",.—…?").lower()
            txt.append("{\\c&H00E1FF&}" + wd.upper() + "{\\c&HFFFFFF&}" if clean in KEY else wd.upper())
        pop = "{\\fscx80\\fscy80\\t(0,90,\\fscx100\\fscy100)}"
        low = SCALE_IN - 0.05 <= t < cut_earth
        ass.append(f"Dialogue: 0,{ts(t)},{ts(t + dd)},Cap,,0,0,{250 if low else 0},,{pop}{' '.join(txt)}")
        t += dd
# callouts
sf_a = cfg.get("km_callout", cut_sn + 0.8) - 0.8; sf_b = SCALE_IN
ass.append(f"Dialogue: 1,{ts(sf_a + 0.8)},{ts(sf_b)},Big,,0,0,0,,{{\\fad(200,150)}}~20 KM WIDE")
imp = SCALE_IN + 1.0
ass.append(f"Dialogue: 1,{ts(imp + 0.35)},{ts(cut_earth)},Big,,0,0,130,,{{\\fad(120,150)}}≈ 1,000,000,000\\NTONNES")
assf = os.path.join(TMP, "caps.ass"); open(assf, "w").write("\n".join(ass) + "\n")

# ---------- sound ----------
impact = SCALE_IN + 1.0
sjson = os.path.join(TMP, "snd.json")
json.dump({"total": TOTAL, "whoosh": [l2["start"], cut_sn, l5["start"]], "impact": impact,
           "err_beeps": [impact + 0.25 + 0.27 * i for i in range(4)]}, open(sjson, "w"))
music = os.path.join(TMP, "music.wav")
run([sys.executable, os.path.join(HERE, "sound.py"), sjson, music])

# ---------- final: grade + grain + vignette + captions; audio mix ----------
fontdir = os.path.join(HERE, "fonts")
vf = (f"eq=contrast=1.04:saturation=1.04,vignette=PI/5,noise=alls=5:allf=t,"
      f"subtitles={assf}:fontsdir={fontdir},format=yuv420p")
cmd = ["ffmpeg", "-y", "-v", "error", "-i", cat, "-i", music]
if VOICE:
    cmd += ["-i", VOICE]
    af = ("[2:a]aresample=48000,highpass=f=80,acompressor=threshold=-20dB:ratio=3:attack=5:release=120,"
          "loudnorm=I=-16:TP=-1.5:LRA=9,asplit=2[v][vk];"
          "[1:a]volume=0.55[m];[m][vk]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=300[md];"
          "[v][md]amix=inputs=2:normalize=0,alimiter=limit=0.95[a]")
else:
    af = "[1:a]volume=0.9,alimiter=limit=0.95[a]"
cmd += ["-filter_complex", af, "-map", "0:v", "-map", "[a]", "-vf", vf,
        "-c:v", "libx264", "-crf", "18", "-maxrate", "12M", "-bufsize", "24M", "-preset", "slow", "-profile:v", "high",
        "-c:a", "aac", "-b:a", "192k", "-t", str(TOTAL), "-movflags", "+faststart", OUT]
# -vf can't combine with -filter_complex mapping 0:v directly; fold video into graph instead
i = cmd.index("-vf"); del cmd[i:i + 2]
fc = cmd[cmd.index("-filter_complex") + 1]
cmd[cmd.index("-filter_complex") + 1] = f"[0:v]{vf}[vo];" + fc
cmd[cmd.index("0:v")] = "[vo]"
run(cmd)
print("built", OUT, TOTAL)
