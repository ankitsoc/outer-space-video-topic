"""Original ambient score + SFX for Short 5 (no licensed music).
usage: python sound.py timing.json out.wav
timing.json gives: total, whoosh (list of s), impact (s), err_beeps (list of s)
"""
import json, sys, wave
import numpy as np

SR = 48000
t_cfg = json.load(open(sys.argv[1]))
T = t_cfg["total"]
n = int(T * SR); t = np.arange(n) / SR
rng = np.random.default_rng(7)
out = np.zeros((n, 2))

def env_adsr(length, a, r):
    e = np.ones(length); ai = int(a * SR); ri = int(r * SR)
    e[:ai] = np.linspace(0, 1, ai) ** 2
    e[-ri:] *= np.linspace(1, 0, ri) ** 2
    return e

def lp(x, cutoff):  # one-pole low-pass, works on 1-D
    a = np.exp(-2 * np.pi * cutoff / SR); y = np.empty_like(x); s = 0.0
    for i in range(len(x)):
        s = (1 - a) * x[i] + a * s; y[i] = s
    return y

# --- pad: A minor add9 chord, detuned saws through LP, slow swell ---
notes = [55.0, 110.0, 130.81, 164.81, 246.94]  # A1 A2 C3 E3 B3
pad = np.zeros(n)
for f in notes:
    for det in (-0.12, 0.0, 0.11):
        ph = rng.random()
        ff = f * 2 ** (det / 12)
        pad += np.sin(2 * np.pi * ff * t + ph) * 0.6 + 0.25 * np.sin(4 * np.pi * ff * t + ph)
pad *= (0.75 + 0.25 * np.sin(2 * np.pi * 0.11 * t))
pad /= np.abs(pad).max()
pad *= env_adsr(n, 2.5, 1.5) * 0.16
# shimmer: high sparkle tones fading in after the reveal
sh = np.zeros(n)
for f in (1318.5, 1760.0, 1975.5):
    sh += np.sin(2 * np.pi * f * t) * (0.5 + 0.5 * np.sin(2 * np.pi * (0.3 + f / 9000) * t))
sh /= np.abs(sh).max()
sh *= np.clip((t - 3.0) / 4, 0, 1) * 0.025
out[:, 0] += pad + sh; out[:, 1] += pad * 0.97 + np.roll(sh, 900)

# --- sub drone for weight ---
sub = np.sin(2 * np.pi * 41.2 * t) * 0.10 * env_adsr(n, 3, 2)
out += sub[:, None]

def add(sig, at, pan=0.0):
    i = int(at * SR)
    if i < 0: sig = sig[-i:]; i = 0
    j = min(n, i + len(sig))
    if i >= n: return
    s = sig[: j - i]
    out[i:j, 0] += s * (1 - max(0, pan)); out[i:j, 1] += s * (1 + min(0, pan))

# whoosh: filtered noise swell
for w in t_cfg.get("whoosh", []):
    L = int(1.1 * SR); x = rng.standard_normal(L)
    sweep = np.linspace(300, 3500, L); y = np.zeros(L); s = 0.0
    for i in range(L):
        a = np.exp(-2 * np.pi * sweep[i] / SR); s = (1 - a) * x[i] + a * s; y[i] = s
    e = np.sin(np.linspace(0, np.pi, L)) ** 3
    add(y / np.abs(y).max() * e * 0.22, w - 0.75)

# impact: deep boom + thud + short rumble tail
if "impact" in t_cfg:
    L = int(2.5 * SR); tt = np.arange(L) / SR
    f = 60 * np.exp(-tt * 3) + 32
    boom = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 2.2)
    click = rng.standard_normal(L) * np.exp(-tt * 60) * 0.5
    rumble = lp(rng.standard_normal(L), 90) * np.exp(-tt * 1.4) * 6
    add((boom * 0.75 + click * 0.3 + rumble * 0.3), t_cfg["impact"])
    # glass tick of cube landing
    tick = np.sin(2 * np.pi * 3200 * tt[:2400]) * np.exp(-tt[:2400] * 120) * 0.18
    add(tick, t_cfg["impact"], 0.2)

# supernova: bright crack + long rolling rumble
if "boom2" in t_cfg:
    L = int(3.0 * SR); tt = np.arange(L) / SR
    crack = rng.standard_normal(L) * np.exp(-tt * 18) * 0.6
    roll = lp(rng.standard_normal(L), 140) * np.exp(-tt * 0.9) * 9 * (1 - np.exp(-tt * 30))
    f = 48 * np.exp(-tt * 1.2) + 28
    sub = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt * 1.1) * 0.8
    add((crack * 0.5 + roll * 0.45 + sub * 0.7) * 0.9, t_cfg["boom2"])
# crush: metal crunch + plastic debris clatter after the impact
if "impact" in t_cfg:
    L = int(0.35 * SR); tt = np.arange(L) / SR
    crunch = lp(rng.standard_normal(L), 1800) * np.exp(-tt * 9) * 3.0
    add(crunch * 0.5, t_cfg["impact"] + 0.01)
    for k in range(14):
        Lk = int(0.03 * SR); tk = np.arange(Lk) / SR
        fk = rng.uniform(2500, 6500)
        tick = np.sin(2 * np.pi * fk * tk) * np.exp(-tk * 160) * rng.uniform(0.04, 0.1)
        add(tick, t_cfg["impact"] + 0.25 + rng.uniform(0, 0.8), rng.uniform(-0.6, 0.6))

# scale beeps
for b in t_cfg.get("err_beeps", []):
    L = int(0.09 * SR); tt = np.arange(L) / SR
    bp = np.sign(np.sin(2 * np.pi * 2700 * tt)) * 0.035 * env_adsr(L, 0.004, 0.01)
    add(bp, b, -0.2)

# sidechain dip for voice clarity is applied later in ffmpeg; normalise
out /= max(1e-9, np.abs(out).max()) / 0.8
w = wave.open(sys.argv[2], "wb"); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
w.writeframes((out * 32767).astype("<i2").tobytes()); w.close()
print("wrote", sys.argv[2], T)
