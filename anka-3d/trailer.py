# Cinematic trailer score + sound design for the Anka 3D film. Written from scratch (no shared synth code).
# usage: python3 trailer.py [gain]  -> trailer_mix.wav
import json, sys, numpy as np
from scipy.io import wavfile
from scipy.signal import sosfilt, butter, sawtooth, fftconvolve

SR = 48000; DUR = 32.0; N = int(SR * DUR)
rng = np.random.default_rng(7)
L = np.zeros(N); R = np.zeros(N)
cues = json.load(open('cues.json'))
mf = lambda m: 440.0 * 2 ** ((m - 69) / 12)
tt = lambda d: np.arange(int(d * SR)) / SR
def lp(x, f, o=2): return sosfilt(butter(o, f, 'low', fs=SR, output='sos'), x)
def hp(x, f, o=2): return sosfilt(butter(o, f, 'high', fs=SR, output='sos'), x)
def bp(x, a, b, o=2): return sosfilt(butter(o, [a, b], 'band', fs=SR, output='sos'), x)
def put(sig, t0, g=1.0, pan=0.0, bus=None):
    i = int(t0 * SR)
    if i >= N: return
    if i < 0: sig = sig[-i:]; i = 0
    sig = sig[:N - i]
    gl, gr = np.cos((pan + 1) * np.pi / 4) * 1.414, np.sin((pan + 1) * np.pi / 4) * 1.414
    (bus or (L, R))[0][i:i + len(sig)] += g * gl * sig
    (bus or (L, R))[1][i:i + len(sig)] += g * gr * sig
# reverb send bus (convolved at the end with a big hall IR)
RL = np.zeros(N); RRv = np.zeros(N); REV = (RL, RRv)
def putw(sig, t0, g=1.0, pan=0.0, wet=0.4):
    put(sig, t0, g, pan); put(sig, t0, g * wet, pan, REV)

# ---------- instruments ----------
def boom(d=2.0, f0=58, f1=28, g=1.0):
    t = tt(d); f = f1 + (f0 - f1) * np.exp(-t * 6)
    ph = 2 * np.pi * np.cumsum(f) / SR
    s = np.sin(ph) * np.exp(-t * 1.6)
    s += 0.5 * lp(rng.standard_normal(len(t)), 180) * np.exp(-t * 9)
    return np.tanh(1.8 * s) * g
def crack(d=0.4, g=1.0):
    t = tt(d); n = rng.standard_normal(len(t))
    return bp(n, 900, 6000) * np.exp(-t * 28) * g
def metal(f0, d=1.2, g=1.0, bright=1.0):
    # inharmonic struck-metal partials
    t = tt(d); s = np.zeros(len(t))
    for k, (r, a, dec) in enumerate([(1, 1, 3.0), (2.76, .6, 4.5), (5.40, .45, 7), (8.93, .3, 10), (13.3, .18, 14)]):
        s += a * np.sin(2 * np.pi * f0 * r * (1 + 0.0008 * k) * t + rng.uniform(0, 6)) * np.exp(-t * dec * (1 + 0.5 * (1 - bright)))
    s += 0.6 * hp(rng.standard_normal(len(t)), 2500) * np.exp(-t * 60)
    return s * g / 2.2
def saws(freqs, d, det=0.07, cutoff=1400, voices=3):
    t = tt(d); s = np.zeros(len(t))
    for f in freqs:
        for v in range(voices):
            c = (v - (voices - 1) / 2) * det / max(1, voices - 1) * 2
            s += sawtooth(2 * np.pi * f * 2 ** (c / 12) * t + rng.uniform(0, 6))
    return lp(s / (len(freqs) * voices), cutoff, 2)
def braam(root=40, d=4.0, g=1.0):
    # E1-based massive brass stab: stacked detuned saws, driven, filter closing
    t = tt(d)
    fr = [mf(root), mf(root + 12), mf(root + 19), mf(root + 24), mf(root + 31)]
    bright = saws(fr, d, det=0.18, cutoff=2600, voices=4)
    dark = saws(fr, d, det=0.18, cutoff=500, voices=4)
    k = np.exp(-t * 1.6)
    s = bright * k + dark * (1 - k)
    env = np.minimum(1, t / 0.015) * (0.35 + 0.65 * np.exp(-t * 0.9)) * np.exp(-np.maximum(0, t - (d - 1.2)) * 3)
    s = np.tanh(2.6 * s * env)
    sub = np.sin(2 * np.pi * mf(root - 12) * t) * np.exp(-t * 0.8) * np.minimum(1, t / 0.01)
    return (0.8 * s + 0.6 * sub) * g
def pad(midis, d, cutoff=900, g=1.0, att=1.0, rel=1.5):
    t = tt(d); s = saws([mf(m) for m in midis], d, det=0.12, cutoff=cutoff, voices=5)
    env = np.minimum(1, t / att) * np.minimum(1, np.maximum(0, d - t) / rel)
    return s * env * g
def ost_note(m, d=0.22, g=1.0, cutoff=1800):
    # short bowed-string ostinato note (spiccato)
    t = tt(d); s = saws([mf(m)], d, det=0.1, cutoff=cutoff, voices=3)
    return s * np.minimum(1, t / 0.006) * np.exp(-t * 11) * g
def taiko(g=1.0, f=72):
    t = tt(1.2); ph = 2 * np.pi * np.cumsum(f * (1 + 0.6 * np.exp(-t * 30))) / SR
    s = np.sin(ph) * np.exp(-t * 4.5) + 0.4 * lp(rng.standard_normal(len(t)), 900) * np.exp(-t * 25)
    return np.tanh(1.5 * s) * g
def riser(d, f0=200, f1=4000, g=1.0):
    t = tt(d); u = t / d
    n = rng.standard_normal(len(t)); out = np.zeros(len(t)); B = 2400
    for i in range(0, len(t), B):
        fc = f0 * (f1 / f0) ** (u[i]); seg = n[max(0, i - 400):i + B]
        out[i:i + B] = bp(seg, fc * 0.7, min(fc * 1.4, 20000), 2)[-len(out[i:i + B]):]
    tone = sawtooth(2 * np.pi * np.cumsum(mf(52) * 2 ** (u * 2)) / SR) * 0.25
    return (out + lp(tone, 2500)) * u ** 2.2 * g
def whoosh(d=0.9, up=True, g=1.0):
    t = tt(d); u = t / d; n = rng.standard_normal(len(t)); out = np.zeros(len(t)); B = 1200
    for i in range(0, len(t), B):
        x = u[i] if up else 1 - u[i]; fc = 300 * (12 ** x)
        seg = n[max(0, i - 400):i + B]; out[i:i + B] = bp(seg, fc * 0.6, fc * 1.6, 2)[-len(out[i:i + B]):]
    return out * np.sin(np.pi * u) ** 1.5 * g
def hum_clunk(g=1.0):
    # big breaker switch: low clunk + mains hum swell
    t = tt(0.9)
    hum = sum(np.sin(2 * np.pi * 100 * k * t) / k for k in (1, 2, 3, 5)) * np.exp(-t * 5) * 0.25
    cr = np.zeros(len(t)); c0 = crack(0.2); cr[:len(c0)] = c0
    return (0.7 * boom(0.9, 90, 45) + 0.5 * cr + hum) * g
def bell(m, d=3.0, g=1.0):
    t = tt(d); f = mf(m); s = np.zeros(len(t))
    for r, a, dec in [(1, 1, 1.2), (2.0, .5, 1.8), (2.99, .35, 2.6), (4.16, .25, 3.5), (5.43, .15, 4.5)]:
        s += a * np.sin(2 * np.pi * f * r * t) * np.exp(-t * dec)
    return s * np.minimum(1, t / 0.003) * g / 2
def glitter(d=2.5, g=1.0):
    out = np.zeros(int(d * SR))
    for k in range(26):
        b = bell(rng.choice([88, 91, 95, 96, 100, 103]), 1.0, 1.0); i = int(rng.uniform(0, d - 1.0) * SR)
        out[i:i + len(b)] += b * np.exp(-i / SR * 1.2)
    return out * g / 4

# ---------- score (E minor; 120 bpm grid: beat 0.5 s) ----------
# drone 0 -> 15.85, building
t = tt(15.85); u = t / 15.85
drone = (np.sin(2 * np.pi * mf(28) * t) * 0.9 + np.sin(2 * np.pi * mf(35) * t) * 0.4) * (0.35 + 0.65 * u)
_n = rng.standard_normal(len(t)); wind = (lp(_n, 300) * (1 - u ** 2) + lp(_n, 1500) * u ** 2) * (0.25 + 0.5 * u)
dr = (drone + 0.6 * wind) * np.minimum(1, t / 1.5) * np.minimum(1, (15.85 - t) / 0.03)
put(dr, 0, 0.32)
putw(pad([52, 59, 64], 8.5, cutoff=520, att=3.0, rel=1.0), 4.0, 0.16, wet=0.6)
# string ostinato 8.0 -> 15.85 (8ths, then 16ths from 12)
ost = [40, 40, 43, 40, 47, 40, 45, 43]
for k in range(int((15.85 - 8.0) / 0.25)):
    tk = 8.0 + k * 0.25; cres = (tk - 8) / 7.85
    putw(ost_note(ost[k % 8] + 12, 0.24, cutoff=900 + 1800 * cres), tk, 0.10 + 0.22 * cres, pan=-0.3, wet=0.3)
    if tk >= 12.0:
        putw(ost_note(ost[(k + 3) % 8] + 24, 0.14, cutoff=2600), tk + 0.125, 0.06 + 0.12 * cres, pan=0.35, wet=0.3)
# low pulses on beats 12 -> 15.5
for k in range(8): put(taiko(0.5 + 0.06 * k, 60), 12.0 + k * 0.5, 0.55)
put(riser(3.9, 150, 7000), 11.95, 0.5)
# the "suck" into the drop: reverse swell
put(whoosh(0.8, True), 15.05, 0.35)
# DROP 16.0
putw(braam(40, 4.5), 16.0, 0.85, wet=0.55); put(boom(2.5, 70, 26), 16.0, 0.9); put(crack(0.5), 16.0, 0.4)
# drive 16 -> 21.9: taiko pattern + 16th ostinato + braams every 2 bars
pat = [1, 0, 0, 1, 0, 0, 1, 0, 1, 0, 0, 1, 0, 1, 1, 1]  # 16 x 8ths over 4 s
for k in range(int((21.9 - 16.0) / 0.25)):
    tk = 16.0 + k * 0.25
    if pat[k % 16]: putw(taiko(0.9 if k % 4 == 0 else 0.6, 66 if k % 2 else 78), tk, 0.6, pan=0.15 * ((k % 3) - 1), wet=0.35)
    putw(ost_note(ost[k % 8] + 24, 0.2, cutoff=3200), tk, 0.16, pan=-0.35, wet=0.25)
    putw(ost_note(ost[(k + 4) % 8] + 31, 0.12, cutoff=3600), tk + 0.125, 0.09, pan=0.4, wet=0.25)
for tb, root in [(18.0, 40), (20.0, 36)]: putw(braam(root, 2.2), tb, 0.5, wet=0.5); put(boom(1.4, 65, 30), tb, 0.6)
putw(pad([52, 55, 59, 64], 6.0, cutoff=1500, att=0.05, rel=1.0), 16.0, 0.12, wet=0.5)
# 21.5 crane up: big swell, hits on stats, chords Em -> C -> G (the reveal)
put(whoosh(1.4, True), 21.3, 0.5)
for t0, ch in [(22.0, [52, 59, 64, 67]), (24.0, [48, 55, 64, 67])]:
    putw(pad(ch, 2.3, cutoff=1300, att=0.25, rel=0.8), t0, 0.22, wet=0.7)
    putw(pad([c - 12 for c in ch[:2]], 2.3, cutoff=400, att=0.1, rel=0.8), t0, 0.25, wet=0.3)
for k in range(8): putw(ost_note(64 + [0, 7, 12, 7][k % 4], 0.3, cutoff=3000), 22.0 + k * 0.5, 0.08, pan=0.3, wet=0.6)
put(riser(1.9, 120, 5000), 24.1, 0.45); put(whoosh(0.8, True), 25.25, 0.3)
# finale 26: last braam on G -> ring out
putw(braam(43, 6.0), 26.0, 0.75, wet=0.65); put(boom(3.0, 60, 24), 26.0, 0.85)
putw(pad([55, 62, 67, 71], 6.0, cutoff=1100, att=0.4, rel=2.5), 26.0, 0.2, wet=0.8)

# ---------- sound design from the film's cues ----------
for c in cues:
    t0, ty = c['t'], c['type']; k = c.get('k', c.get('i', c.get('r', 0)))
    if ty == 'clank':   # plinth / uprights: heavy steel set down
        putw(metal(rng.uniform(180, 260) * (1 + 0.15 * k), 1.4), t0, 0.25, pan=-0.3 + 0.2 * k, wet=0.6)
        put(boom(0.8, 75, 40), t0, 0.26 if k == 0 else 0.17); put(crack(0.15), t0, 0.15)
    elif ty == 'panel3d': putw(metal(140, 1.6, bright=0.5), t0, 0.3, wet=0.7); put(boom(0.7, 60, 35), t0, 0.3)
    elif ty == 'shelf3d': putw(metal(rng.uniform(520, 760), 0.6), t0, 0.14, pan=0.3 * (1 if k % 2 else -1), wet=0.4)
    elif ty == 'fill': putw(bell(76 + [0, 3, 7, 10, 12, 15, 19, 22][k % 8], 1.2), t0, 0.06, pan=0.2, wet=0.6); put(crack(0.06), t0, 0.08)
    elif ty == 'lighton': putw(hum_clunk(), t0, 0.32 - 0.02 * k, pan=0.1 * ((k % 3) - 1), wet=0.7)
    elif ty == 'odo': put(metal(1800 + 90 * k, 0.12), t0, 0.07)
    elif ty == 'stat': putw(boom(1.0, 70, 35), t0, 0.45, wet=0.5); putw(metal(330, 1.5, bright=0.6), t0, 0.15, wet=0.7)
    elif ty == 'whoosh': put(whoosh(1.0, True), t0 - 0.35, 0.4)
    elif ty == 'logo': put(glitter(2.8), t0 + 0.05, 0.6)
    elif ty == 'word': putw(taiko(0.45, 82), t0, 0.35, wet=0.5)
    elif ty == 'chime': putw(bell(76, 4.0), t0, 0.16, wet=0.8); putw(bell(83, 4.0), t0 + 0.02, 0.08, wet=0.8)
    elif ty == 'line': put(whoosh(0.6, True), t0 - 0.2, 0.12)
    # 'drop' handled by the score

# ---------- hall reverb + master ----------
ir_t = tt(3.2)
irL = rng.standard_normal(len(ir_t)) * np.exp(-ir_t * 2.2); irR = rng.standard_normal(len(ir_t)) * np.exp(-ir_t * 2.2)
irL = lp(irL, 5000); irR = lp(irR, 5000); irL /= np.sqrt((irL ** 2).sum()); irR /= np.sqrt((irR ** 2).sum())
L += fftconvolve(hp(RL, 120), irL)[:N] * 0.9; R += fftconvolve(hp(RRv, 120), irR)[:N] * 0.9
fade = np.ones(N); fl = int(2.0 * SR); fade[-fl:] = np.linspace(1, 0, fl) ** 2
g = float(sys.argv[1]) if len(sys.argv) > 1 else 0.8
st = np.stack([L, R], 1) * fade[:, None] * g
st = np.tanh(st * 1.1) / 1.1
st = np.clip(st, -0.93, 0.93)
wavfile.write('trailer_mix.wav', SR, (st * 32767).astype(np.int16))
print('ok', np.abs(st).max())
