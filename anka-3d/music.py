# Original score for the PasaDoner launch film. 120 BPM, D major, 16 bars + tail.
# Arc: saz intro -> groove -> snare build -> DROP at 16.0 s (bar 8) -> final hit 26.0 s -> ring out.
import numpy as np, json
from scipy.signal import butter, sosfilt
from scipy.io import wavfile

SR = 48000
BPM = 120
B = 60 / BPM            # beat = 0.5 s
BAR = 4 * B
DUR = 33.0
N = int(DUR * SR)
rng = np.random.default_rng(33)

def buf(): return np.zeros(N)
def at(x, t, sig, g=1.0):
    i = int(round(t * SR))
    if i >= N: return
    j = min(N, i + len(sig)); x[i:j] += g * sig[: j - i]
def env(n, a, d):            # attack (s), exp decay tau (s)
    t = np.arange(n) / SR
    e = np.exp(-t / d)
    na = max(1, int(a * SR)); e[:na] *= np.linspace(0, 1, na)
    return e
def lp(x, f, o=2): return sosfilt(butter(o, f, 'low', fs=SR, output='sos'), x)
def hp(x, f, o=2): return sosfilt(butter(o, f, 'high', fs=SR, output='sos'), x)
def bp(x, lo, hi, o=2): return sosfilt(butter(o, [lo, hi], 'band', fs=SR, output='sos'), x)
def mtof(m): return 440 * 2 ** ((m - 69) / 12)
def saw(f, n, det=0.0):
    t = np.arange(n) / SR
    ph = (f * (1 + det)) * t
    return 2 * (ph - np.floor(ph + 0.5))

# ---------- instruments ----------
def kick(big=False):
    n = int((0.9 if big else 0.45) * SR); t = np.arange(n) / SR
    f = 42 + 110 * np.exp(-t / 0.035)
    ph = 2 * np.pi * np.cumsum(f) / SR
    s = np.sin(ph) * env(n, 0.001, 0.32 if big else 0.16)
    s += 0.35 * hp(rng.standard_normal(n), 2500) * env(n, 0.0005, 0.004)
    return np.tanh(1.6 * s)
def clap():
    n = int(0.3 * SR); s = bp(rng.standard_normal(n), 900, 5000)
    e = env(n, 0.001, 0.07)
    for k in (0.0, 0.011, 0.022):
        i = int(k * SR); e[i:i + 200] += np.linspace(1, 0, 200) * 0.6
    return s * e * 0.8
def snare():
    n = int(0.22 * SR); t = np.arange(n) / SR
    s = 0.6 * bp(rng.standard_normal(n), 1200, 7000) * env(n, 0.0005, 0.06)
    s += 0.5 * np.sin(2 * np.pi * 190 * t) * env(n, 0.0005, 0.04)
    return s
def hat(open_=False):
    n = int((0.25 if open_ else 0.06) * SR)
    return hp(rng.standard_normal(n), 7000) * env(n, 0.0005, 0.06 if open_ else 0.014) * 0.5
def dum():                      # darbuka low
    n = int(0.35 * SR); t = np.arange(n) / SR
    f = 95 + 60 * np.exp(-t / 0.02)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, 0.001, 0.12)
def tek(soft=False):            # darbuka rim
    n = int(0.12 * SR); t = np.arange(n) / SR
    s = 0.5 * bp(rng.standard_normal(n), 2500, 9000) * env(n, 0.0003, 0.012)
    s += 0.6 * np.sin(2 * np.pi * 880 * t) * env(n, 0.0003, 0.025)
    return s * (0.45 if soft else 1)
def pluck(m, dur=0.6, bright=0.5):   # Karplus-Strong saz
    f = mtof(m); n = int(dur * SR); p = int(SR / f)
    y = np.zeros(n); y[:p] = rng.uniform(-1, 1, p)
    a = 0.5 + 0.49 * bright
    for i in range(p, n):
        y[i] = 0.996 * (a * y[i - p] + (1 - a) * y[i - p - 1])
    return y * env(n, 0.001, dur * 0.6)
def bass(m, dur):
    n = int(dur * SR); f = mtof(m)
    s = 0.6 * saw(f, n) + 0.8 * np.sin(2 * np.pi * f * np.arange(n) / SR)
    s = lp(s, 380) * env(n, 0.004, dur * 0.55)
    return np.tanh(1.4 * s)
def sub(m, dur):
    n = int(dur * SR); f = mtof(m)
    return np.sin(2 * np.pi * f * np.arange(n) / SR) * env(n, 0.003, dur * 0.7)
def stab(ms, dur=0.35, cut=2600):
    n = int(dur * SR); s = np.zeros(n)
    for m in ms:
        for d in (-0.006, 0, 0.007): s += saw(mtof(m), n, d)
    return lp(s / (3 * len(ms)), cut) * env(n, 0.002, dur * 0.35)
def lead(m, dur, vib=True):     # nasal zurna-ish lead
    n = int(dur * SR); t = np.arange(n) / SR
    f = mtof(m) * (1 + (0.006 * np.sin(2 * np.pi * 5.5 * t) * np.clip(t / 0.15, 0, 1) if vib else 0))
    ph = np.cumsum(f) / SR
    s = 2 * (ph - np.floor(ph + 0.5)) + 0.5 * np.sign(np.sin(2 * np.pi * ph))
    s = bp(s, 500, 4200)
    e = np.minimum(1, t / 0.015) * np.exp(-np.maximum(0, t - dur * 0.7) / 0.05)
    return s * e * 0.5
def pad(ms, dur):
    n = int(dur * SR); s = np.zeros(n)
    for m in ms:
        for d in (-0.004, 0.003, 0.009): s += saw(mtof(m), n, d)
    t = np.arange(n) / SR
    e = np.minimum(1, t / 0.8) * np.minimum(1, (dur - t) / 0.8).clip(0)
    return lp(s / (3 * len(ms)), 1200) * e
def riser(dur):
    n = int(dur * SR); t = np.arange(n) / SR
    s = rng.standard_normal(n)
    out = np.zeros(n); seg = int(0.05 * SR)
    for i in range(0, n, seg):
        fr = 400 + 9000 * (i / n) ** 2
        out[i:i + seg] = bp(s[i:i + seg], fr, min(fr * 1.8, 20000))
    f = 200 + 1400 * (t / dur) ** 2
    out = out * 0.6 + 0.25 * np.sin(2 * np.pi * np.cumsum(f) / SR)
    return out * (t / dur) ** 2
def boom():
    n = int(2.5 * SR); t = np.arange(n) / SR
    f = 30 + 70 * np.exp(-t / 0.08)
    return np.tanh(2 * np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, 0.001, 0.9))

# ---------- arrangement ----------
D, Eb, Fs, G, A, Bb, C = 64, 66, 67, 69, 71, 72, 74
drums, perc, bassx, music, fx = buf(), buf(), buf(), buf(), buf()

motifA = [D, Fs, A, D + 12, A, Fs, Bb, A,   G, A, Fs, D, Eb, Fs, A, Fs]
motifB = [D, Fs, A, D + 12, C, Bb, A, G,  A, Bb, C, Bb, A, G, Fs, D]
def saz(bar0, motif, bright=0.5, g=0.5, oct=0):
    for k, m in enumerate(motif):
        at(music, bar0 * BAR + k * B / 2, pluck(m + oct, 0.55, bright), g)

# Intro bars 0-1: saz + drone, kick on 1, ticks
music += 0  # placeholder
at(music, 0, pad([D - 12, A - 12], 4.0), 0.35)
saz(0, motifA, 0.45, 0.45)
for bar in range(2):
    at(drums, bar * BAR, kick(), 0.8)
    for k in range(8): at(perc, bar * BAR + k * B / 2 + B / 4, hat(), 0.25)
# Groove bars 2-5
for bar in range(2, 6):
    t0 = bar * BAR
    for k in range(4): at(drums, t0 + k * B, kick(), 0.85)
    for k in range(8):
        at(perc, t0 + k * B / 2 + B / 4, hat(k % 4 == 3), 0.35)
    # darbuka: D . t t D . t . (16ths)
    for s16, kind in [(0, 'D'), (3, 't'), (4, 's'), (6, 'D'), (10, 't'), (12, 'D'), (14, 's'), (15, 't')]:
        at(perc, t0 + s16 * B / 4, dum() if kind == 'D' else tek(kind == 's'), 0.55)
    for k, m in enumerate([38, 38, 0, 38, 39, 0, 38, 36]):
        if m: at(bassx, t0 + k * B / 2, bass(m, 0.24), 0.55)
    if bar >= 4: at(drums, t0 + B, clap(), 0.6); at(drums, t0 + 3 * B, clap(), 0.6)
saz(2, motifA, 0.55, 0.42); saz(4, motifB, 0.6, 0.42)
at(music, 2 * BAR, pad([D - 12, Fs - 12, A - 12], 8.0), 0.22)
# Build bars 6-7 (12-16 s): snare roll accelerating, riser, kick 4otf, drop out at 15.5
for bar in (6, 7):
    t0 = bar * BAR
    for k in range(4):
        if bar * 4 + k < 31: at(drums, t0 + k * B, kick(), 0.8)
roll = []
t = 12.0
for step, until in [(B, 13.0), (B / 2, 14.0), (B / 4, 15.0), (B / 8, 15.5)]:
    while t < until - 1e-9: roll.append(t); t += step
for i, tt in enumerate(roll):
    at(drums, tt, snare(), 0.25 + 0.5 * i / len(roll))
at(fx, 12.0, riser(4.0), 0.5)
for k, m in enumerate([D, Eb, Fs, G, A, Bb, C, D + 12]):
    at(music, 12.0 + k * B, pluck(m, 0.45, 0.7), 0.4)
# DROP bars 8-12 (16-26 s)
at(drums, 16.0, kick(True), 1.0); at(fx, 16.0, boom(), 0.55); at(fx, 16.0, hat(True), 0.5)
hijaz_chord = [D, Fs, A]
prog = [[D, Fs, A], [Bb - 12, D, Fs], [G - 12, Bb - 12, D], [A - 12, C - 12, Eb], [Fs - 12, A - 12, C - 12]]
for bar in range(8, 13):
    t0 = bar * BAR
    for k in range(4):
        if not (bar == 8 and k == 0): at(drums, t0 + k * B, kick(), 0.9)
    at(drums, t0 + B, clap(), 0.75); at(drums, t0 + 3 * B, clap(), 0.75)
    for k in range(16):
        at(perc, t0 + k * B / 4, hat(k % 8 == 6), 0.22 + 0.12 * (k % 2 == 0))
    for s16, kind in [(0, 'D'), (2, 's'), (3, 't'), (6, 'D'), (8, 's'), (10, 't'), (11, 's'), (12, 'D'), (14, 't'), (15, 's')]:
        at(perc, t0 + s16 * B / 4, dum() if kind == 'D' else tek(kind == 's'), 0.5)
    ch = prog[bar - 8]
    for s8 in (0, 3, 6):     # tresillo stabs
        at(music, t0 + s8 * B / 2, stab(ch, 0.4), 0.55)
    root = ch[0] - 24
    for k, m in enumerate([root, root, root + 12, root, root + 7, root, root + 12, root - 5]):
        at(bassx, t0 + k * B / 2, bass(m, 0.23), 0.6)
    at(bassx, t0, sub(root, BAR * 0.95), 0.5)
lead_line = [(0, A + 12, 1.0), (1.0, Bb + 12, 0.5), (1.5, A + 12, 0.5), (2.0, G + 12, 0.75), (2.75, Fs + 12, 0.25),
             (3.0, Eb + 12, 0.5), (3.5, Fs + 12, 0.5), (4.0, D + 12, 1.5), (5.5, Fs + 12, 0.5), (6.0, A + 12, 1.0),
             (7.0, C + 12, 0.5), (7.5, Bb + 12, 0.5), (8.0, A + 12, 1.0), (9.0, G + 12, 0.5), (9.5, Fs + 12, 0.5),
             (10.0, G + 12, 0.75), (10.75, Fs + 12, 0.25), (11.0, Eb + 12, 0.5), (11.5, Fs + 12, 0.5), (12.0, D + 12, 2.0),
             (14.0, A + 12, 0.5), (14.5, Bb + 12, 0.5), (15.0, A + 12, 0.5), (15.5, Fs + 12, 0.5),
             (16.0, G + 12, 0.5), (16.5, Fs + 12, 0.5), (17.0, Eb + 12, 0.5), (17.5, Fs + 12, 0.5), (18.0, D + 12, 2.0)]
for beat, m, d in lead_line:
    at(music, 16.0 + beat * B, lead(m, d * B), 0.42)
saz(10, motifB, 0.7, 0.25, 12)
# Final hit 26.0 s: logo slam, then ring out
at(drums, 26.0, kick(True), 1.0); at(fx, 26.0, boom(), 0.5); at(drums, 26.0, clap(), 0.7)
at(music, 26.0, stab([D - 12, D, Fs, A, D + 12], 2.5, 3200), 0.9)
at(music, 26.0, pad([D - 12, A - 12, D, Fs], 7.0), 0.35)
for k, m in enumerate([A, Fs, Eb, D, D + 12]):
    at(music, 26.5 + k * B * 0.5, pluck(m + 12, 0.8, 0.6), 0.3)
at(drums, 28.0, kick(), 0.6); at(perc, 28.0, dum(), 0.5); at(music, 28.0, pluck(D, 2.5, 0.4), 0.5)
at(perc, 29.0, tek(), 0.4); at(perc, 29.25, tek(True), 0.4)

mix = 0.95 * drums + 0.8 * perc + 0.9 * bassx + 0.8 * music + 0.6 * fx
# fade the tail
t = np.arange(N) / SR
mix *= np.clip((DUR - t) / 2.5, 0, 1)
# simple stereo: perc/hats a little wide
L = mix + 0.08 * perc; R = mix - 0.08 * perc
st = np.stack([L, R], 1); st /= np.abs(st).max() / 0.92
wavfile.write('song.wav', SR, (st * 32767).astype(np.int16))
print('song.wav', DUR, 's')
