"""Soundtrack: narration + a soft devotional drone/pad + gentle whooshes on cuts, all made with numpy (copyright-free)."""
import numpy as np
from voice import SR, write_wav

rng = np.random.default_rng(3)


def _tt(d): return np.arange(int(d * SR)) / SR


def drone(dur):
    t = _tt(dur)
    base = 110.0  # A2, tanpura-like: Sa, Pa, Sa'
    x = np.zeros_like(t)
    for f, g in [(base, 0.5), (base * 1.5, 0.28), (base * 2, 0.32), (base * 3, 0.08)]:
        trem = 1 + 0.25 * np.sin(2 * np.pi * (0.13 + f / 4000) * t)
        x += g * np.sin(2 * np.pi * f * t + 0.3 * np.sin(2 * np.pi * 0.07 * t)) * trem
    # slow pad chords that change every 8 s
    chords = [[220, 277.2, 329.6], [196, 246.9, 293.7], [174.6, 220, 261.6], [196, 246.9, 329.6]]
    pad = np.zeros_like(t)
    seglen = int(8 * SR)
    for k in range(0, len(t), seglen):
        c = chords[(k // seglen) % 4]; n = min(seglen, len(t) - k); tt = np.arange(n) / SR
        env = np.minimum(1, np.minimum(tt / 2.5, (n / SR - tt) / 2.5))
        pad[k:k + n] = sum(np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(2 * np.pi * 2 * f * tt) for f in c) * env * 0.12
    x = x * 0.16 + pad
    fade = np.minimum(1, np.minimum(t / 2.0, (dur - t) / 2.5))
    return x * fade


def whoosh(d=0.5):
    n = int(d * SR); x = rng.standard_normal(n)
    env = np.sin(np.linspace(0, np.pi, n)) ** 2
    # crude band-pass sweep by smoothing with a changing window
    out = np.convolve(x, np.ones(24) / 24, mode='same') - np.convolve(x, np.ones(200) / 200, mode='same')
    return out * env * 0.5


def bell(d=1.6):
    t = _tt(d)
    return sum(g * np.sin(2 * np.pi * f * t) for f, g in [(1318.5, 1), (2637, 0.3), (3520, 0.12)]) * np.exp(-t * 3) * 0.18


def mix(narr_wav_path, dur, cut_times, bell_times, out_path):
    import wave
    with wave.open(narr_wav_path) as w:
        v = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768
    n = int(dur * SR); v = np.pad(v, (0, max(0, n - len(v))))[:n]
    m = drone(dur)[:n]
    # duck the music under the voice
    envv = np.convolve(np.abs(v), np.ones(4800) / 4800, mode='same')
    duck = 1 - 0.55 * np.clip(envv * 18, 0, 1)
    x = v + m * duck * 0.55
    for t0 in cut_times:
        s = whoosh(); i = int(max(0, t0 - 0.25) * SR); x[i:i + len(s)] += s[:max(0, n - i)] * 0.35
    for t0 in bell_times:
        s = bell(); i = int(t0 * SR); x[i:i + len(s)] += s[:max(0, n - i)]
    x = x / max(1.0, np.abs(x).max() / 0.95)
    write_wav(out_path, x)
    return out_path
