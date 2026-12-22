"""One code-drawn world per story, a camera that glides between its parts, ribbon captions, and a final zoom-out
that reveals the whole world inside the red/blue star frame (the 'Gilded' look)."""
import math, random, subprocess, re, unicodedata
import numpy as np
import cairocffi as cairo
from PIL import Image, ImageDraw, ImageFont, features
from .prims import *
from . import chars as ch

W, H, FPS = 1080, 1920, 30
SKY = hexc('1f2f8a'); SKY2 = hexc('2a3ba0'); GROUND = hexc('2c6a3b'); GROUND2 = hexc('245a32'); SEA = hexc('2440a8')
MOUNT = [hexc('b7b4de'), hexc('c9c6ea'), hexc('a7b3dd'), hexc('d7c2d2')]


def ease(k):
    k = min(1, max(0, k)); return k * k * (3 - 2 * k)


# ------------------------------------------------------------------ backdrop
class Backdrop:
    def __init__(self, seed=3, horizon=1180, sea_top=None, moon=None, mountains=True, trees=True, lake=True):
        self.r = random.Random(seed); self.horizon = horizon; self.sea_top = sea_top; self.moon = moon
        r = self.r
        self.stars = [(r.uniform(20, W - 20), r.uniform(20, horizon - 120), r.uniform(6, 13), r.uniform(0, 6.3)) for _ in range(70)]
        self.dots = [(r.uniform(10, W - 10), r.uniform(10, horizon - 60)) for _ in range(120)]
        self.clouds = [(r.uniform(150, 930), r.uniform(250, horizon - 330), r.uniform(150, 230), r.uniform(-1, 1)) for _ in range(4)]
        self.peaks = []
        if mountains:
            for i in range(8):
                x = 40 + i * 145 + r.uniform(-25, 25); h = r.uniform(240, 380) * (1.35 if 3 <= i <= 4 else 1)
                self.peaks.append((x, h, r.uniform(260, 340) * (1.2 if 3 <= i <= 4 else 1), MOUNT[i % 4], i))
            self.peaks.sort(key=lambda p: -p[1])
        self.trees = [(x, r.uniform(150, 260)) for x in (40, 1030, 300, 800)] if trees else []
        self.flowers = [(r.uniform(20, W - 20), r.uniform(horizon + 20, (sea_top or H) - 30)) for _ in range(70)]
        self.lake = lake

    def draw(self, c, t):
        hz = self.horizon
        g = cairo.LinearGradient(0, 0, 0, hz); g.add_color_stop_rgb(0, *SKY); g.add_color_stop_rgb(1, *SKY2)
        c.set_source(g); c.rectangle(-400, -400, W + 800, hz + 400); c.fill()
        for (x, y) in self.dots: dots3(c, x, y, 2.6, 0.55)
        for (x, y, s, ph) in self.stars: star8(c, x, y, s * (0.85 + 0.15 * math.sin(t * 2.2 + ph)), GOLD, 1.0, 0.9)
        if self.moon: crescent(c, self.moon[0], self.moon[1], self.moon[2], GOLD, self.moon[3] if len(self.moon) > 3 else 1.0)
        for (x, y, w, d) in self.clouds: cloud(c, x + math.sin(t * 0.15 + d) * 14, y, w)
        for (x, h, w, col, i) in self.peaks: stepped_peak(c, x, hz + 10, w, h, col, steps=4, seed=i)
        for (x, h) in self.trees: cypress(c, x, hz + 14, 90, h, seed=int(x))
        bottom = self.sea_top or H + 400
        c.rectangle(-400, hz, W + 800, bottom - hz + 1); c.set_source_rgb(*GROUND); c.fill()
        c.set_source_rgb(*INK); c.set_line_width(LW); c.move_to(-400, hz); c.line_to(W + 400, hz); c.stroke()
        for (x, y) in self.flowers: dots3(c, x, y, 2.4, 0.55, (0.85, 0.95, 0.85))
        if self.sea_top:
            st = self.sea_top
            c.rectangle(-400, st, W + 800, H + 400 - st); c.set_source_rgb(*SEA); c.fill()
            c.set_source_rgb(*INK); c.set_line_width(LW); c.move_to(-400, st); c.line_to(W + 400, st); c.stroke()
            c.set_source_rgba(0.8, 0.86, 1, 0.8); c.set_line_width(2.2)
            for row in range(7):
                y = st + 40 + row * 70
                for k in range(-1, 9):
                    x = k * 140 + (row % 2) * 70 + math.sin(t * 0.8 + row) * 12
                    c.arc(x, y, 24, math.pi * 1.1, math.pi * 1.9); c.new_sub_path()
                c.stroke()
            for k in range(6): lotus(c, 90 + k * 180, st + 120 + (k % 2) * 160, 11)


# ------------------------------------------------------------------ the frame (border) and captions
def frame_overlay():
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); c = cairo.Context(s)
    B = 64; BL, RD = hexc('22328a'), hexc('be302a')
    for side in range(4):
        horiz = side < 2; n = 12 if horiz else 20; L = W if horiz else H
        for k in range(n):
            a, b = k * L / n, (k + 1) * L / n
            x0, y0, x1, y1 = [(a, 0, b, B), (a, H - B, b, H), (0, a, B, b), (W - B, a, W, b)][side]
            c.rectangle(x0, y0, x1 - x0, y1 - y0); c.set_source_rgb(*(RD if k % 2 else BL)); c.fill()
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            c.set_source_rgb(*CREAM); c.set_line_width(2.5)
            for q in range(9):
                p = (a + (b - a) * q / 8, cy + (7 if q % 2 else -7)) if horiz else (cx + (7 if q % 2 else -7), a + (b - a) * q / 8)
                (c.move_to if q == 0 else c.line_to)(*p)
            c.stroke()
    for k in range(7): star8(c, k * W / 6, B / 2, 20, GOLD, 1, 1.2); star8(c, k * W / 6, H - B / 2, 20, GOLD, 1, 1.2)
    for k in range(11): star8(c, B / 2, k * H / 10, 20, GOLD, 1, 1.2); star8(c, W - B / 2, k * H / 10, 20, GOLD, 1, 1.2)
    c.rectangle(B - 4, B - 4, W - 2 * B + 8, H - 2 * B + 8); c.set_source_rgb(*GOLD); c.set_line_width(5); c.stroke()
    return _surf_rgba(s)


def _surf_rgba(s):
    a = np.ndarray((s.get_height(), s.get_width(), 4), np.uint8, s.get_data()).copy()
    rgba = a[..., [2, 1, 0, 3]].astype(np.float32)
    al = rgba[..., 3:4] / 255.0; rgba[..., :3] = np.where(al > 0, rgba[..., :3] / np.maximum(al, 1e-6), 0)   # un-premultiply
    return rgba


class Captioner:
    def __init__(self, font_path, size=48):
        lay = ImageFont.Layout.RAQM if features.check('raqm') else ImageFont.Layout.BASIC
        self.f = ImageFont.truetype(font_path, size, layout_engine=lay)
        self.big = ImageFont.truetype(font_path, 84, layout_engine=lay)
        self.cache = {}

    def clean(self, t):
        t = re.sub(r'[—–]', ' ', t); t = re.sub(r'[,:;?!"\'‘’“”…।]', '', t)
        t = ''.join(ch_ for ch_ in t if unicodedata.category(ch_) != 'So' and ord(ch_) < 0xFE00)
        return re.sub(r'\s+', ' ', t).strip()

    def ribbon(self, text, maxw=760, font=None):
        key = (text, maxw, id(font))
        if key in self.cache: return self.cache[key]
        font = font or self.f
        d = ImageDraw.Draw(Image.new('RGBA', (10, 10))); lines, cur = [], ''
        for w in text.split():
            t2 = (cur + ' ' + w).strip()
            if d.textlength(t2, font=font) > maxw and cur: lines.append(cur); cur = w
            else: cur = t2
        lines.append(cur)
        lh = int(font.size * 1.4); tw = max(d.textlength(l, font=font) for l in lines)
        bw, bh, tail = max(int(tw + 80), 520), lh * len(lines) + 30, 66
        im = Image.new('RGBA', (bw + 2 * tail, bh + 26), (0, 0, 0, 0)); g = ImageDraw.Draw(im)
        ink, back, front = (82, 56, 30, 255), (214, 196, 154, 255), (247, 238, 214, 255)
        for x1, x2, nx in ((0, tail + 12, 22), (bw + 2 * tail, bw + tail - 12, bw + 2 * tail - 22)):
            g.polygon([(x1, 26), (x2, 26), (x2, bh + 24), (x1, bh + 24), (nx, (bh + 50) // 2)], fill=back, outline=ink)
        g.rectangle((tail, 0, tail + bw, bh), fill=front, outline=ink, width=4)
        g.line((tail + 10, 8, tail + bw - 10, 8), fill=(200, 170, 110, 255), width=2); g.line((tail + 10, bh - 8, tail + bw - 10, bh - 8), fill=(200, 170, 110, 255), width=2)
        for i, l in enumerate(lines): g.text((tail + bw / 2, 15 + lh * i + lh / 2), l, font=font, fill=(64, 34, 20, 255), anchor='mm')
        arr = np.asarray(im, dtype=np.float32); self.cache[key] = arr; return arr

    def brand(self, name='The Hidden Lesson', handle='@thehiddenleson'):
        f1 = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf', 46) if _has('/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf') else self.f
        f2 = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf', 30) if _has('/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf') else self.f
        im = Image.new('RGBA', (600, 150), (0, 0, 0, 0)); g = ImageDraw.Draw(im)
        g.rounded_rectangle((0, 0, 599, 149), 10, fill=(247, 238, 214, 245), outline=(82, 56, 30, 255), width=4)
        g.text((300, 58), name, font=f1, fill=(150, 30, 25, 255), anchor='mm'); g.text((300, 108), handle, font=f2, fill=(70, 40, 25, 255), anchor='mm')
        return np.asarray(im, dtype=np.float32)


def _has(p):
    import os; return os.path.exists(p)


def paste(f, im, x0, y0, a=1.0):
    h, w = im.shape[:2]; x0, y0 = int(x0), int(y0)
    xa, ya, xb, yb = max(x0, 0), max(y0, 0), min(x0 + w, W), min(y0 + h, H)
    if xa >= xb or ya >= yb: return
    sub = im[ya - y0:yb - y0, xa - x0:xb - x0]; al = sub[..., 3:4] / 255 * a
    f[ya:yb, xa:xb] = f[ya:yb, xa:xb] * (1 - al) + sub[..., :3] * al


# ------------------------------------------------------------------ scene and render
class Actor:
    def __init__(self, fn, x, y, s=1.0, facing=1, z=0, when=(0, 1e9), fade=0.5, anim=None, **kw):
        self.fn = ch.CAST[fn] if isinstance(fn, str) else fn; self.x, self.y, self.s, self.facing, self.z = x, y, s, facing, z
        self.when, self.fade, self.anim, self.kw = when, fade, anim, kw

    def draw(self, c, t):
        t0, t1 = self.when
        if t < t0 - self.fade or t > t1 + self.fade: return
        a = min(1, (t - (t0 - self.fade)) / self.fade if self.fade else 1, ((t1 + self.fade) - t) / self.fade if self.fade else 1)
        x, y, s, kw = self.x, self.y, self.s, dict(self.kw)
        if self.anim:
            o = self.anim(t) or {}
            x, y, s = o.pop('x', x), o.pop('y', y), o.pop('s', s); a *= o.pop('alpha', 1); kw.update(o)
        if 't' in self.fn.__code__.co_varnames: kw['t'] = t
        ch.place(c, self.fn, x, y, s, self.facing, a, **kw)


def render(backdrop, actors, shots, times, dur, lines, audio, out, font_path, hook='', log=print, still_at=None):
    """shots: one camera target per line: (cx, cy, zoom). The camera glides to each target as its line starts,
    drifts slightly while it holds, and the last line pulls out to the whole world inside the frame."""
    cap = Captioner(font_path); grain = _grain(); frame = frame_overlay(); brand = cap.brand()
    keys = []
    for i, (s0, e0) in enumerate(times):
        cx, cy, z = shots[i]
        keys.append((max(0, s0 - 0.45), cx, cy, z))
    full = (W / 2, H / 2, 1.0)
    reveal_t = times[-1][0] - 0.2
    actors = sorted(actors, key=lambda a: (a.z, a.y))

    def cam(t):
        if t >= reveal_t:
            k = ease((t - reveal_t) / 1.8); a = keys[-2] if len(keys) > 1 else keys[-1]
            return tuple(a[i + 1] + (full[i] - a[i + 1]) * k for i in range(3))
        j = max(i for i in range(len(keys)) if keys[i][0] <= t or i == 0)
        a = keys[j]
        if j + 1 < len(keys) and t > keys[j + 1][0] - 1.0:
            b = keys[j + 1]; k = ease((t - (b[0] - 1.0)) / 1.0)
            return tuple(a[i + 1] + (b[i + 1] - a[i + 1]) * k for i in range(3))
        drift = (t - a[0]) * 0.012
        return (a[1], a[2], a[3] * (1 + drift))

    words = [cap.clean(l) for l in lines]
    chunks = []
    for i, (s0, e0) in enumerate(times):
        ws = words[i].split()
        parts = [ws] if len(ws) <= 7 else [ws[:len(ws) // 2 + (len(ws) % 2)], ws[len(ws) // 2 + (len(ws) % 2):]]
        tot = sum(len(' '.join(p)) for p in parts); acc = 0
        for p in parts:
            a0 = s0 + (e0 - s0) * acc / tot; acc += len(' '.join(p)); chunks.append([a0, s0 + (e0 - s0) * acc / tot + 0.25, ' '.join(p)])
    for k in range(len(chunks) - 1): chunks[k][1] = min(chunks[k][1] + 0.3, chunks[k + 1][0])
    chunks[-1][1] = dur
    hook_img = cap.ribbon(cap.clean(hook), 820, cap.big) if hook else None
    HOOK_T = min(3.2, times[0][1]) if times else 3.0

    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H); c = cairo.Context(surf)
    frames = [int(still_at * FPS)] if still_at is not None else range(int(dur * FPS))
    ff = None
    if still_at is None:
        ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                               '-i', audio, '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '19', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k',
                               '-movflags', '+faststart', '-shortest', out], stdin=subprocess.PIPE)
    for n in frames:
        t = n / FPS; cx, cy, z = cam(t)
        c.save(); c.set_source_rgb(*SKY); c.paint()
        c.translate(W / 2, H / 2); c.scale(z, z); c.translate(-cx, -cy)
        backdrop.draw(c, t)
        for a in actors: a.draw(c, t)
        c.restore(); surf.flush()
        f = np.ndarray((H, W, 4), np.uint8, surf.get_data())[..., [2, 1, 0]].astype(np.float32)
        f *= grain
        if t >= reveal_t:
            k = ease((t - reveal_t - 0.8) / 1.0)
            if k > 0: paste(f, frame, 0, 0, k)
            if t > reveal_t + 2.6 and len(times) > 1: paste(f, brand, (W - 600) / 2, 860, ease((t - reveal_t - 2.6) / 0.6))
        if hook_img is not None and t < HOOK_T:
            paste(f, hook_img, (W - hook_img.shape[1]) / 2, 300, min(1, (HOOK_T - t) / 0.3))
        else:
            for (a0, a1, txt) in chunks:
                if a0 <= t < a1:
                    im = cap.ribbon(txt); k = min(1, (t - a0) / 0.15, (a1 - t) / 0.12)
                    paste(f, im, (W - im.shape[1]) / 2, 1600 - im.shape[0] / 2, k); break
        out_f = np.clip(f, 0, 255).astype(np.uint8)
        if ff: ff.stdin.write(out_f.tobytes())
        else: Image.fromarray(out_f).save(out)
        if ff and n % 300 == 0: log(f'  render {n}/{int(dur * FPS)}')
    if ff:
        ff.stdin.close(); ff.wait()
        if ff.returncode: raise RuntimeError('ffmpeg failed')
    return out


def _grain():
    r = np.random.default_rng(5); g = r.normal(0, 1, (H // 2, W // 2)).astype(np.float32)
    g = np.asarray(Image.fromarray(((g * 18) + 128).clip(0, 255).astype(np.uint8)).resize((W, H), Image.BILINEAR), dtype=np.float32)
    return (1 + (g - 128) / 128 * 0.06)[..., None]
