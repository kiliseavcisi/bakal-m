# Synthesized UI sounds, each placed so ITS OWN measured peak lands on the film's cue (+ kick-peak offset).
import json, numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfilt
SR = 48000
grid = json.load(open('grid.json')); OFF = grid['peak_off']
cues = json.load(open('cues.json'))
DUR = 33.0; N = int(DUR * SR)
L = np.zeros(N); R = np.zeros(N)
rng = np.random.default_rng(3)
def env(n, a, d):
    t = np.arange(n) / SR; e = np.exp(-t / d); na = max(1, int(a * SR)); e[:na] *= np.linspace(0, 1, na); return e
def bp(x, lo, hi): return sosfilt(butter(2, [lo, hi], 'band', fs=SR, output='sos'), x)
def hp(x, f): return sosfilt(butter(2, f, 'high', fs=SR, output='sos'), x)
def lp(x, f): return sosfilt(butter(2, f, 'low', fs=SR, output='sos'), x)
def sine(f, n, fe=None):
    t = np.arange(n) / SR
    f = f if fe is None else f * (fe / f) ** (t / (n / SR))
    return np.sin(2 * np.pi * np.cumsum(np.broadcast_to(f, (n,))) / SR)
def mtof(m): return 440 * 2 ** ((m - 69) / 12)
# D major-ish / hijaz-safe tones: D F# A
TONES = [64, 68, 71, 76, 80, 83, 88]

def click():
    n = int(0.05 * SR)
    return 0.7 * hp(rng.standard_normal(n), 3000) * env(n, 0.0002, 0.003) + 0.5 * sine(2400, n) * env(n, 0.0002, 0.006)
def release():
    n = int(0.05 * SR)
    return 0.45 * hp(rng.standard_normal(n), 4000) * env(n, 0.0002, 0.002) + 0.35 * sine(3200, n) * env(n, 0.0002, 0.004)
def tick(f=3600, g=0.5):
    n = int(0.03 * SR); return g * sine(f, n) * env(n, 0.0002, 0.005)
def key(soft=False):
    n = int(0.06 * SR)
    s = 0.6 * bp(rng.standard_normal(n), 1800, 6000) * env(n, 0.0002, 0.006) + 0.3 * sine(1400 + rng.uniform(-150, 150), n) * env(n, 0.0002, 0.01)
    return s * (0.45 if soft else 0.8)
def note(m, d=0.5, g=0.5):
    n = int(d * SR); f = mtof(m)
    return g * (sine(f, n) + 0.3 * sine(2 * f, n) + 0.12 * sine(3 * f, n)) * env(n, 0.002, d * 0.3)
def whoosh(d=0.45, up=True):
    n = int(d * SR); t = np.arange(n) / SR; s = rng.standard_normal(n); out = np.zeros(n); seg = int(0.02 * SR)
    for i in range(0, n, seg):
        k = i / n; fr = (600 + 5000 * k) if up else (5600 - 5000 * k)
        out[i:i + seg] = bp(s[i:i + seg], fr, fr * 1.7)
    e = np.sin(np.pi * np.clip(t / d, 0, 1)) ** 2
    return 0.5 * out * e
def pop(m=74):
    n = int(0.18 * SR); return 0.6 * sine(mtof(m) * 0.6, n, mtof(m) * 1.3) * env(n, 0.001, 0.04)
def thump(g=0.8):
    n = int(0.35 * SR); return g * np.tanh(2 * sine(120, n, 45) * env(n, 0.0005, 0.08))
def slam(i, n_):
    k = i / max(1, n_ - 1)
    n = int(0.4 * SR)
    body = np.tanh(2.2 * sine(150, n, 50) * env(n, 0.0005, 0.07))
    crack = 0.5 * bp(rng.standard_normal(n), 1500, 8000) * env(n, 0.0003, 0.015)
    ton = 0.35 * note(TONES[i % len(TONES)], 0.4, 1)
    return (0.75 * body + crack + ton[:n]) * (0.8 + 0.2 * k)
def shave(d):
    n = int(d * SR); t = np.arange(n) / SR
    s = bp(rng.standard_normal(n), 2500, 9000) * (0.6 + 0.4 * np.sin(2 * np.pi * 22 * t) ** 2)
    sz = bp(rng.standard_normal(n), 300, 1200) * 0.4   # sizzle body
    return 0.35 * (s + sz) * np.minimum(1, t / 0.03) * np.minimum(1, (d - t) / 0.08).clip(0)
def swell(m):
    n = int(0.5 * SR); t = np.arange(n) / SR
    return 0.35 * (sine(mtof(m), n) + 0.4 * sine(mtof(m + 7), n)) * np.minimum(1, t / 0.02) * np.exp(-t / 0.15)
def ring():
    n = int(0.8 * SR); t = np.arange(n) / SR
    tr = (np.sin(2 * np.pi * 22 * t) > 0).astype(float)
    return 0.3 * (sine(1320, n) + sine(1760, n)) * tr * env(n, 0.002, 0.25)
def shimmer():
    n = int(1.8 * SR); s = np.zeros(n)
    for j, m in enumerate([86, 90, 93, 98]):
        d = int(j * 0.06 * SR); x = note(m, 1.6, 0.35); s[d:d + len(x)] += x[: n - d]
    return s
def chime():
    n = int(1.2 * SR); return note(81, 1.2, 0.4)[:n] + note(86, 1.2, 0.25)[:n]
def drop_hit():
    n = int(0.9 * SR); return 0.7 * whoosh(0.9, False)[:n] * 0.6 + thump(0.6)[: n] if False else whoosh(0.5, False)

def put(sig, t, g=1.0, pan=0.0, align='peak'):
    pk = int(np.argmax(np.abs(sig))) if align == 'peak' else 0
    i = int(round((t + OFF) * SR)) - pk
    if i < 0: sig = sig[-i:]; i = 0
    j = min(N, i + len(sig)); s = sig[: j - i] * g
    L[i:j] += s * (1 - max(0, pan)); R[i:j] += s * (1 + min(0, pan))

ko = 0
for c in cues:
    t, ty = c['t'], c['type']
    if ty == 'click': put(click(), t, 0.7); put(release(), t + 0.09, 0.5)
    elif ty == 'press': put(click(), t, 0.7)
    elif ty == 'release': put(release(), t, 0.7)
    elif ty == 'pop': put(pop(), t, 0.6)
    elif ty == 'morph': put(whoosh(0.3), t + 0.12, 0.5)
    elif ty == 'whoosh': put(whoosh(0.4), t + 0.15, 0.55)
    elif ty == 'word': put(note(TONES[ko % 4 + 1], 0.3, 0.32), t, 1); ko += 1
    elif ty == 'shave': put(shave(c['dur']), t, 0.9, align='start')
    elif ty == 'tab': put(swell(TONES[c.get('i', 0) % 7]), t, 0.8)
    elif ty == 'blip': put(tick(2800 + 60 * c.get('i', 0), 0.4), t)
    elif ty == 'tick': put(tick(c.get('f', 4200), 0.45), t)
    elif ty == 'chip': put(note(78 + 3 * c['k'], 0.3, 0.35), t)
    elif ty == 'toggle': put(tick(3000, 0.55), t); put(note(81, 0.25, 0.3), t + 0.02)
    elif ty == 'swell': put(whoosh(0.35), t + 0.12, 0.35)
    elif ty == 'hop': put(pop({'roll': 69, 'fries': 74, 'ajran': 78}[c['k']]), t, 0.45, pan={'roll': 0, 'fries': -0.4, 'ajran': 0.4}[c['k']])
    elif ty == 'key': put(key(c.get('soft')), t, 0.8, pan=rng.uniform(-0.2, 0.2))
    elif ty == 'drop': put(whoosh(0.55, False), t + 0.2, 0.7); put(release(), t, 0.8)
    elif ty == 'slam': put(slam(c['i'], c['n']), t, 0.55, pan=0.0)
    elif ty == 'gather': put(whoosh(0.35, False), t + 0.15, 0.6)
    elif ty == 'thump': put(thump(0.5), t)
    elif ty == 'odo': put(tick(2600 + 90 * c['i'], 0.4), t)
    elif ty == 'ring': put(ring(), t, 0.7, align='start')
    elif ty == 'logo': put(shimmer(), t, 0.7, align='start'); put(thump(0.6), t)
    elif ty == 'stat': put(thump(0.45), t); put(whoosh(0.3), t + 0.1, 0.35)
    elif ty == 'mat': put(tick(3000, 0.5), t); put(note(TONES[c['i'] + 1], 0.25, 0.3), t + 0.02)
    elif ty == 'swipe': put(whoosh(0.28), t + 0.1, 0.45, pan=0.3)
    elif ty == 'step': put(tick(2200 + 120 * c.get('k', 0), 0.5), t); put(click(), t, 0.25)
    elif ty == 'grab': put(click(), t, 0.7)
    elif ty == 'drop2': put(release(), t, 0.7); put(thump(0.3), t + 0.04)
    elif ty == 'panel': put(note(TONES[c['i'] % 7], 0.25, 0.3), t); put(tick(3200, 0.4), t)
    elif ty == 'clank': put(thump(0.55), t); put(tick(1500 + 250 * c.get('k', 0), 0.55), t); put(click(), t, 0.4)
    elif ty == 'panel3d': put(thump(0.4), t); put(whoosh(0.22, False), t + 0.08, 0.35)
    elif ty == 'shelf3d': put(tick(2300 + 70 * c.get('k', 0), 0.4), t, pan=0.25 * (1 if c.get('k', 0) % 2 else -1))
    elif ty == 'fill': put(note(TONES[c.get('k', 0) % 7], 0.22, 0.28), t); put(tick(3400, 0.3), t)
    elif ty == 'lighton': put(slam(c['r'], 7), t, 0.5); put(tick(5200, 0.5), t)
    elif ty == 'line': put(whoosh(0.22), t + 0.08, 0.3)
    elif ty == 'chime': put(chime(), t, 0.6, align='start')

sfx = np.stack([L, R], 1)
sr, song = wavfile.read('song.wav'); song = song.astype(float) / 32768
mix = song[:N] * 0.5 + sfx * 0.62
mix /= np.abs(mix).max()
mix = np.tanh(2.4 * mix) / np.tanh(2.4)
mix *= 0.67
wavfile.write('sfx.wav', SR, (np.clip(sfx / max(1e-9, np.abs(sfx).max()) * 0.9, -1, 1) * 32767).astype(np.int16))
wavfile.write('mix.wav', SR, (mix * 32767).astype(np.int16))
print('mix.wav ok, cues', len(cues))
