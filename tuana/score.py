# Tuana's Reel score: warm Balkan/oriental groove (D Hijaz, 120 bpm) with darbuka, plucked oud-like strings,
# qanun arpeggios, frame drum and handclaps, plus cue-synced sound design. Written from scratch.
# usage: python3 score.py [gain] -> mix.wav
import json, sys, numpy as np
from scipy.io import wavfile
from scipy.signal import sosfilt, butter, fftconvolve

SR = 48000; DUR = 20.5; N = int(SR * DUR); BEAT = 0.5
rng = np.random.default_rng(21)
L = np.zeros(N); R = np.zeros(N); RL = np.zeros(N); RR = np.zeros(N)
cues = json.load(open('cues.json'))
mf = lambda m: 440.0 * 2 ** ((m - 69) / 12)
tt = lambda d: np.arange(int(d * SR)) / SR
def lp(x, f, o=2): return sosfilt(butter(o, f, 'low', fs=SR, output='sos'), x)
def hp(x, f, o=2): return sosfilt(butter(o, f, 'high', fs=SR, output='sos'), x)
def bp(x, a, b, o=2): return sosfilt(butter(o, [a, b], 'band', fs=SR, output='sos'), x)
def put(sig, t0, g=1.0, pan=0.0, wet=0.25):
    i = int(round(t0 * SR))
    if i < 0: sig = sig[-i:]; i = 0
    if i >= N: return
    sig = sig[:N - i]; gl = np.cos((pan + 1) * np.pi / 4) * 1.414; gr = np.sin((pan + 1) * np.pi / 4) * 1.414
    L[i:i + len(sig)] += g * gl * sig; R[i:i + len(sig)] += g * gr * sig
    RL[i:i + len(sig)] += wet * g * gl * sig; RR[i:i + len(sig)] += wet * g * gr * sig

# ---------- instruments ----------
def ks(f, d=1.6, bright=0.5, damp=0.996):
    """Karplus-Strong plucked string (oud/qanun-like)."""
    n = int(d * SR); P = max(2, int(SR / f)); buf = rng.uniform(-1, 1, P)
    buf = lp(buf, 1500 + 6000 * bright, 1); out = np.zeros(n); idx = 0
    prev = 0.0
    for i in range(n):
        v = buf[idx]; nv = damp * (0.5 * (v + prev)); prev = v; buf[idx] = nv; out[i] = v
        idx += 1
        if idx == P: idx = 0
    out *= np.minimum(1, np.arange(n) / 30)
    return out
KS_CACHE = {}
def pluck(m, d=1.4, bright=0.5, g=1.0):
    key = (m, d, bright)
    if key not in KS_CACHE:
        s = ks(mf(m), d, bright); body = bp(s, mf(m) * 0.9, min(9000, mf(m) * 7), 1)
        KS_CACHE[key] = (0.6 * s + 0.6 * body) * np.exp(-tt(d)[:len(s)] * 1.2)
    return KS_CACHE[key] * g
def doum(g=1.0):
    t = tt(0.6); f = 95 + 60 * np.exp(-t * 35)
    s = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 7)
    return np.tanh(1.4 * (s + 0.15 * lp(rng.standard_normal(len(t)), 400) * np.exp(-t * 30))) * g
def tek(g=1.0, bright=1.0):
    t = tt(0.18); n = rng.standard_normal(len(t))
    s = bp(n, 2500, 9000) * np.exp(-t * 70) * bright + 0.5 * np.sin(2 * np.pi * 820 * t) * np.exp(-t * 45)
    return s * g
def ka(g=1.0):  # soft finger roll / ghost
    t = tt(0.08); return hp(rng.standard_normal(len(t)), 3000) * np.exp(-t * 90) * g
def frame_drum(g=1.0):
    t = tt(1.0); f = 62 + 30 * np.exp(-t * 20)
    return np.tanh(1.2 * np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 3.5)) * g
def clap(g=1.0):
    out = np.zeros(int(0.35 * SR))
    for k, dt in enumerate([0, 0.009, 0.019, 0.03]):
        i = int(dt * SR); n = bp(rng.standard_normal(len(out) - i), 900, 5000)
        out[i:] += n * np.exp(-np.arange(len(out) - i) / SR * (60 if k < 3 else 14)) * (0.6 if k < 3 else 1)
    return out * g
def riq(g=1.0):  # jingles
    t = tt(0.25); s = np.zeros(len(t))
    for f in (5200, 6900, 8300, 9700): s += np.sin(2 * np.pi * f * t + rng.uniform(0, 6))
    return (0.5 * s / 4 + 0.6 * hp(rng.standard_normal(len(t)), 6000)) * np.exp(-t * 22) * g
def pad(ms, d, g=1.0, att=0.6, rel=0.8, cut=1400):
    t = tt(d); s = np.zeros(len(t))
    for m in ms:
        for c in (-0.08, 0, 0.07):
            f = mf(m) * 2 ** (c / 12); ph = rng.uniform(0, 6)
            s += np.sin(2 * np.pi * f * t + ph) + 0.35 * np.sin(4 * np.pi * f * t + ph) + 0.15 * np.sin(6 * np.pi * f * t)
    s = lp(s / (len(ms) * 3), cut)
    return s * np.minimum(1, t / att) * np.minimum(1, np.maximum(0, d - t) / rel) * g
def bell(m, d=2.2, g=1.0):
    t = tt(d); f = mf(m); s = np.zeros(len(t))
    for r, a, dec in [(1, 1, 1.6), (2.01, .45, 2.4), (3.0, .3, 3.4), (4.2, .2, 4.4), (5.4, .12, 6)]:
        s += a * np.sin(2 * np.pi * f * r * t) * np.exp(-t * dec)
    return s * np.minimum(1, t / 0.002) * g / 2
def swish(d=0.45, up=True, g=1.0, lo=500, hi=7000):
    t = tt(d); u = t / d; n = rng.standard_normal(len(t)); out = np.zeros(len(t)); B = 960
    for i in range(0, len(t), B):
        x = u[i] if up else 1 - u[i]; fc = lo * (hi / lo) ** x
        seg = n[max(0, i - 400):i + B]; out[i:i + B] = bp(seg, fc * 0.6, min(fc * 1.6, 20000))[-len(out[i:i + B]):]
    return out * np.sin(np.pi * u) ** 1.4 * g
def pop_wood(m, g=1.0):  # small wooden/ceramic 'tock' with pitch
    t = tt(0.16); f = mf(m); k = ka(1.0)
    s = np.sin(2 * np.pi * f * t) * np.exp(-t * 40) + 0.4 * np.sin(2 * np.pi * f * 2.7 * t) * np.exp(-t * 70)
    s[:len(k)] += 0.3 * k
    return s * g

# ---------- harmony: D Hijaz (D Eb F# G A Bb C) ----------
D3, Eb, Fs, G, A, Bb, C = 50, 51, 54, 55, 57, 58, 60
SC = [50, 51, 54, 55, 57, 58, 60, 62, 63, 66, 67, 69, 70, 72, 74]
CH = {'D': [50, 54, 57], 'Gm': [55, 58, 62], 'Cm': [48, 51, 55], 'Eb': [51, 55, 58]}
bars = ['D', 'D', 'Gm', 'D', 'Cm', 'D', 'Eb', 'D', 'Gm', 'D']  # 2 s bars from 0 to 20

# intro 0-3: pad + rubato qanun run + riq shimmer
put(pad([50, 57, 62], 3.2, att=0.4, rel=0.6, cut=1100), 0.0, 0.28, wet=0.6)
for k, m in enumerate([62, 63, 66, 67, 69, 70, 72, 74]):
    put(pluck(m, 1.2, 0.7), 0.5 + k * 0.1, 0.22, pan=-0.3 + 0.08 * k, wet=0.5)
put(bell(74, 2.5), 0.05, 0.10, wet=0.8)
put(frame_drum(), 1.45, 0.55, wet=0.4)
for k in range(6): put(riq(), 2.0 + k * 0.167, 0.08 + 0.02 * k, pan=0.3)

# groove 3.0 -> 13.0 : maqsum on darbuka, oud bass, qanun melody
MAQ = [('D', 0), ('T', 1), ('T', 3), ('D', 4), ('T', 6)]  # in 8ths over a bar of 4 beats... (8 eighths = 2 s)
def groove_bar(t0, intensity=1.0, claps=False):
    for kind, e in MAQ:
        tb = t0 + e * 0.25
        if kind == 'D': put(doum(), tb, 0.55 * intensity, wet=0.15)
        else: put(tek(bright=0.9), tb, 0.28 * intensity, pan=0.2, wet=0.2)
    for e in (2, 5, 7): put(ka(), t0 + e * 0.25, 0.10 * intensity, pan=-0.2)
    for e in range(8): put(riq(), t0 + e * 0.25 + 0.125, 0.035 * intensity, pan=0.35)
    if claps:
        for e in (2, 6): put(clap(), t0 + e * 0.25, 0.18, pan=-0.1, wet=0.35)
MEL = [  # (eighth index, midi, len) per bar; a simple Hijaz hook
    [(0, 62, 1), (2, 63, 1), (3, 66, 1), (4, 67, 2), (6, 66, 1), (7, 63, 1)],
    [(0, 62, 2), (3, 57, 1), (4, 58, 1), (5, 57, 1), (6, 54, 1), (7, 57, 1)],
]
for bi in range(5):  # bars at 3,5,7,9,11
    t0 = 3.0 + bi * 2.0; chord = CH[bars[bi + 1]]
    groove_bar(t0, 0.85 + 0.05 * bi, claps=bi >= 3)
    put(pluck(chord[0] - 12, 1.8, 0.35), t0, 0.40, pan=-0.1, wet=0.2)       # oud bass
    put(pluck(chord[0] - 12, 1.0, 0.35), t0 + 0.75, 0.25, pan=-0.1, wet=0.2)
    put(pad([c + 12 for c in chord], 2.05, att=0.15, rel=0.3, cut=1600), t0, 0.09, wet=0.5)
    for e, m, ln in MEL[bi % 2]:
        put(pluck(m, 0.9, 0.55), t0 + e * 0.25, 0.20, pan=0.15, wet=0.35)
        if bi >= 2: put(pluck(m + 12, 0.6, 0.8), t0 + e * 0.25 + 0.01, 0.07, pan=0.35, wet=0.4)

# 13 -> 17: lift (rows + CTA): fuller groove, claps, ascending qanun runs
for bi, t0 in enumerate([13.0, 15.0]):
    groove_bar(t0, 1.05, claps=True)
    chord = CH[['Gm', 'D'][bi]]
    put(pluck(chord[0] - 12, 1.8, 0.35), t0, 0.42, wet=0.2); put(pluck(chord[0] - 12, 1.0, 0.35), t0 + 0.75, 0.25, wet=0.2)
    put(pad([c + 12 for c in chord], 2.05, att=0.1, rel=0.3, cut=1900), t0, 0.11, wet=0.5)
for k, m in enumerate([62, 63, 66, 67, 69, 70, 72, 74, 75, 78, 79, 81]): put(pluck(m, 0.7, 0.75), 14.5 + k * 0.0417, 0.12, pan=-0.4 + 0.07 * k, wet=0.5)
# 16.45 tap: stop-time, then resolve
put(frame_drum(), 16.45, 0.6, wet=0.5)
# outro 17.2 -> 20.5 : open D major (Hijaz resolution), bells, last oud flourish
put(pad([50, 54, 57, 62], 3.3, att=0.08, rel=1.6, cut=1500), 17.2, 0.26, wet=0.7)
put(pluck(38, 2.5, 0.4), 17.2, 0.5, wet=0.3); put(frame_drum(), 17.2, 0.5, wet=0.5)
for k, m in enumerate([62, 66, 69, 74, 78, 81]): put(pluck(m, 1.5, 0.7), 17.5 + k * 0.083, 0.16, pan=-0.3 + 0.12 * k, wet=0.6)
put(bell(74, 3.0), 18.5, 0.10, wet=0.8); put(bell(81, 3.0), 18.52, 0.05, wet=0.8)

# ---------- sound design from cues ----------
for c in cues:
    t0, ty = c['t'], c['type']
    if ty == 'mark': put(bell(69, 2.0), t0, 0.12, wet=0.8)
    elif ty == 'write': put(swish(0.7, True, lo=2500, hi=9000), t0, 0.07, pan=0.2)
    elif ty == 'wipe': put(swish(0.5, True, lo=200, hi=3000), t0 - 0.2, 0.22, wet=0.4)
    elif ty == 'pluck': put(pluck(74 + 4 * c.get('n', 0), 1.0, 0.8), t0, 0.12, wet=0.6)
    elif ty == 'word': put(pluck(SC[7 + c.get('i', 0) % 7], 0.8, 0.8), t0, 0.10, pan=0.25, wet=0.5)
    elif ty == 'card': put(swish(0.45, True, lo=300, hi=2500), t0 - 0.15, 0.16); put(frame_drum(), t0 + 0.12, 0.25)
    elif ty == 'swap': put(swish(0.4, False, lo=600, hi=6000), t0 - 0.05, 0.18, pan=-0.3)
    elif ty == 'price': put(bell(86, 0.6), t0, 0.05, pan=0.3)
    elif ty == 'pop': put(pop_wood(76 + [0, 2, 4, 5, 7, 9, 11, 12, 14, 16][c['k'] % 10]), t0, 0.10, pan=-0.3 + 0.07 * c['k'], wet=0.3)
    elif ty == 'bow': put(swish(0.3, True, lo=1500, hi=9000), t0 - 0.12, 0.10); put(bell(81, 1.5), t0, 0.09, wet=0.7)
    elif ty == 'morph': put(swish(0.5, True, lo=300, hi=4000), t0 - 0.2, 0.16)
    elif ty == 'row': put(tek(bright=0.6), t0, 0.12); put(bell(74 + [0, 3, 7, 12][c['i']], 0.8), t0, 0.06, wet=0.5)
    elif ty == 'cta': put(pluck(69, 0.6, 0.9), t0, 0.12)
    elif ty == 'tap': put(pop_wood(64), t0, 0.35); put(tek(bright=0.5), t0, 0.12)
    elif ty == 'expand': put(swish(0.7, True, lo=200, hi=5000), t0 - 0.3, 0.25, wet=0.5)
    elif ty == 'logo': put(bell(74, 2.4), t0, 0.11, wet=0.8)
    elif ty == 'url': put(pop_wood(81), t0, 0.12)

# ---------- room + master ----------
ir_t = tt(2.0)
irL = lp(rng.standard_normal(len(ir_t)) * np.exp(-ir_t * 3.2), 6000); irR = lp(rng.standard_normal(len(ir_t)) * np.exp(-ir_t * 3.2), 6000)
irL /= np.sqrt((irL ** 2).sum()); irR /= np.sqrt((irR ** 2).sum())
L += fftconvolve(hp(RL, 150), irL)[:N] * 0.8; R += fftconvolve(hp(RR, 150), irR)[:N] * 0.8
fade = np.ones(N); fl = int(1.2 * SR); fade[-fl:] = np.linspace(1, 0, fl) ** 2
g = float(sys.argv[1]) if len(sys.argv) > 1 else 1.0
st = np.stack([L, R], 1) * fade[:, None] * g
st = np.tanh(st * 1.15) / 1.15
st = np.clip(st, -0.93, 0.93)
wavfile.write('mix.wav', SR, (st * 32767).astype(np.int16))
print('ok', round(float(np.abs(st).max()), 3), len(cues))
