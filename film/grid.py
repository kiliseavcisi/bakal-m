# Measure tempo + kick-peak grid of song.wav with numpy (spectral flux + autocorrelation).
import numpy as np, json
from scipy.io import wavfile
sr, x = wavfile.read('song.wav'); x = x.mean(1) / 32768
hop = 240; win = 1024
fr = np.lib.stride_tricks.sliding_window_view(x, win)[::hop] * np.hanning(win)
S = np.abs(np.fft.rfft(fr, axis=1)); f = np.fft.rfftfreq(win, 1 / sr)
flux = np.maximum(0, np.diff(np.log1p(S * 50), axis=0)).sum(1)
ac = np.correlate(flux - flux.mean(), flux - flux.mean(), 'full')[len(flux) - 1:]
lags = np.arange(len(ac)) * hop / sr
m = (lags > 0.3) & (lags < 1.0); per = lags[m][np.argmax(ac[m])]
print('tempo', 60 / per, 'BPM')
kb = (f > 30) & (f < 120); ke = (S[:, kb] ** 2).sum(1)
# kick peaks: local maxima of envelope at sample resolution near each expected beat
env = np.abs(x)
peaks = []
for k in range(int(32 / 0.5)):
    t0 = k * 0.5; i0 = int(t0 * sr); seg = env[i0:i0 + int(0.04 * sr)]
    pk = (i0 + np.argmax(seg)) / sr
    peaks.append(pk)
off = np.median(np.array(peaks) - np.arange(len(peaks)) * 0.5)
print('kick peak offset', round(off * 1000, 2), 'ms')
json.dump({'bpm': 60 / per, 'period': 0.5, 'peak_off': off}, open('grid.json', 'w'))
