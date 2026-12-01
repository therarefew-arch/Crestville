"""Synthesizes every sound in Tinker Row. No samples and no plugins: it's all built from physics.

The tap sounds use modal synthesis. A real object rings at a set of resonant
frequencies (its "modes"), and each one decays at its own rate. A keycap's "thock" is a
few low, heavily damped modes plus a short noise transient where the plastic bottoms
out. A hard "clack" is a few bright, fast-decaying modes. We excite a bank of
those modes with a shaped impulse, add the transient, add the release (the key coming
back up), then put the whole thing in a small room. Every sound has several takes with
randomised modes so repeated taps never sound identical.

Run:  python TinkerRow/audio/make_sounds.py      (needs numpy + scipy)
Output: TinkerRow/web/assets/sfx/*.wav
"""
import os
import wave

import numpy as np
from scipy import signal

SR = 44100
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, "..", "web", "assets", "sfx"))
os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(1234)


# ------------------------------------------------------------------ utils
def t_axis(dur, sr=SR):
    return np.arange(int(dur * sr)) / sr


def write(name, x, sr=SR, peak=0.89):
    x = np.asarray(x, dtype=np.float64)
    x = x - np.mean(x[: min(len(x), 64)]) * 0  # keep DC as is (modal sums are DC-free)
    m = np.max(np.abs(x)) or 1.0
    x = x / m * peak
    # 2 ms fade-out guard so nothing clicks at the end
    n = int(0.002 * sr)
    x[-n:] *= np.linspace(1, 0, n)
    pcm = (np.clip(x, -1, 1) * 32767).astype("<i2")
    with wave.open(os.path.join(OUT, name + ".wav"), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())


def pad(x, dur):
    n = int(dur * SR)
    if len(x) >= n:
        return x[:n]
    return np.concatenate([x, np.zeros(n - len(x))])


def mix_at(dst, src, at, gain=1.0):
    i = max(0, int(at * SR))
    end = min(len(dst), i + len(src))
    dst[i:end] += src[: end - i] * gain
    return dst


def bp(x, lo, hi, order=2):
    sos = signal.butter(order, [lo, hi], btype="band", fs=SR, output="sos")
    return signal.sosfilt(sos, x)


def lp(x, f, order=2, sr=SR):
    sos = signal.butter(order, f, btype="low", fs=sr, output="sos")
    return signal.sosfilt(sos, x)


def hp(x, f, order=2, sr=SR):
    sos = signal.butter(order, f, btype="high", fs=sr, output="sos")
    return signal.sosfilt(sos, x)


def modes(freqs, decays, amps, dur, attack=0.0004, jitter=0.0):
    """Bank of exponentially decaying sinusoids: the ring of a struck object."""
    t = t_axis(dur)
    out = np.zeros_like(t)
    for f, d, a in zip(freqs, decays, amps):
        f = f * (1 + rng.uniform(-jitter, jitter))
        ph = rng.uniform(0, 2 * np.pi)
        out += a * np.exp(-t / d) * np.sin(2 * np.pi * f * t + ph)
    env = 1 - np.exp(-t / attack)
    return out * env


def noise_burst(dur, decay, lo, hi, order=2):
    t = t_axis(dur)
    n = rng.standard_normal(len(t)) * np.exp(-t / decay)
    return bp(n, lo, hi, order)


def room(x, size=0.25, mix=0.12, damp=4500, pre=0.004):
    """Small workshop room: early reflections + a damped diffuse tail."""
    ir_len = int((size + 0.05) * SR)
    t = np.arange(ir_len) / SR
    ir = np.zeros(ir_len)
    ir[0] = 1.0
    for d, g in ((0.0061, 0.32), (0.0093, 0.25), (0.0137, 0.22), (0.0191, 0.16), (0.0263, 0.12)):
        ir[int((d + pre) * SR)] += g * rng.choice((-1, 1))
    tail = rng.standard_normal(ir_len) * np.exp(-t / (size / 6.9))
    tail = lp(tail, damp)
    tail[: int((pre + 0.01) * SR)] = 0
    tail /= np.sqrt(np.sum(tail ** 2)) + 1e-9  # unit energy, so `mix` is a true wet/dry ratio
    ir += tail * mix
    y = signal.fftconvolve(x, ir)[: len(x) + int(size * SR)]
    return y


# ------------------------------------------------------------------ taps (buttons, latches)
TAP_STYLES = {
    # low, damped body: the "thock" of a lubed keyboard with a heavy case
    "thock": dict(freqs=[165, 290, 470, 760, 1220, 2050], decays=[0.045, 0.03, 0.02, 0.013, 0.008, 0.004],
                  amps=[1.0, 0.8, 0.55, 0.35, 0.18, 0.08], tr=(1200, 4200, 0.0016, 0.22),
                  rel=0.5, rel_shift=1.18, room=0.10, lowpass=6500),
    # a bright, hard knock: plastic on a wooden desk
    "clack": dict(freqs=[620, 1040, 1730, 2650, 3900, 5600], decays=[0.03, 0.022, 0.015, 0.01, 0.006, 0.004],
                  amps=[0.7, 1.0, 0.8, 0.55, 0.3, 0.15], tr=(2500, 9000, 0.0009, 0.35),
                  rel=0.35, rel_shift=1.1, room=0.14, lowpass=12000),
    # glossy ceramic keycaps: glassier, rings a little longer
    "ceramic": dict(freqs=[1480, 2410, 3530, 4880, 6620], decays=[0.06, 0.045, 0.03, 0.02, 0.012],
                    amps=[1.0, 0.75, 0.55, 0.35, 0.2], tr=(3000, 11000, 0.0007, 0.3),
                    rel=0.3, rel_shift=1.05, room=0.16, lowpass=14000),
}


def keystroke(style, take, press=True, release=True, intensity=1.0):
    p = TAP_STYLES[style]
    dur = 0.32
    out = np.zeros(int(dur * SR))
    if press:
        body = modes(p["freqs"], p["decays"], p["amps"], 0.2, jitter=0.035)
        lo, hi, dec, g = p["tr"]
        tr = noise_burst(0.02, dec, lo, hi) * g * 6
        # a little "bottom-out" thump right under the body
        thump = modes([95 + rng.uniform(-8, 8)], [0.018], [0.5], 0.08)
        hit = pad(body, 0.2) + pad(tr, 0.2) + pad(thump, 0.2)
        mix_at(out, hit, 0.0, intensity)
    if release:
        f2 = [f * p["rel_shift"] for f in p["freqs"][1:]]
        rel = modes(f2, [d * 0.6 for d in p["decays"][1:]], p["amps"][1:], 0.12, jitter=0.05)
        lo, hi, dec, g = p["tr"]
        rel += pad(noise_burst(0.01, dec * 0.7, lo * 1.3, min(hi * 1.3, 18000)) * g * 3, 0.12)
        mix_at(out, rel, (0.075 + rng.uniform(-0.012, 0.015)) if press else 0.0, p["rel"] * intensity)
    out = lp(out, p["lowpass"])
    return room(out, 0.22, p["room"])[: int(0.4 * SR)]


def make_taps():
    for style in TAP_STYLES:
        for k in range(5):
            write(f"tap_{style}_{k}", keystroke(style, k))
            write(f"rel_{style}_{k}", keystroke(style, k, press=False))


# ------------------------------------------------------------------ match
MUSICBOX_RATIOS = [1.0, 2.756, 5.404, 8.933]   # free-free bar (music-box tine) partials


def tine(f0, dur=1.6, bright=1.0):
    t = t_axis(dur)
    out = np.zeros_like(t)
    for i, (r, a, d) in enumerate(zip(MUSICBOX_RATIOS, (1, 0.35 * bright, 0.12 * bright, 0.05 * bright), (0.9, 0.25, 0.09, 0.04))):
        out += a * np.exp(-t / d) * np.sin(2 * np.pi * f0 * r * t)
    out += 0.25 * np.exp(-t / 0.004) * rng.standard_normal(len(t)) * 0.2  # pluck noise
    return out * (1 - np.exp(-t / 0.0006))


def make_chimes():
    """Music-box chime ladder (pentatonic, never sour): each clean repair step climbs one note."""
    scale = [523.25, 587.33, 659.25, 783.99, 880.0, 1046.5, 1174.66, 1318.5]
    for k, f in enumerate(scale):
        out = np.zeros(int(1.4 * SR))
        mix_at(out, tine(f) + 0.5 * tine(f * 1.5, bright=0.6), 0.0, 0.55)
        write(f"chime_{k}", room(out, 0.5, 0.2)[: int(1.5 * SR)])


def make_clinks():
    """Parts dropping into the brass parts bin: a short, decaying run of metal clinks."""
    for k in range(3):
        out = np.zeros(int(0.7 * SR))
        at, amp = 0.0, 1.0
        for i in range(rng.integers(4, 7)):
            f = rng.uniform(2800, 5200)
            c = modes([f, f * 1.47, f * 2.31, f * 2.9], [0.05, 0.03, 0.015, 0.01], [1, 0.6, 0.4, 0.2], 0.2, jitter=0.02)
            mix_at(out, c, at, amp)
            at += rng.uniform(0.035, 0.09)
            amp *= rng.uniform(0.45, 0.7)
        write(f"clink_{k}", room(hp(out, 1500), 0.3, 0.15)[: int(0.9 * SR)])


def make_whoosh():
    t = t_axis(0.28)
    n = rng.standard_normal(len(t))
    env = np.sin(np.pi * np.clip(t / 0.28, 0, 1)) ** 2
    # sweep a band-pass from low to high
    out = np.zeros_like(n)
    for i, f in enumerate(np.geomspace(500, 3500, 14)):
        seg = (t >= i * 0.02) & (t < (i + 1) * 0.02 + 0.01)
        out += bp(n, f * 0.8, f * 1.25) * seg
    write("whoosh", lp(out * env, 6000) * 0.6)


def make_invalid():
    out = keystroke("thock", 2, release=False, intensity=1.0)
    t = t_axis(0.14)
    buzz = signal.sawtooth(2 * np.pi * 92 * t) * np.exp(-t / 0.05) * 0.25
    out = out[: int(0.3 * SR)]
    mix_at(out, lp(buzz, 900), 0.03, 1.0)
    write("invalid", out)


def make_ratchet():
    """Socket wrench: crisp pawl clicks."""
    out = np.zeros(int(0.65 * SR))
    for i in range(12):
        c = modes([3100, 4700, 7200], [0.012, 0.008, 0.004], [1, 0.7, 0.4], 0.05, jitter=0.03)
        c += pad(noise_burst(0.01, 0.0008, 4000, 12000) * 2, 0.05)
        mix_at(out, c, i * 0.042 + rng.uniform(-0.003, 0.003), 0.8 + 0.2 * rng.random())
    write("ratchet", room(out, 0.25, 0.12)[: int(0.8 * SR)])


def make_powerup():
    """A fixed core spinning up: a rising hum with a warm bloom on top."""
    dur = 1.1
    t = t_axis(dur)
    f = 90 + 330 * (1 - np.exp(-t / 0.35))
    ph = 2 * np.pi * np.cumsum(f) / SR
    hum = np.sin(ph) + 0.5 * np.sin(2 * ph) + 0.25 * np.sin(3 * ph) + 0.12 * signal.sawtooth(4 * ph)
    env = (1 - np.exp(-t / 0.08)) * np.exp(-np.maximum(t - 0.65, 0) / 0.18)
    out = lp(hum * env, 2500) * 0.5
    for i, fr in enumerate((523.25, 659.25, 783.99, 1046.5)):
        mix_at(out, tine(fr, 1.0) * 0.35, 0.45 + i * 0.06)
    write("powerup", room(out, 0.6, 0.2)[: int(1.6 * SR)])


def bell(f0, dur=2.5, partials=None):
    # church-bell style inharmonic partials (hum, prime, tierce, quint, nominal...)
    partials = partials or [(0.5, 0.6, 1.6), (1.0, 1.0, 1.2), (1.183, 0.7, 0.9), (1.506, 0.5, 0.7),
                            (2.0, 0.6, 0.6), (2.514, 0.3, 0.4), (2.662, 0.25, 0.35), (3.011, 0.2, 0.3), (4.166, 0.12, 0.2)]
    t = t_axis(dur)
    out = np.zeros_like(t)
    for r, a, d in partials:
        out += a * np.exp(-t / d) * np.sin(2 * np.pi * f0 * r * t + rng.uniform(0, 6.28))
    return out * (1 - np.exp(-t / 0.0008))


def make_doorbell():
    out = np.zeros(int(2.2 * SR))
    mix_at(out, bell(1318.5, 2.0), 0.0, 1.0)
    mix_at(out, bell(1318.5 * 1.002, 2.0), 0.16, 0.55)  # the clapper swinging back
    mix_at(out, bell(1318.5, 1.5), 0.33, 0.25)
    write("doorbell", room(out, 0.5, 0.25)[: int(2.4 * SR)])


def make_coins():
    out = np.zeros(int(1.2 * SR))
    at = 0.0
    for i in range(7):
        f = rng.uniform(3500, 6000)
        c = modes([f, f * 1.38, f * 2.04, f * 2.79], [0.18, 0.12, 0.07, 0.05], [1, 0.7, 0.4, 0.25], 0.4, jitter=0.01)
        mix_at(out, c, at, 0.9 ** i)
        at += rng.uniform(0.03, 0.085)
    mix_at(out, bell(2093.0, 0.9) * 0.35, 0.0)
    mix_at(out, bell(2637.0, 0.9) * 0.3, 0.09)
    write("coins", room(out, 0.45, 0.2)[: int(1.4 * SR)])


def make_button():
    """Chunky UI button: a lower, heavier keystroke."""
    p = dict(TAP_STYLES["thock"])
    for k in range(3):
        out = keystroke("thock", k, intensity=1.0)
        out = lp(out, 4000)
        write(f"button_{k}", out)


def make_fanfare():
    """Repair complete: a little music-box run over a soft bell chord."""
    out = np.zeros(int(2.8 * SR))
    notes = [523.25, 659.25, 783.99, 1046.5, 987.77, 1046.5, 1318.5]
    for i, f in enumerate(notes):
        mix_at(out, tine(f, 1.6) * 0.6, i * 0.085)
    for f in (261.63, 329.63, 392.0):
        mix_at(out, bell(f * 2, 2.4) * 0.18, 0.6)
    write("fanfare", room(out, 0.9, 0.3)[: int(3.0 * SR)])


def make_steam():
    t = t_axis(0.6)
    n = rng.standard_normal(len(t))
    env = (1 - np.exp(-t / 0.02)) * np.exp(-t / 0.22)
    write("steam", hp(lp(n, 7000), 1800) * env * 0.5)


def make_page():
    t = t_axis(0.25)
    n = rng.standard_normal(len(t)) * (np.sin(np.pi * t / 0.25) ** 3)
    write("page", bp(n, 1500, 7000) * 0.4)


# ------------------------------------------------------------------ repair actions
def make_ticks():
    """One pawl click of a ratchet screwdriver: bright click on a small low body."""
    for k in range(6):
        c = modes([2900 * (1 + 0.04 * k), 4500, 6900], [0.01, 0.007, 0.004], [1, 0.6, 0.35], 0.06, jitter=0.04)
        c += pad(noise_burst(0.01, 0.0006, 3500, 12000) * 1.6, 0.06)
        c += modes([420, 760], [0.012, 0.008], [0.6, 0.3], 0.06, jitter=0.05)
        write(f"tick_{k}", room(c, 0.15, 0.08)[: int(0.2 * SR)])


def make_pop():
    t = t_axis(0.06)
    f = 500 + 1300 * (t / 0.06)
    blip = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.02) * 0.5
    out = np.zeros(int(0.3 * SR))
    mix_at(out, blip, 0.0)
    mix_at(out, keystroke("clack", 2, release=False)[: int(0.15 * SR)], 0.0, 0.5)
    write("pop", room(out, 0.2, 0.1)[: int(0.35 * SR)])


def make_screw_drop():
    for k in range(3):
        out = np.zeros(int(0.6 * SR))
        at, amp = 0.0, 1.0
        for i in range(3):
            f = rng.uniform(1900, 3200)
            c = modes([f, f * 1.52, f * 2.7], [0.06, 0.035, 0.02], [1, 0.5, 0.3], 0.2, jitter=0.02)
            mix_at(out, c, at, amp)
            at += 0.11 * (0.6 ** i) + rng.uniform(0, 0.02)
            amp *= 0.45
        write(f"drop_{k}", room(out, 0.25, 0.1)[: int(0.7 * SR)])


def make_hatch():
    # lift: a short metal-on-metal scrape with a plate ring
    t = t_axis(0.35)
    n = rng.standard_normal(len(t)) * np.sin(np.pi * t / 0.35) ** 2
    scr = bp(n, 1200, 3200) * 0.35
    ring = modes([880, 1335, 2040], [0.25, 0.18, 0.1], [0.4, 0.3, 0.15], 0.35)
    write("hatch_lift", room(scr + ring * 0.5, 0.3, 0.12))
    # place: heavy clunk
    out = modes([118, 205, 372, 905, 1360], [0.06, 0.05, 0.035, 0.12, 0.08], [1, 0.8, 0.5, 0.25, 0.15], 0.5)
    out += pad(noise_burst(0.02, 0.002, 800, 5000) * 1.5, 0.5)
    write("hatch_place", room(out, 0.3, 0.12))


def make_pull():
    """A stuck part coming free: rising suction then a pop."""
    dur = 0.32
    t = t_axis(dur)
    n = rng.standard_normal(len(t))
    out = np.zeros_like(t)
    for i, f in enumerate(np.geomspace(250, 1400, 10)):
        seg = (t >= i * 0.022) & (t < (i + 1) * 0.022 + 0.01)
        out += bp(n, f * 0.85, f * 1.2) * seg
    out *= np.minimum(1, t / 0.05) * 0.6
    thump = modes([140, 260], [0.04, 0.03], [1, 0.5], 0.15)
    mix_at(out, thump, 0.22, 0.9)
    write("pull", room(out, 0.25, 0.1))


def make_seat():
    """New part snapping home: a heavy thock, then the two clips latching."""
    for k in range(3):
        out = np.zeros(int(0.5 * SR))
        mix_at(out, keystroke("thock", k, release=False), 0.0, 1.0)
        mix_at(out, keystroke("clack", k + 1, release=False)[: int(0.1 * SR)], 0.0, 0.35)
        for j, d in enumerate((0.045, 0.058)):
            latch = modes([3300 + 200 * j, 5200], [0.008, 0.005], [1, 0.5], 0.04, jitter=0.03)
            latch += pad(noise_burst(0.01, 0.0005, 4000, 12000), 0.04)
            mix_at(out, latch, d + rng.uniform(-0.004, 0.004), 0.45)
        write(f"seat_{k}", room(out, 0.25, 0.12)[: int(0.6 * SR)])


def make_static():
    """Scanner crackle, a seamless 2 s loop. The game rides its volume."""
    n = int(2.0 * SR)
    out = bp(rng.standard_normal(n + SR // 4), 2500, 7000) * 0.15
    for i in range(260):
        at = rng.integers(0, n)
        L = rng.integers(20, 220)
        burst = rng.standard_normal(L) * np.exp(-np.arange(L) / (L / 3)) * rng.uniform(0.2, 1.0)
        out[at:at + L] += burst
    out = bp(out, 900, 9000)
    fade = np.linspace(0, 1, SR // 4)
    loop = out[:n].copy()
    loop[: SR // 4] = loop[: SR // 4] * fade + out[n:n + SR // 4] * (1 - fade)
    write("static", loop, peak=0.6)


def make_lock():
    out = np.zeros(int(0.5 * SR))
    for i, f in enumerate((1318.5, 1760.0)):
        t = t_axis(0.09)
        b = (np.sin(2 * np.pi * f * t) + 0.25 * signal.square(2 * np.pi * f * t)) * np.minimum(1, t / 0.003) * np.exp(-t / 0.05)
        mix_at(out, b, i * 0.1, 0.5)
    write("lock", room(out, 0.3, 0.15))


def make_toggle():
    out = np.zeros(int(0.5 * SR))
    mix_at(out, modes([180, 320, 610], [0.05, 0.04, 0.02], [1, 0.7, 0.3], 0.3), 0.0)
    mix_at(out, pad(noise_burst(0.015, 0.001, 2000, 9000) * 1.8, 0.3), 0.0)
    mix_at(out, modes([2200, 3500], [0.12, 0.06], [0.25, 0.12], 0.3), 0.004)  # spring
    write("toggle", room(out, 0.25, 0.12))


def make_spark():
    out = np.zeros(int(0.35 * SR))
    for i in range(30):
        at = rng.uniform(0, 0.25) ** 1.4
        L = int(rng.integers(30, 300))
        burst = rng.standard_normal(L) * np.exp(-np.arange(L) / (L / 4))
        mix_at(out, hp(burst, 3000) if L > 30 else burst, at, rng.uniform(0.3, 1.0))
    write("spark", room(out, 0.2, 0.1))


# ------------------------------------------------------------------ ambience & music
AMB_SR = 22050


def make_rain(dur=16.0):
    sr = AMB_SR
    n = int(dur * sr)
    white = rng.standard_normal(n + sr)
    # pinkish base: gentle hiss on the window
    b = signal.butter(1, 900, "low", fs=sr, output="sos")
    base = signal.sosfilt(b, white) * 0.5 + signal.sosfilt(signal.butter(2, [2000, 7000], "band", fs=sr, output="sos"), white) * 0.08
    # distant rumble of the street
    rumble = signal.sosfilt(signal.butter(2, 120, "low", fs=sr, output="sos"), rng.standard_normal(n + sr)) * 2.2
    out = base + rumble
    # individual drops tapping the glass and the awning
    for i in range(int(dur * 38)):
        at = rng.integers(0, n + sr - 2000)
        f = rng.uniform(1800, 6500)
        L = 600
        tt = np.arange(L) / sr
        drop = np.sin(2 * np.pi * f * tt) * np.exp(-tt / rng.uniform(0.002, 0.008)) * rng.uniform(0.02, 0.15)
        out[at:at + L] += drop
    # seamless loop: crossfade the extra second back onto the start
    fade = np.linspace(0, 1, sr)
    loop = out[:n].copy()
    loop[:sr] = loop[:sr] * fade + out[n:n + sr] * (1 - fade)
    write_amb("rain", loop, sr)


def write_amb(name, x, sr, peak=0.7):
    m = np.max(np.abs(x)) or 1
    x = x / m * peak
    pcm = (np.clip(x, -1, 1) * 32767).astype("<i2")
    with wave.open(os.path.join(OUT, name + ".wav"), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())


def epiano(f, dur, vel=1.0, sr=AMB_SR):
    """Two-operator FM electric piano (tine + tone bar), the warm bar-room sound."""
    t = np.arange(int(dur * sr)) / sr
    mod_env = np.exp(-t / 0.25) * 2.2 * vel
    mod = np.sin(2 * np.pi * f * 1.0 * t) * mod_env
    car = np.sin(2 * np.pi * f * t + mod)
    tine_ = np.sin(2 * np.pi * f * 14.0 * t) * np.exp(-t / 0.01) * 0.15 * vel
    env = np.exp(-t / 1.6) * (1 - np.exp(-t / 0.003))
    rel = np.clip((dur - t) / 0.08, 0, 1)
    return (car + tine_) * env * rel * vel


def make_music():
    """Slow jazz loop in F: ii-V-I-vi with walking bass and brushes. 16 bars at 72 bpm."""
    sr = AMB_SR
    bpm = 72
    beat = 60 / bpm
    bars = 16
    n = int(bars * 4 * beat * sr)
    out = np.zeros(n + sr * 3)
    mid = lambda m: 440 * 2 ** ((m - 69) / 12)
    # chord voicings (MIDI), rootless-ish
    prog = [
        ([55, 58, 62, 65], 43), ([53, 57, 60, 64], 48), ([52, 57, 60, 64], 41), ([50, 53, 57, 60], 50),   # Gm9 C13 Fmaj9 Dm9
        ([55, 58, 62, 65], 43), ([53, 57, 60, 64], 48), ([52, 57, 60, 64], 41), ([53, 56, 60, 63], 46),   # ... Bbm6
        ([53, 57, 60, 64], 46), ([51, 56, 60, 62], 51), ([52, 57, 60, 64], 41), ([50, 54, 57, 60], 50),   # Bbmaj7 Eb9 Fmaj9 D7b9
        ([55, 58, 62, 65], 43), ([53, 57, 60, 64], 48), ([52, 57, 60, 65], 41), ([53, 57, 60, 64], 48),
    ]
    for b, (voicing, root) in enumerate(prog):
        t0 = b * 4 * beat
        # comp: hit on 1 and the "and" of 2, swung
        for hit, vel, L in ((0.0, 0.9, 1.4), (1.66, 0.6, 0.8), (3.33, 0.45, 0.5)):
            if hit > 0 and rng.random() < 0.35:
                continue
            for i, m in enumerate(voicing):
                s = epiano(mid(m), L * beat + 0.3, vel * 0.22)
                mix_at_sr(out, s, t0 + hit * beat + i * 0.008, sr)
        # walking bass: root, 3rd/5th, approach
        steps = [root, root + 7, root + 4 if b % 2 else root + 3, root - 1 + (2 if b % 3 == 0 else 0)]
        for k, m in enumerate(steps):
            f = mid(m)
            L = int(beat * 0.95 * sr)
            tt = np.arange(L) / sr
            s = (np.sin(2 * np.pi * f * tt) + 0.35 * np.sin(4 * np.pi * f * tt) + 0.1 * np.sin(6 * np.pi * f * tt))
            s *= np.exp(-tt / 0.5) * (1 - np.exp(-tt / 0.004)) * 0.35
            mix_at_sr(out, s, t0 + k * beat, sr)
        # brushes: swirl on every beat, a tap on 2 and 4
        for k in range(4):
            L = int(beat * sr)
            tt = np.arange(L) / sr
            sw = rng.standard_normal(L) * np.sin(np.pi * tt / (beat)) ** 2 * 0.025
            mix_at_sr(out, bp(sw, 2500, 8000, 1) if sr > 16000 else sw, t0 + k * beat, sr)
            if k in (1, 3):
                tap = rng.standard_normal(int(0.08 * sr)) * np.exp(-np.arange(int(0.08 * sr)) / sr / 0.02) * 0.07
                mix_at_sr(out, signal.sosfilt(signal.butter(2, [1500, 7000], "band", fs=sr, output="sos"), tap), t0 + (k + 0.02) * beat, sr)
    # wrap the tail back to the start so the loop is seamless
    tail = out[n:]
    out = out[:n]
    out[: len(tail)] += tail
    # soft room
    ir = rng.standard_normal(int(1.2 * sr)) * np.exp(-np.arange(int(1.2 * sr)) / sr / 0.25)
    ir = signal.sosfilt(signal.butter(1, 3000, "low", fs=sr, output="sos"), ir)
    ir *= 0.35 / np.sqrt(np.sum(ir ** 2))
    ir[0] = 1
    wet = signal.fftconvolve(out, ir)
    wrapped = wet[:n].copy()
    wrapped[: len(wet) - n] += wet[n:]
    write_amb("music", lp(wrapped, 7000, sr=sr), sr, 0.6)


def mix_at_sr(dst, src, at, sr):
    i = int(at * sr)
    end = min(len(dst), i + len(src))
    if i < len(dst):
        dst[i:end] += src[: end - i]


if __name__ == "__main__":
    make_taps(); make_chimes(); make_clinks(); make_whoosh(); make_invalid()
    make_ratchet(); make_powerup(); make_doorbell(); make_coins(); make_button()
    make_fanfare(); make_steam(); make_page()
    make_ticks(); make_pop(); make_screw_drop(); make_hatch(); make_pull(); make_seat()
    make_static(); make_lock(); make_toggle(); make_spark()
    make_rain(); make_music()
    print("wrote", len(os.listdir(OUT)), "files to", OUT)
