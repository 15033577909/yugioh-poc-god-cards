"""Procedural sound design for the Ra cinematic (12 s, 48 kHz stereo WAV)."""
import math
import wave
import numpy as np

SR = 48000
DUR = 12.0
N = int(SR * DUR)
t = np.arange(N) / SR
OUT = r"C:\Yu-Gi-Oh! Power of Chaos 20th Anniversary\slifer_model\cinematic\ra\ra_cinematic_audio.wav"
rng = np.random.default_rng(20261231)
L = np.zeros(N)
R = np.zeros(N)


def T(f):
    return (f - 1) / 30.0


def add(sig, start, gain_l=1.0, gain_r=1.0, pan=0.0):
    i = int(round(start * SR))
    if i >= N:
        return
    if i < 0:
        sig = sig[-i:]
        i = 0
    n = min(len(sig), N - i)
    if n <= 0:
        return
    sig = np.asarray(sig, dtype=float)
    gl = gain_l * min(1.0, 1.0 - pan)
    gr = gain_r * min(1.0, 1.0 + pan)
    L[i:i + n] += sig[:n] * gl
    R[i:i + n] += sig[:n] * gr


def band_noise(n, lo, hi, seed, slope_lo=6.0, slope_hi=6.0):
    r = np.random.default_rng(seed)
    x = r.standard_normal(n)
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(n, 1.0 / SR)
    f_safe = np.maximum(f, 1e-3)
    mask = 1.0 / (1.0 + (lo / f_safe) ** slope_lo) / (1.0 + (f / hi) ** slope_hi)
    y = np.fft.irfft(X * mask, n)
    m = np.max(np.abs(y)) + 1e-9
    return y / m


def fft_convolve(x, ir):
    n = len(x) + len(ir) - 1
    nfft = 1 << (n - 1).bit_length()
    y = np.fft.irfft(np.fft.rfft(x, nfft) * np.fft.rfft(ir, nfft), nfft)
    return y[:n]


def reverb_ir(seed, length=2.2, decay=0.62):
    r = np.random.default_rng(seed)
    n = int(length * SR)
    tt = np.arange(n) / SR
    ir = r.standard_normal(n) * np.exp(-tt / decay)
    X = np.fft.rfft(ir)
    f = np.fft.rfftfreq(n, 1.0 / SR)
    X *= 1.0 / (1.0 + (f / 3200.0) ** 2)
    ir = np.fft.irfft(X, n)
    ir[: int(0.012 * SR)] *= np.linspace(0, 1, int(0.012 * SR))
    return ir / (np.max(np.abs(ir)) + 1e-9)


def pad_chord(freqs, dur, seed):
    n = int(dur * SR)
    tt = np.arange(n) / SR
    r = np.random.default_rng(seed)
    out = np.zeros(n)
    for f0 in freqs:
        det = 1.0 + r.uniform(-0.004, 0.004)
        vib = 1.0 + 0.0025 * np.sin(2 * np.pi * r.uniform(0.13, 0.27) * tt + r.uniform(0, 6))
        ph = 2 * np.pi * np.cumsum(f0 * det * vib) / SR
        s = np.zeros(n)
        for k in range(1, 7):
            s += np.sin(k * ph + r.uniform(0, 6)) * (1.0 / (k ** 1.35))
        out += s * r.uniform(0.6, 1.0)
    return out / (np.max(np.abs(out)) + 1e-9)


def drum(dur=0.55, f_hi=105.0, f_lo=42.0, seed=1, thud=0.5):
    n = int(dur * SR)
    tt = np.arange(n) / SR
    f = f_hi * np.exp(-tt / 0.06) + f_lo
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt / 0.19)
    body += 0.35 * np.sin(2 * np.pi * np.cumsum(f * 1.52) / SR) * np.exp(-tt / 0.10)
    click = band_noise(n, 180, 1800, seed) * np.exp(-tt / 0.028) * thud * 0.6
    sig = body + click
    return sig / (np.max(np.abs(sig)) + 1e-9)


def wing_flap(seed, dur=0.36, bright=0.5):
    n = int(dur * SR)
    tt = np.arange(n) / SR
    env = np.clip(tt / 0.025, 0, 1) * np.exp(-tt / 0.11)
    low = band_noise(n, 55, 340, seed)
    air = band_noise(n, 500, 2600, seed + 1)
    sig = low * env + air * env * bright
    return sig / (np.max(np.abs(sig)) + 1e-9)


def chime(f0, dur=1.4, seed=0):
    n = int(dur * SR)
    tt = np.arange(n) / SR
    r = np.random.default_rng(seed)
    s = np.zeros(n)
    for k, g in [(1.0, 1.0), (2.0, 0.45), (3.01, 0.22), (4.2, 0.10)]:
        s += g * np.sin(2 * np.pi * f0 * k * tt + r.uniform(0, 6)) * np.exp(-tt / (0.45 / k))
    s *= np.clip(tt / 0.004, 0, 1)
    return s / (np.max(np.abs(s)) + 1e-9)


def roar(seed=77, dur=1.55, base=88.0):
    """Synthesized giant avian-beast roar: descending saw stack + formant noise."""
    n = int(dur * SR)
    tt = np.arange(n) / SR
    r = np.random.default_rng(seed)
    # pitch contours: quick rise then long fall
    pitch = base * (0.72 + 0.55 * np.exp(-((tt - 0.16) / 0.15) ** 2)) * np.exp(-tt / 2.4) + 34
    wob = 1.0 + 0.045 * np.sin(2 * np.pi * 21 * tt + 0.4) + 0.03 * np.sin(2 * np.pi * 7.3 * tt)
    ph = 2 * np.pi * np.cumsum(pitch * wob) / SR
    saw = np.zeros(n)
    for k in range(1, 11):
        saw += np.sin(k * ph + r.uniform(0, 6)) / (k ** 0.9)
    saw = np.tanh(saw * 1.6)
    # formant-ish growl noise
    growl = band_noise(n, 180, 950, seed + 3) * (0.55 + 0.45 * np.sin(2 * np.pi * 31 * tt)) ** 2
    screech = band_noise(n, 1500, 4600, seed + 4) * np.clip(np.exp(-tt / 0.22), 0, 1) * 0.35
    env = np.clip(tt / 0.06, 0, 1) * np.exp(-np.maximum(0, tt - dur * 0.72) / 0.12) * (0.75 + 0.25 * np.sin(2 * np.pi * 3.1 * tt) ** 2)
    sig = (saw * 0.9 + growl * 0.8 + screech) * env
    return sig / (np.max(np.abs(sig)) + 1e-9)


# ----------------------------------------------------------------------------
# 1. desert wind + warm low drone
# ----------------------------------------------------------------------------
wind_l = band_noise(N, 110, 620, 11) * (0.45 + 0.25 * np.sin(2 * np.pi * 0.08 * t) + 0.18 * np.sin(2 * np.pi * 0.21 * t + 1.2))
wind_r = band_noise(N, 120, 680, 12) * (0.45 + 0.25 * np.sin(2 * np.pi * 0.07 * t + 0.7) + 0.18 * np.sin(2 * np.pi * 0.19 * t + 2.1))
L += wind_l * 0.075
R += wind_r * 0.075

rumble = band_noise(N, 26, 80, 13) * (0.65 + 0.35 * np.sin(2 * np.pi * 0.10 * t + 0.5))
L += rumble * 0.11
R += rumble * 0.11

# ----------------------------------------------------------------------------
# 2. D-major warm choir pad + sun shimmer
# ----------------------------------------------------------------------------
pad_lo = pad_chord([73.42, 110.0, 146.83], DUR, 21)
pad_hi = pad_chord([185.0, 220.0, 293.66, 369.99], DUR, 22)
swell = np.clip(t / 2.4, 0, 1) * (0.55 + 0.45 * np.sin(2 * np.pi * t / 11.0 - 1.2) ** 2)
burst_sw = 0.55 + 0.9 * (1 / (1 + np.exp(-(t - 9.0) * 7))) * (1 / (1 + np.exp((t - 10.3) * 2.5)))
pad_burst = pad_chord([146.83, 220.0, 369.99, 440.0, 587.33], DUR, 23)
L += pad_lo * 0.14 + pad_hi * 0.10 * swell + pad_burst * 0.11 * burst_sw
R += pad_lo * 0.13 + pad_hi * 0.12 * swell + pad_burst * 0.12 * burst_sw

# solar shimmer: high D/A partials slowly breathing
shim_f = [1174.66, 1760.0, 2349.32, 2959.96]
shim = np.zeros(N)
for i, f0 in enumerate(shim_f):
    tr = 0.5 + 0.5 * np.sin(2 * np.pi * (0.11 + 0.03 * i) * t + i * 1.7)
    shim += np.sin(2 * np.pi * f0 * t + 0.3 * np.sin(2 * np.pi * 0.27 * t + i)) * tr * (0.5 / (i + 1))
shim_env = np.clip(t / 3.5, 0, 1)
L += shim * shim_env * 0.016
R += np.roll(shim, 37) * shim_env * 0.016

# ember crackles (sparse, tiny)
for k in range(40):
    ts = rng.random() * 11.0
    nn = int(0.05 * SR)
    tt = np.arange(nn) / SR
    ck = band_noise(nn, 2200, 7500, 1100 + k) * np.exp(-tt / 0.008)
    add(ck, ts, 0.035 + 0.03 * rng.random(), 0.035 + 0.03 * rng.random(), pan=rng.uniform(-0.8, 0.8))

# ----------------------------------------------------------------------------
# 3. descent (f54 -> f164): wing flaps + falling-air whoosh + warm riser
# ----------------------------------------------------------------------------
d0 = T(54)
d1 = T(166)
flap_t = 0.0
idx = 0
while d0 + flap_t < d1 - 0.05:
    g = 0.22 + 0.26 * (flap_t / (d1 - d0)) ** 1.3
    add(wing_flap(700 + idx, 0.40, 0.35 + 0.05 * idx % 2 * 0.0), d0 + flap_t, g, g, pan=-0.25 if idx % 2 else 0.25)
    flap_t += 0.34 - 0.06 * (flap_t / (d1 - d0))
    idx += 1

nd = int((d1 - d0) * SR)
td = np.arange(nd) / SR
whoosh = band_noise(nd, 150, 1500, 41) * (0.2 + 0.8 * (td / td[-1]) ** 2.0)
sw_f = 210 * np.exp(-td / 2.2) + 60
sweep_sig = np.sin(2 * np.pi * np.cumsum(sw_f) / SR) * (0.25 + 0.75 * (td / td[-1]) ** 1.5) * 0.3
add(whoosh * 0.30 + sweep_sig * 0.3, d0, 0.85, 0.85, pan=0.08)

# ----------------------------------------------------------------------------
# 4. SUN FLARE arrival at 5.50 s (f166) -- radiant burst, no ground smash
# ----------------------------------------------------------------------------
a0 = d1
n_imp = int(2.0 * SR)
ti = np.arange(n_imp) / SR
sub_f = 82 * np.exp(-ti / 0.30) + 30
sub = np.sin(2 * np.pi * np.cumsum(sub_f) / SR) * np.exp(-ti / 0.55)
bloom_noise = band_noise(n_imp, 180, 4200, 43) * np.exp(-ti / 0.40)
shimmer_burst = band_noise(n_imp, 2500, 9000, 44) * np.exp(-ti / 0.48) * 0.45
arr = sub * 0.95 + bloom_noise * 0.72 + shimmer_burst
arr /= np.max(np.abs(arr))
add(arr, a0, 0.82, 0.82)
# bright chimes arpeggio at arrival
for i, f0 in enumerate([587.33, 739.99, 880.0, 1174.66, 1479.98]):
    add(chime(f0, 1.5, 900 + i), a0 + i * 0.075, 0.085 / (1 + 0.25 * i), 0.09 / (1 + 0.25 * i), pan=(i - 2) * 0.2)
# warm flare afterglow
fm = np.clip((t - a0) / 0.35, 0, 1) * np.exp(-np.maximum(0, t - a0 - 0.4) / 1.5)
L += band_noise(N, 30, 95, 45) * fm * 0.20
R += band_noise(N, 32, 100, 46) * fm * 0.20

# ----------------------------------------------------------------------------
# 5. war drums (same cadence as Obelisk for tri-god consistency)
# ----------------------------------------------------------------------------
for fr, g in [(186, 0.5), (188, 0.36), (217, 0.46), (219, 0.32), (248, 0.52), (250, 0.38), (254, 0.48)]:
    dt = drum(0.65, 100 + rng.uniform(-8, 8), 42, 600 + fr, 0.5)
    add(dt, T(fr), g, g, pan=0.08 if fr % 2 else -0.08)

# ----------------------------------------------------------------------------
# 6. GOLDEN FLAME riser 8.43 -> 9.03 s (f254 -> f272)
# ----------------------------------------------------------------------------
r0, r1 = T(253), T(272)
nr = int((r1 - r0) * SR)
tr = np.arange(nr) / SR
rise_n = band_noise(nr, 320, 4500, 61) * (tr / tr[-1]) ** 3.0
rise_f = 62 * (2 ** (tr / tr[-1] * 3.0))
rise_s = np.sin(2 * np.pi * np.cumsum(rise_f) / SR) * (tr / tr[-1]) ** 2.2
riser = rise_n * 0.7 + rise_s * 0.5
riser[-int(0.015 * SR):] *= np.linspace(1, 0, int(0.015 * SR))
add(riser, r0, 0.5, 0.5)

# ----------------------------------------------------------------------------
# 7. GOLDEN BURST + roar at 9.03 s (f272), title braam at 9.50 s (f286)
# ----------------------------------------------------------------------------
b0 = T(272)
nb = int(2.8 * SR)
tb = np.arange(nb) / SR
sub_b = np.sin(2 * np.pi * np.cumsum(64 * np.exp(-tb / 0.5) + 26) / SR) * np.exp(-tb / 0.8)
blast = band_noise(nb, 70, 3200, 71) * np.exp(-tb / 0.30)
blast_hi = band_noise(nb, 1400, 7000, 72) * np.exp(-tb / 0.08) * 0.5
burst = sub_b + blast * 0.82 + blast_hi * 0.42
burst /= np.max(np.abs(burst))
add(burst, b0, 0.88, 0.88)
# ROAR (slightly behind the blast peak so it reads clearly)
add(roar(77), b0 + 0.02, 0.42, 0.42, pan=0.0)
# golden flame crackle
for k in range(30):
    ts = b0 + 0.05 + rng.random() * 1.3
    nn = int(0.18 * SR)
    tt = np.arange(nn) / SR
    rr = band_noise(nn, 600, 3800, 800 + k) * np.exp(-tt / 0.04)
    add(rr, ts, 0.08 + 0.09 * rng.random(), 0.08 + 0.09 * rng.random(), pan=rng.uniform(-0.7, 0.7))
# major chord stab (D major brass/choir)
stab = pad_chord([73.42, 110.0, 146.83, 185.0, 220.0, 293.66, 369.99], 2.2, 81)
ts2 = np.arange(len(stab)) / SR
stab_env = np.clip(ts2 / 0.03, 0, 1) * np.exp(-ts2 / 0.85)
add(stab * stab_env, b0 + 0.02, 0.25, 0.25)

# title braam at 9.50 s
tb0 = T(286)
bram = pad_chord([36.71, 73.42, 110.0, 146.83, 185.0], 2.5, 91)
tbr = np.arange(len(bram)) / SR
bram_env = np.clip(tbr / 0.05, 0, 1) * np.exp(-tbr / 0.78) * (1 + 0.15 * np.sin(2 * np.pi * 5.5 * tbr))
add(bram * bram_env, tb0, 0.34, 0.34)
nb2 = int(0.9 * SR)
tt2 = np.arange(nb2) / SR
boom2 = np.sin(2 * np.pi * np.cumsum(52 * np.exp(-tt2 / 0.25) + 29) / SR) * np.exp(-tt2 / 0.35)
add(boom2, tb0, 0.46, 0.46)
# golden shimmer halo over title
shim2 = np.zeros(int(2.2 * SR))
tsh = np.arange(len(shim2)) / SR
for f0 in [587.33, 880.0, 1174.66, 1479.98, 1760.0]:
    shim2 += np.sin(2 * np.pi * f0 * tsh + rng.uniform(0, 6)) * np.exp(-tsh / 0.7) * 0.22
add(shim2, T(284), 0.075, 0.085)

# ----------------------------------------------------------------------------
# 8. reverb, fades, normalize
# ----------------------------------------------------------------------------
irL = reverb_ir(101)
irR = reverb_ir(102)
Lw = fft_convolve(L, irL)[:N]
Rw = fft_convolve(R, irR)[:N]
L = L + 0.20 * Lw
R = R + 0.20 * Rw

fade_in = int(0.35 * SR)
fade_out = int(0.9 * SR)
L[:fade_in] *= np.linspace(0, 1, fade_in) ** 1.5
R[:fade_in] *= np.linspace(0, 1, fade_in) ** 1.5
L[-fade_out:] *= np.linspace(1, 0, fade_out) ** 1.5
R[-fade_out:] *= np.linspace(1, 0, fade_out) ** 1.5

peak = max(np.max(np.abs(L)), np.max(np.abs(R)))
L = L / peak * 0.92
R = R / peak * 0.92
rms = math.sqrt(float(np.mean(L ** 2 + R ** 2) / 2.0))
print("RMS", round(rms, 4), "PEAK", round(max(np.max(np.abs(L)), np.max(np.abs(R))), 3))

stereo = np.stack([L, R], axis=1)
pcm = np.int16(np.clip(stereo, -1, 1) * 32767)
with wave.open(OUT, "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes(pcm.tobytes())
print("WROTE", OUT)