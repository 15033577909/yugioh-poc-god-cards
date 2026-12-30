"""Procedural cinematic sound design for the 12 s Slifer storm cut.

Writes slifer_cinematic_audio.wav (48 kHz stereo, 12.0 s):
storm wind + low drone + pad, thunder rumble/crack synced with the picture's
thunder frames, descent whoosh + landing thud, war-drum pulses, riser,
roar growl + sub impact + shockwave shimmer, title braam, reverb tail.
"""
import math
import os
import wave
import numpy as np

SR = 48000
DUR = 12.0
N = int(SR * DUR)
t = np.arange(N) / SR
rng = np.random.default_rng(20261230)

L = np.zeros(N)
R = np.zeros(N)


def add(sig, t0, pan=0.0, gain=1.0):
    i0 = int(round(t0 * SR))
    if i0 >= N:
        return
    n = min(len(sig), N - i0)
    if n <= 0:
        return
    gl = gain * math.cos((pan + 1) * math.pi / 4)
    gr = gain * math.sin((pan + 1) * math.pi / 4)
    L[i0:i0 + n] += sig[:n] * gl
    R[i0:i0 + n] += sig[:n] * gr


def fft_band(x, f_lo, f_hi, order=4):
    """Band-pass via smooth FFT magnitude mask."""
    n = len(x)
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(n, 1 / SR)
    mask = 1.0 / (1.0 + (f_lo / np.maximum(f, 1e-6)) ** (2 * order))
    mask *= 1.0 / (1.0 + (f / max(f_hi, 1e-6)) ** (2 * order))
    return np.fft.irfft(X * mask, n)


def env_ad(n, attack, decay, t0=0.0):
    tt = np.arange(n) / SR
    e = np.minimum(1.0, tt / max(attack, 1e-4)) * np.exp(-np.maximum(tt - attack, 0) / decay)
    return e


def thunder(t0, strength, pan=0.0):
    # low rumble body
    n = int(SR * 3.2)
    tt = np.arange(n) / SR
    noise = rng.standard_normal(n)
    rumble = fft_band(noise, 24, 110 + 60 * strength, 3)
    e = np.minimum(1.0, tt / 0.03) * np.exp(-tt / (0.55 + 0.35 * strength))
    sig = rumble * e
    # sub thump
    fsub = 52.0 - 14.0 * np.minimum(1.0, tt / 1.2)
    sub = np.sin(2 * np.pi * np.cumsum(fsub) / SR) * np.exp(-tt / 0.35) * 0.8
    # sharp crack on strong hits
    crack = fft_band(rng.standard_normal(n), 350, 3800, 3) * np.exp(-tt / (0.06 + 0.03 * strength)) * 0.55 * strength
    sig = 0.75 * sig + 0.55 * sub + 0.5 * crack
    sig /= max(1e-6, np.max(np.abs(sig)))
    add(sig, t0, pan=pan, gain=0.50 * strength)


THUNDER = [
    (10, 0.75), (30, 1.0), (56, 0.9),
    (90, 0.85), (116, 1.0), (144, 0.95),
    (188, 0.85), (220, 1.0), (248, 0.9),
    (268, 1.25), (276, 1.45), (293, 1.15), (305, 0.95),
    (334, 0.75),
]
pans = [-0.5, 0.3, -0.2, 0.45, -0.35, 0.2, -0.4, 0.35, 0.0, -0.25, 0.0, 0.3, -0.2, 0.25]
for (fr, s), pn in zip(THUNDER, pans):
    thunder(fr / 30.0, s, pn)

# --- storm wind bed (stereo decorrelated)
for ch, buf in ((0, L), (1, R)):
    wind = fft_band(rng.standard_normal(N), 90, 900, 2)
    lfo = 0.55 + 0.25 * np.sin(2 * np.pi * (0.09 + 0.02 * ch) * t + ch * 1.7) + 0.12 * np.sin(2 * np.pi * 0.31 * t + ch)
    buf += wind * lfo * 0.085
    low = fft_band(rng.standard_normal(N), 18, 70, 2)
    buf += low * (0.65 + 0.25 * np.sin(2 * np.pi * 0.07 * t + ch)) * 0.16

# --- low D-minor drone with slow movement
swell = 0.55 + 0.45 * np.clip((t - 5.5) / 2.8, 0, 1) - 0.25 * np.clip((t - 10.6) / 1.2, 0, 1)
drone = np.zeros(N)
for f0, amp, ph in [(36.71, 0.55, 0.0), (73.42, 0.42, 0.8), (110.0, 0.22, 2.1), (146.83, 0.16, 4.0), (174.61, 0.10, 5.2)]:
    mod = 0.75 + 0.25 * np.sin(2 * np.pi * 0.11 * t + ph)
    drone += amp * mod * np.sin(2 * np.pi * f0 * t + 0.35 * np.sin(2 * np.pi * 0.07 * t + ph))
drone *= 0.115 * swell
L += drone * 0.95
R += drone.copy() * 0.9
# slight stereo detune layer
det = np.zeros(N)
for f0, amp in [(36.95, 0.5), (73.7, 0.3)]:
    det += amp * np.sin(2 * np.pi * f0 * t)
R += det * 0.05 * swell
L += det * 0.035 * swell

# --- hero pad (fades in from orbit, peaks on roar, out by title tail)
pad_env = np.clip((t - 5.6) / 2.4, 0, 1) ** 1.5 * (0.55 + 0.75 * np.exp(-((t - 9.35) / 1.0) ** 2))
pad_env *= 1.0 - np.clip((t - 11.2) / 0.8, 0, 1)
padL = np.zeros(N)
padR = np.zeros(N)


def saw(f0, det_cents, ph):
    out = np.zeros(N)
    for h in range(1, 7):
        out += np.sin(2 * np.pi * (f0 * h * 2 ** (det_cents / 1200.0)) * t + ph * h) / (h ** 1.25)
    return out


for f0, amp, pn in [(146.83, 0.35, -0.4), (174.61, 0.26, 0.35), (220.0, 0.30, -0.15), (293.66, 0.18, 0.25)]:
    a = saw(f0, 4.0, 0.3 * f0) * amp
    b = saw(f0 * 1.002, -5.0, 0.5 * f0) * amp
    padL += a * (1 - pn * 0.5)
    padR += b * (1 + pn * 0.5)
padL = fft_band(padL, 45, 1500, 2) * pad_env * 0.055
padR = fft_band(padR, 45, 1500, 2) * pad_env * 0.055
L += padL
R += padR

# --- descent whoosh: 2.27 s -> 5.75 s, with landing thud at 5.73 s
tt = np.clip((t - 2.2) / 3.55, 0, 1)
w_env = (tt ** 2.2) * (1 - np.clip((t - 5.55) / 0.45, 0, 1) ** 1.2)
whoosh = fft_band(rng.standard_normal(N), 140, 2200, 2)
flap = 0.72 + 0.28 * np.sin(2 * np.pi * (t - 2.2) / (84 / 30.0))
w_env = w_env * flap
L += whoosh * w_env * 0.14
R += np.roll(whoosh, 1137) * w_env * 0.14
# rising sub sweep during descent
sweep_f = 45 + 38 * tt
sweep = np.sin(2 * np.pi * np.cumsum(sweep_f) / SR) * (tt ** 1.5) * (1 - np.clip((t - 5.6) / 0.3, 0, 1))
L += sweep * 0.22
R += sweep * 0.22
# landing thud at 5.73 s
nt = int(SR * 1.2)
tth = np.arange(nt) / SR
thud = np.sin(2 * np.pi * np.cumsum(58 - 24 * np.minimum(1, tth / 0.8)) / SR) * np.exp(-tth / 0.30)
thud += fft_band(rng.standard_normal(nt), 30, 160, 2) * np.exp(-tth / 0.22) * 0.7
thud /= np.max(np.abs(thud))
add(thud, 5.73, 0.0, 0.55)

# --- war drum pulses in orbit section (timpani-like)
for k, td in enumerate([6.05, 7.10, 8.15, 8.72]):
    nd = int(SR * 1.4)
    tdn = np.arange(nd) / SR
    f_d = 62 - 16 * np.minimum(1, tdn / 0.5)
    drum = np.sin(2 * np.pi * np.cumsum(f_d) / SR) * np.exp(-tdn / 0.32)
    drum += fft_band(rng.standard_normal(nd), 40, 300, 2) * np.exp(-tdn / 0.09) * 0.7
    drum /= np.max(np.abs(drum))
    add(drum, td, (-0.2 if k % 2 == 0 else 0.2), 0.34)

# --- riser into the roar (8.6 -> 9.2 s)
nr = int(SR * 0.62)
tr = np.arange(nr) / SR
frac = tr / 0.62
rise_f = 95 * (2 ** (2.2 * frac))
riser = np.sin(2 * np.pi * np.cumsum(rise_f) / SR) * frac ** 2.0
riser += fft_band(rng.standard_normal(nr), 300, 3000, 2) * frac ** 2.5 * 0.8
riser /= np.max(np.abs(riser))
add(riser, 8.60, 0.0, 0.42)

# --- ROAR at 9.20 s
t0r = 9.20
nd = int(SR * 1.6)
td = np.arange(nd) / SR
# sub impact drop
f_imp = 88 * np.exp(-td / 0.5) + 30
impact = np.sin(2 * np.pi * np.cumsum(f_imp) / SR) * np.exp(-td / 0.42)
impact += fft_band(rng.standard_normal(nd), 24, 140, 2) * np.exp(-td / 0.30) * 0.8
impact /= np.max(np.abs(impact))
add(impact, t0r, 0.0, 0.85)
# growl: 64 Hz sawtooth-ish with harmonics + formant noise, rate modulation, pitch falling
f_g = 66 * np.exp(-td / 2.2) + 4
phase = 2 * np.pi * np.cumsum(f_g) / SR
growl = np.zeros(nd)
for h in range(1, 24):
    growl += np.sin(h * phase + 0.4 * h) / (h ** 0.85)
vel = 0.62 + 0.38 * np.sin(2 * np.pi * 33 * td + 0.5 * np.sin(2 * np.pi * 7 * td))
e_g = np.minimum(1.0, td / 0.045) * np.exp(-td / 0.62) * vel
growl = np.tanh(1.8 * growl * e_g)
# formant noise (breath/roar body)
form = fft_band(rng.standard_normal(nd), 180, 1400, 2) * (0.5 + 0.5 * np.sin(2 * np.pi * 27 * td)) * e_g * 0.55
roar = growl * 0.8 + form
roar /= np.max(np.abs(roar))
add(roar, t0r, 0.0, 0.62)
# roar echo (slap) for scale
echo = np.zeros_like(roar)
d = int(0.23 * SR)
echo[d:] = roar[:-d] * 0.32
echo = fft_band(echo, 70, 1800, 2)
add(echo, t0r, -0.35, 0.45)

# --- shockwave ring shimmer at 9.2 s
ns = int(SR * 1.2)
ts = np.arange(ns) / SR
shim = np.zeros(ns)
for f0, am, phs in [(1180, 0.7, 0.0), (1770, 0.5, 1.2), (2640, 0.35, 2.2), (3520, 0.22, 3.0)]:
    shim += am * np.sin(2 * np.pi * f0 * ts + phs) * (0.65 + 0.35 * np.sin(2 * np.pi * (6 + f0 / 500) * ts + phs))
shim *= np.minimum(1.0, ts / 0.05) * np.exp(-ts / 0.4)
shim /= np.max(np.abs(shim))
add(shim, 9.18, -0.3, 0.10)
add(np.roll(shim, 431), 9.18, 0.3, 0.10)

# --- title braam at 9.65 s (low brass-like swell under title)
nb = int(SR * 1.9)
tb = np.arange(nb) / SR
br = np.zeros(nb)
for f0, amp in [(36.71, 0.9), (73.42, 0.7), (110.0, 0.5), (146.83, 0.3)]:
    for h in range(1, 8):
        br += amp * np.sin(2 * np.pi * f0 * h * 1.0007 * tb + 0.3 * h) / (h ** 1.1)
e_b = np.minimum(1.0, tb / 0.35) * np.exp(-np.maximum(tb - 0.55, 0) / 0.55)
br = np.tanh(1.4 * fft_band(br, 28, 900, 2) * e_b)
br /= np.max(np.abs(br))
add(br, 9.55, 0.0, 0.34)

# --- distant thunder tail support / final soft pulse
for td, amp in [(10.9, 0.8), (11.45, 0.5)]:
    npulse = int(SR * 0.9)
    tp = np.arange(npulse) / SR
    pl = np.sin(2 * np.pi * 48 * tp) * np.exp(-tp / 0.25)
    add(pl, td, 0.0, 0.22 * amp)

# --- synthetic reverb (convolve with decaying noise IR)
def reverb(x, decay=0.42, length=1.8, wet=0.26):
    m = int(SR * length)
    ti = np.arange(m) / SR
    ir = rng.standard_normal(m) * np.exp(-ti / decay)
    ir = fft_band(ir, 80, 5000, 1)
    ir[0] = 0.0
    ir /= np.sqrt(np.sum(ir ** 2))
    M = len(x) + m - 1
    y = np.fft.irfft(np.fft.rfft(x, M) * np.fft.rfft(ir, M), M)[:len(x)]
    return x * (1 - wet) + y * wet


L = reverb(L)
R = reverb(R)

# --- global fades to match picture fade in/out
fade_in = np.clip(t / 0.45, 0, 1)
fade_out = 1.0 - np.clip((t - 11.15) / 0.85, 0, 1)
L *= fade_in * fade_out
R *= fade_in * fade_out

# --- soft limiter / normalize
mix = np.stack([L, R], axis=1)
mix = np.tanh(mix * 1.25)
peak = np.max(np.abs(mix))
mix *= 0.92 / peak

out_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "slifer_cinematic_audio.wav")
with wave.open(out_path, "wb") as wf:
    wf.setnchannels(2)
    wf.setsampwidth(2)
    wf.setframerate(SR)
    wf.writeframes((mix * 32767).astype("<i2").tobytes())
rms = np.sqrt(np.mean(mix ** 2))
print("AUDIO_WRITTEN", out_path, "dur=%.2f" % DUR, "rms=%.3f" % rms, "peak=%.2f" % np.max(np.abs(mix)))