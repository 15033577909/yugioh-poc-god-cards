"""Procedural sound design for the Obelisk cinematic (12 s, 48 kHz stereo WAV)."""
import math
import os
import wave
import numpy as np

SR = 48000
DUR = 12.0
N = int(SR * DUR)
t = np.arange(N) / SR
OUT = r"C:\Yu-Gi-Oh! Power of Chaos 20th Anniversary\slifer_model\cinematic\obelisk\slifer_model_obelisk_audio.wav"
OUT = OUT.replace("slifer_model_obelisk_audio.wav", "obelisk_cinematic_audio.wav")
rng = np.random.default_rng(20261230)
L = np.zeros(N)
R = np.zeros(N)

# frame -> second helper (frame 1 = t 0, 30 fps)
def T(f):
    return (f - 1) / 30.0

THUNDER = [(12, 0.8), (38, 1.0), (66, 0.9), (96, 0.85), (124, 1.0), (150, 0.95), (166, 1.25),
           (190, 0.9), (224, 1.0), (252, 0.9), (268, 1.2), (274, 1.5), (284, 1.25),
           (298, 1.05), (312, 0.95), (336, 0.8)]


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


def reverb_ir(seed, length=2.0, decay=0.55):
    r = np.random.default_rng(seed)
    n = int(length * SR)
    tt = np.arange(n) / SR
    ir = r.standard_normal(n) * np.exp(-tt / decay)
    # soften highs
    X = np.fft.rfft(ir)
    f = np.fft.rfftfreq(n, 1.0 / SR)
    X *= 1.0 / (1.0 + (f / 2600.0) ** 2)
    ir = np.fft.irfft(X, n)
    ir[: int(0.012 * SR)] *= np.linspace(0, 1, int(0.012 * SR))
    return ir / (np.max(np.abs(ir)) + 1e-9)


def pad_chord(freqs, dur, seed):
    n = int(dur * SR)
    tt = np.arange(n) / SR
    r = np.random.default_rng(seed)
    out = np.zeros(n)
    for i, f0 in enumerate(freqs):
        det = 1.0 + r.uniform(-0.004, 0.004)
        vib = 1.0 + 0.0025 * np.sin(2 * np.pi * r.uniform(0.13, 0.27) * tt + r.uniform(0, 6))
        ph = 2 * np.pi * np.cumsum(f0 * det * vib) / SR
        # soft saw-ish harmonic stack (brass/choir like)
        s = np.zeros(n)
        for k in range(1, 7):
            s += np.sin(k * ph + r.uniform(0, 6)) * (1.0 / (k ** 1.35))
        out += s * r.uniform(0.6, 1.0)
    return out / (np.max(np.abs(out)) + 1e-9)


def thunder(dur, strength, seed):
    n = int(dur * SR)
    tt = np.arange(n) / SR
    a = band_noise(n, 35, 380, seed) * np.exp(-tt / (0.55 + 0.25 * rng.random()))
    b = band_noise(n, 900, 5200, seed + 1) * np.exp(-tt / 0.045) * 0.45
    # low rolling thump
    f0 = 52 + 18 * rng.random()
    sweep = f0 * np.exp(-tt / 0.25) + 22
    sub = np.sin(2 * np.pi * np.cumsum(sweep) / SR) * np.exp(-tt / 0.32)
    sig = (a + b * 0.7 + sub * 0.9) * (0.55 + 0.45 * strength)
    return sig / (np.max(np.abs(sig)) + 1e-9)


def drum(dur=0.55, f_hi=105.0, f_lo=42.0, seed=1, thud=0.5):
    n = int(dur * SR)
    tt = np.arange(n) / SR
    f = f_hi * np.exp(-tt / 0.06) + f_lo
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-tt / 0.19)
    body += 0.35 * np.sin(2 * np.pi * np.cumsum(f * 1.52) / SR) * np.exp(-tt / 0.10)
    click = band_noise(n, 180, 1800, seed) * np.exp(-tt / 0.028) * thud * 0.6
    sig = body + click
    return sig / (np.max(np.abs(sig)) + 1e-9)


# ----------------------------------------------------------------------------
# 1. ambient wind + deep earth rumble
# ----------------------------------------------------------------------------
wind_l = band_noise(N, 90, 520, 11) * (0.45 + 0.25 * np.sin(2 * np.pi * 0.09 * t) + 0.18 * np.sin(2 * np.pi * 0.23 * t + 1.2))
wind_r = band_noise(N, 95, 560, 12) * (0.45 + 0.25 * np.sin(2 * np.pi * 0.08 * t + 0.7) + 0.18 * np.sin(2 * np.pi * 0.21 * t + 2.1))
L += wind_l * 0.085
R += wind_r * 0.085

rumble = band_noise(N, 24, 75, 13) * (0.65 + 0.35 * np.sin(2 * np.pi * 0.11 * t + 0.5))
L += rumble * 0.16
R += rumble * 0.16

# ----------------------------------------------------------------------------
# 2. D-minor dark drone + choir pad swells
# ----------------------------------------------------------------------------
pad_lo = pad_chord([36.71, 73.42, 110.0], DUR, 21)
pad_hi = pad_chord([146.83, 174.61, 220.0, 293.66], DUR, 22)
swell = np.clip(t / 2.2, 0, 1) * (0.55 + 0.45 * np.sin(2 * np.pi * t / 11.0 - 1.2) ** 2)
# lift during burst
burst_sw = 0.55 + 0.85 * (1 / (1 + np.exp(-(t - 9.1) * 7))) * (1 / (1 + np.exp((t - 10.2) * 2.5)))
pad_lo2 = pad_chord([73.42, 146.83, 220.0, 349.23], DUR, 23)
L += (pad_lo * 0.16 + pad_hi * 0.10 * swell + pad_lo2 * 0.10 * burst_sw)
R += (pad_lo * 0.15 + pad_hi * 0.12 * swell + pad_lo2 * 0.11 * burst_sw)

# ----------------------------------------------------------------------------
# 3. thunder cracks
# ----------------------------------------------------------------------------
for i, (fr, st) in enumerate(THUNDER):
    dur = 0.9 + 0.9 * rng.random()
    sig = thunder(dur, st, 300 + i * 17)
    pan = rng.uniform(-0.5, 0.5)
    add(sig, max(0.0, T(fr) - 0.03), 0.24 * st, 0.24 * st, pan=pan)

# ----------------------------------------------------------------------------
# 4. descent whoosh (2.0s -> 5.5s) + landing impact at 5.53s (f166)
# ----------------------------------------------------------------------------
d0 = T(58)
d1 = T(166)
nd = int((d1 - d0) * SR)
td = np.arange(nd) / SR
whoosh = band_noise(nd, 140, 1200, 41) * (0.25 + 0.75 * (td / td[-1]) ** 2.2)
# downward pitch sweep (air splitting)
sw_f = 260 * np.exp(-td / 1.8) + 38
sweep_sig = np.sin(2 * np.pi * np.cumsum(sw_f) / SR) * (0.3 + 0.7 * (td / td[-1]) ** 1.6) * 0.35
fall = whoosh * 0.34 + sweep_sig * 0.3
add(fall, d0, 0.9, 0.9, pan=-0.1)

# landing BOOM
n_imp = int(1.7 * SR)
ti = np.arange(n_imp) / SR
sub_f = 78 * np.exp(-ti / 0.35) + 24
sub = np.sin(2 * np.pi * np.cumsum(sub_f) / SR) * np.exp(-ti / 0.65)
crash = band_noise(n_imp, 70, 2600, 43) * np.exp(-ti / 0.22) * 0.8
crack = band_noise(n_imp, 1500, 7000, 44) * np.exp(-ti / 0.05) * 0.5
imp = sub + crash + crack
imp = imp / np.max(np.abs(imp))
add(imp, d1, 0.95, 0.95)
# debris rattle after landing
for k in range(22):
    ts = d1 + 0.10 + rng.random() * 0.95
    nn = int(0.16 * SR)
    tt = np.arange(nn) / SR
    rr = band_noise(nn, 240, 1400 + rng.random() * 1800, 500 + k) * np.exp(-tt / 0.03)
    add(rr, ts, 0.10 + 0.12 * rng.random(), 0.10 + 0.12 * rng.random(), pan=rng.uniform(-0.6, 0.6))
# extended ground rumble after quake
qm = np.clip((t - d1) / 0.4, 0, 1) * np.exp(-np.maximum(0, t - d1 - 0.5) / 1.4)
L += band_noise(N, 22, 62, 45) * qm * 0.34
R += band_noise(N, 24, 66, 46) * qm * 0.34

# ----------------------------------------------------------------------------
# 5. war drums
# ----------------------------------------------------------------------------
for fr, g in [(186, 0.55), (188, 0.4), (217, 0.5), (219, 0.35), (248, 0.55), (250, 0.4), (254, 0.5)]:
    dt = drum(0.65, 102 + rng.uniform(-8, 8), 40, 600 + fr, 0.55)
    add(dt, T(fr), g, g, pan=0.08 if fr % 2 else -0.08)

# ----------------------------------------------------------------------------
# 6. SOUL ENERGY MAX riser 8.45 -> 9.07s (f254 -> f272)
# ----------------------------------------------------------------------------
r0, r1 = T(253), T(272)
nr = int((r1 - r0) * SR)
tr = np.arange(nr) / SR
rise_n = band_noise(nr, 300, 4200, 61) * (tr / tr[-1]) ** 3.0
rise_f = 55 * (2 ** (tr / tr[-1] * 3.2))
rise_s = np.sin(2 * np.pi * np.cumsum(rise_f) / SR) * (tr / tr[-1]) ** 2.2
riser = (rise_n * 0.7 + rise_s * 0.55)
riser[-int(0.015 * SR):] *= np.linspace(1, 0, int(0.015 * SR))
add(riser, r0, 0.55, 0.55, pan=0.0)

# ----------------------------------------------------------------------------
# 7. SOUL ENERGY MAX burst at 9.07s (f272) + title braam at 9.50s
# ----------------------------------------------------------------------------
b0 = T(272)
nb = int(2.6 * SR)
tb = np.arange(nb) / SR
sub_b = np.sin(2 * np.pi * np.cumsum(60 * np.exp(-tb / 0.5) + 23) / SR) * np.exp(-tb / 0.75)
blast = band_noise(nb, 60, 2800, 71) * np.exp(-tb / 0.28)
blast_hi = band_noise(nb, 1200, 6500, 72) * np.exp(-tb / 0.07) * 0.5
burst = sub_b * 1.0 + blast * 0.85 + blast_hi * 0.45
burst /= np.max(np.abs(burst))
add(burst, b0, 0.95, 0.95)
# stone shatter crackles during burst
for k in range(34):
    ts = b0 + 0.04 + rng.random() * 1.25
    nn = int(0.2 * SR)
    tt = np.arange(nn) / SR
    rr = band_noise(nn, 200, 1300 + rng.random() * 2200, 800 + k) * np.exp(-tt / 0.035)
    add(rr, ts, 0.12 + 0.14 * rng.random(), 0.12 + 0.14 * rng.random(), pan=rng.uniform(-0.7, 0.7))
# power chord stab (D minor brass/choir)
stab = pad_chord([73.42, 110.0, 146.83, 174.61, 220.0, 293.66], 2.2, 81)
ns = len(stab)
ts2 = np.arange(ns) / SR
stab_env = np.clip(ts2 / 0.03, 0, 1) * np.exp(-ts2 / 0.85)
add(stab * stab_env, b0 + 0.02, 0.26, 0.26)

# title braam at 9.50s
tb0 = T(286)  # 9.50 s
bram = pad_chord([36.71, 73.42, 110.0, 146.83], 2.4, 91)
nbr = len(bram)
tbr = np.arange(nbr) / SR
bram_env = np.clip(tbr / 0.05, 0, 1) * np.exp(-tbr / 0.75) * (1 + 0.15 * np.sin(2 * np.pi * 5.5 * tbr))
add(bram * bram_env, tb0, 0.34, 0.34)
nb2 = int(0.9 * SR)
tt2 = np.arange(nb2) / SR
boom2 = np.sin(2 * np.pi * np.cumsum(50 * np.exp(-tt2 / 0.25) + 28) / SR) * np.exp(-tt2 / 0.35)
add(boom2, tb0, 0.5, 0.5)
# metallic shimmer / choir halo over title
shim = np.zeros(int(2.0 * SR))
tsh = np.arange(len(shim)) / SR
for f0 in [587.33, 880.0, 1174.66, 1760.0]:
    shim += np.sin(2 * np.pi * f0 * tsh + rng.uniform(0, 6)) * np.exp(-tsh / 0.6) * 0.25
add(shim, T(284), 0.08, 0.09)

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
os.makedirs(os.path.dirname(OUT), exist_ok=True)
with wave.open(OUT, "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes(pcm.tobytes())
print("WROTE", OUT)