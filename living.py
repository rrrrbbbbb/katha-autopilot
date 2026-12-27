"""'Living painting' motion for one still picture, from its depth map (near = 1, far = 0).

- camera drifts through the scene in 3D: near parts move more than the far background
- the main figure breathes and sways a little; cloth and hair edges flutter
- far parts (sky, water) shimmer gently; the figure glows softly
- per-scene particles picked from the picture's prompt: embers, stars, petals, mist, light rays
Everything is one remap per frame from a quarter-size displacement field, so it stays fast on a 2-core CPU.
"""
import math
import numpy as np
import cv2

KINDS = {
    'embers': ('fire', 'flame', 'yagna', 'havan', 'lamp', 'diya', 'burn', 'torch', 'battle', 'war', 'arrow', 'weapon', 'anger', 'rage', 'demon', 'asura'),
    'stars': ('night', 'moon', 'star', 'cosmic', 'cosmos', 'universe', 'galaxy', 'heaven', 'sky'),
    'petals': ('garden', 'flower', 'lotus', 'forest', 'tree', 'blossom', 'wedding', 'tulsi', 'village', 'ashram', 'meadow'),
    'mist': ('ocean', 'sea', 'river', 'water', 'rain', 'wave', 'mountain', 'himalaya', 'snow', 'cloud', 'storm', 'cave', 'smoke', 'kailash'),
    'rays': ('divine form', 'divine light', 'halo', 'radiant', 'blessing', 'appears', 'appeared', 'emerging', 'manifest', 'heavenly light', 'golden light', 'rays of light'),
}


def kinds_for(text):
    t = (text or '').lower()
    ks = [k for k, words in KINDS.items() if any(w in t for w in words)]
    return ks[:3] or ['petals']


def _smooth(a, lo, hi):
    x = np.clip((a - lo) / (hi - lo), 0, 1); return x * x * (3 - 2 * x)


class Scene:
    def __init__(self, W, H, kinds, seed=0):
        self.W, self.H, self.kinds = W, H, kinds
        self.w4, self.h4 = W // 4, H // 4
        self.gx4, self.gy4 = np.meshgrid(np.arange(self.w4, dtype=np.float32), np.arange(self.h4, dtype=np.float32))
        rng = np.random.default_rng(seed)
        self.emb = [(rng.random(), rng.random(), 0.05 + rng.random() * 0.08, rng.random() * 6.28, 2 + rng.random() * 3.5) for _ in range(46)]
        self.stars = [(rng.random(), rng.random() * 0.45, rng.random() * 6.28, 0.8 + rng.random() * 1.8, 1 + rng.random() * 2) for _ in range(70)]
        self.pet = [(rng.random(), rng.random(), 0.035 + rng.random() * 0.04, rng.random() * 6.28, 9 + rng.random() * 9,
                     [(255, 150, 170), (255, 178, 60), (255, 120, 90), (250, 210, 220)][int(rng.integers(0, 4))]) for _ in range(20)]
        self.mist = [(rng.random(), 0.55 + rng.random() * 0.4, 0.008 + rng.random() * 0.012, 180 + rng.random() * 220) for _ in range(7)]
        if 'rays' in kinds:   # soft beams from the top centre, drawn once
            r = np.zeros((H // 4, W // 4), np.float32); cx, n = W // 8, 9
            for i in range(n):
                a = math.radians(-50 + 100 * i / (n - 1) + rng.random() * 6)
                x2, y2 = int(cx + math.sin(a) * H), int(math.cos(a) * H)
                cv2.line(r, (cx, -10), (x2, y2), 0.5 + rng.random() * 0.5, int(6 + rng.random() * 10))
            r = cv2.GaussianBlur(r, (0, 0), 9) * np.clip(1 - np.linspace(0, 1, H // 4)[:, None] * 1.25, 0, 1)
            self.rays = cv2.resize(r, (W, H))[..., None] * np.array([255, 225, 160], np.float32)

    def warp(self, f, dm, t, k, direction, gx, gy):
        """f: frame (H, W, 3) float32 of the current camera window; dm: its depth (H, W) 0..1; k: shot progress 0..1."""
        W, H = self.W, self.H
        d4 = cv2.resize(dm, (self.w4, self.h4), interpolation=cv2.INTER_AREA)
        near = _smooth(d4, 0.55, 0.85); far = 1 - _smooth(d4, 0.12, 0.38)
        x, y = self.gx4, self.gy4
        base = self.h4 * 0.92   # figures stand on the lower part of the frame
        breath = math.sin(2 * math.pi * t / 3.4)
        sway = math.sin(2 * math.pi * t / 5.3 + 0.7)
        rise = np.clip((base - y) / self.h4, 0, 1)
        edge = near * (1 - near) * 4
        # camera through the scene (in quarter-size pixels)
        side = direction * 13 * (k - 0.5); push = 0.06 * k
        dx = -d4 * side - (x - self.w4 / 2) * d4 * push
        dy = -(y - self.h4 * 0.55) * d4 * push
        # breathing (vertical stretch about the feet), sway (more at the top), flutter at the figure's edges
        dy += (y - base) * 0.011 * breath * near
        dx += 1.6 * sway * near * rise
        dx += 0.6 * np.sin(y / 5 + t * 3.1) * edge
        dy += 0.4 * np.sin(x / 6 + t * 2.3) * edge
        # far parts (sky, water) shimmer
        dx += 0.25 * np.sin(y / 9 + t * 1.1) * far
        dy += 0.35 * np.sin(x / 7 + t * 1.4) * far
        mx = gx + cv2.resize(dx * 4, (W, H)); my = gy + cv2.resize(dy * 4, (W, H))
        f = cv2.remap(f, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        # soft glow that pulses on the main figure
        g = cv2.resize(cv2.GaussianBlur(near, (0, 0), 6), (W, H))[..., None]
        f *= 1 + 0.06 * (0.5 + 0.5 * math.sin(2 * math.pi * t / 3.4)) * g
        return f

    def effects(self, f, t, a=1.0):
        W, H = self.W, self.H
        if 'rays' in self.kinds:
            f += self.rays * (0.10 + 0.05 * math.sin(t * 0.9)) * a
        if 'stars' in self.kinds:
            for (x0, y0, ph, sp, r) in self.stars:
                b = (0.5 + 0.5 * math.sin(t * sp + ph)) ** 3 * a
                _add_glow(f, x0 * W, y0 * H, r * 2.2, (255, 248, 225), b)
        if 'embers' in self.kinds:
            for (x0, y0, sp, ph, r) in self.emb:
                yy = (1 - ((y0 + t * sp) % 1.0)) * (H + 60) - 30
                xx = x0 * W + math.sin(t * 2.1 + ph) * 24
                life = math.sin(math.pi * ((y0 + t * sp) % 1.0))
                _add_glow(f, xx, yy, r * 2.2, (255, 140, 40), 0.9 * life * a)
        if 'mist' in self.kinds:
            for (x0, y0, sp, r) in self.mist:
                xx = ((x0 + t * sp) % 1.3 - 0.15) * W
                _add_glow(f, xx, y0 * H, r, (205, 215, 230), 0.10 * a)
        if 'petals' in self.kinds:
            ov = np.zeros_like(f); m = np.zeros(f.shape[:2], np.float32)
            for (x0, y0, sp, ph, s, col) in self.pet:
                yy = ((y0 + t * sp) % 1.1 - 0.05) * H
                xx = (x0 * W + math.sin(t * 1.3 + ph) * 60) % W
                ang = (t * 70 + ph * 57) % 360; w_ = abs(math.cos(t * 2 + ph)) * s + 2
                cv2.ellipse(ov, (int(xx), int(yy)), (int(s), int(w_)), ang, 0, 360, col, -1, cv2.LINE_AA)
                cv2.ellipse(m, (int(xx), int(yy)), (int(s), int(w_)), ang, 0, 360, 0.85, -1, cv2.LINE_AA)
            m = (m * a)[..., None]; f[:] = f * (1 - m) + ov * m
        return f


_GL = {}


def _add_glow(f, x, y, r, col, a):
    if a <= 0.01: return
    r = max(2, int(r)); key = (r, col)
    if key not in _GL:
        yy, xx = np.mgrid[-r:r + 1, -r:r + 1]; d = np.sqrt(xx ** 2 + yy ** 2) / r
        _GL[key] = (np.clip(1 - d, 0, 1) ** 2)[..., None] * np.array(col, np.float32)
    s = _GL[key]; H, W = f.shape[:2]; xi, yi = int(x), int(y)
    x1, x2, y1, y2 = max(xi - r, 0), min(xi + r + 1, W), max(yi - r, 0), min(yi + r + 1, H)
    if x1 < x2 and y1 < y2:
        f[y1:y2, x1:x2] += s[y1 - (yi - r):y2 - (yi - r), x1 - (xi - r):x2 - (xi - r)] * a
