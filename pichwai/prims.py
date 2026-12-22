"""Drawing primitives for the Pichwai-style world (cairo). World units: the full world is 1080 x 1920."""
import math, random

INK = (0.24, 0.16, 0.10)
GOLD = (0.84, 0.67, 0.28)
GOLD_D = (0.62, 0.45, 0.16)
RED = (0.74, 0.18, 0.15)
CREAM = (0.97, 0.93, 0.84)
WHITE = (1, 1, 1)
LW = 2.2   # outline width in world units


def hexc(h):
    h = h.lstrip('#'); return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def fill_stroke(c, fill, lw=LW, ink=INK, alpha=1.0):
    c.set_source_rgba(*fill, alpha); c.fill_preserve()
    if lw: c.set_source_rgba(*ink, alpha); c.set_line_width(lw); c.stroke()
    else: c.new_path()


def poly(c, pts, fill, lw=LW, alpha=1.0, close=True):
    c.move_to(*pts[0])
    for p in pts[1:]: c.line_to(*p)
    if close: c.close_path()
    fill_stroke(c, fill, lw, alpha=alpha)


def ellipse(c, x, y, rx, ry, fill, lw=LW, alpha=1.0):
    c.save(); c.translate(x, y); c.scale(rx, ry); c.arc(0, 0, 1, 0, 2 * math.pi); c.restore()
    fill_stroke(c, fill, lw, alpha=alpha)


def rrect(c, x, y, w, h, r, fill, lw=LW, alpha=1.0):
    c.new_sub_path()
    c.arc(x + w - r, y + r, r, -math.pi / 2, 0); c.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    c.arc(x + r, y + h - r, r, math.pi / 2, math.pi); c.arc(x + r, y + r, r, math.pi, 1.5 * math.pi); c.close_path()
    fill_stroke(c, fill, lw, alpha=alpha)


def star8(c, x, y, r, fill=GOLD, alpha=1.0, lw=1.0):
    pts = [(x + (r if i % 2 == 0 else r * 0.42) * math.cos(i * math.pi / 8 - math.pi / 2),
            y + (r if i % 2 == 0 else r * 0.42) * math.sin(i * math.pi / 8 - math.pi / 2)) for i in range(16)]
    poly(c, pts, fill, lw, alpha=alpha)


def dots3(c, x, y, s=3.0, alpha=0.8, col=(0.78, 0.82, 0.95)):
    c.set_source_rgba(*col, alpha)
    for dx, dy in ((0, -s), (-s * 0.9, s * 0.6), (s * 0.9, s * 0.6)):
        c.arc(x + dx, y + dy, s * 0.55, 0, 2 * math.pi); c.fill()


def dotted_line(c, x0, y0, x1, y1, n, r=1.6, col=WHITE):
    c.set_source_rgb(*col)
    for i in range(n):
        t = (i + 0.5) / n; c.arc(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r, 0, 2 * math.pi); c.fill()


def crescent(c, x, y, r, fill=GOLD, alpha=1.0, phase=0.62):
    """phase: how much of the disc the bite covers (0 = full moon, ~0.9 = thin sliver)."""
    c.save(); c.push_group()
    c.arc(x, y, r, 0, 2 * math.pi); c.set_source_rgb(*fill); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(LW); c.stroke()
    c.set_operator(0)   # CLEAR
    c.arc(x + r * (1.25 - phase), y - r * 0.25 * phase, r * (0.55 + 0.45 * phase), 0, 2 * math.pi); c.fill()
    c.set_operator(2)   # OVER
    c.pop_group_to_source(); c.paint_with_alpha(alpha); c.restore()


def cloud(c, x, y, w, alpha=1.0):
    h = w * 0.22
    c.move_to(x - w / 2, y)
    n = 5
    for i in range(n):
        x0 = x - w / 2 + w * i / n; x1 = x0 + w / n
        c.curve_to(x0, y - h * (0.9 + 0.5 * (i % 2)), x1, y - h * (0.9 + 0.5 * (i % 2)), x1, y)
    c.close_path()
    fill_stroke(c, (0.92, 0.93, 0.98), 1.8, alpha=alpha)
    c.set_source_rgba(0.6, 0.65, 0.85, alpha); c.set_line_width(1.2)
    for i in range(1, n - 1):
        cx = x - w / 2 + w * (i + 0.5) / n; c.arc(cx, y - h * 0.25, h * 0.25, math.pi, 2 * math.pi); c.stroke()


def stepped_peak(c, x, base, w, h, col, steps=6, seed=0, lw=LW):
    """Pichwai stepped mountain: each side climbs in uneven stairs (short vertical rise, then a ledge inward)."""
    rnd = random.Random(seed)
    def side(sign):
        pts = [(x + sign * w / 2, base)]; cx_ = x + sign * w / 2; cy_ = base
        for i in range(steps):
            rise = h / steps * rnd.uniform(0.75, 1.25)
            cy_ -= rise * 0.55; pts.append((cx_, cy_))                     # vertical bit
            cx_ -= sign * (w / 2) / steps * rnd.uniform(0.7, 1.2)         # ledge inward (slightly sloped)
            cy_ -= rise * 0.45; pts.append((cx_, cy_))
        return pts, cy_
    L, ly = side(-1); R, ry = side(1)
    tip = (x + rnd.uniform(-w * 0.05, w * 0.05), min(ly, ry) - h * 0.06)
    pts = L + [tip] + R[::-1]
    poly(c, pts, col, lw)
    lite = tuple(min(1, v * 1.1 + 0.06) for v in col)
    mid = (tip[0] + rnd.uniform(-w * 0.06, w * 0.06), base)
    poly(c, L + [tip, mid], lite, 0)
    c.move_to(*pts[0]); [c.line_to(*p) for p in pts[1:]]; c.close_path(); c.set_source_rgb(*INK); c.set_line_width(lw); c.stroke()
    c.set_source_rgba(*INK, 0.35); c.set_line_width(lw * 0.7); c.move_to(*tip); c.line_to(*mid); c.stroke()
    c.set_source_rgba(1, 1, 1, 0.6); c.set_line_width(lw * 0.9)
    for k in range(3):
        y0 = base - h * rnd.uniform(0.2, 0.7); x0 = x - w * rnd.uniform(0.05, 0.2)
        c.move_to(x0, y0); c.line_to(x0 + w * 0.05, y0 - h * 0.1); c.stroke()
    for k in range(4):
        dots3(c, x + rnd.uniform(-w * 0.25, w * 0.25), base - h * rnd.uniform(0.05, 0.5), 2.4, 0.7, (1, 1, 1))


def cypress(c, x, base, w, h, col=(0.22, 0.55, 0.50), seed=0):
    stepped_peak(c, x, base, w, h, col, steps=5, seed=seed + 50)


def lotus(c, x, y, s=10):
    for a in (-0.6, 0, 0.6):
        c.save(); c.translate(x, y); c.rotate(a)
        c.move_to(0, 0); c.curve_to(-s * 0.5, -s * 0.6, -s * 0.3, -s * 1.3, 0, -s * 1.5); c.curve_to(s * 0.3, -s * 1.3, s * 0.5, -s * 0.6, 0, 0)
        fill_stroke(c, (0.93, 0.47, 0.55), 1.2); c.restore()


def halo(c, x, y, r, t=0.0):
    """Gold disc with fine rays, red ring with white dots (behind a seated god)."""
    ellipse(c, x, y, r, r, RED, LW)
    n = 28
    for i in range(n):
        a = i * 2 * math.pi / n
        c.set_source_rgb(1, 1, 1); c.arc(x + math.cos(a) * r * 0.93, y + math.sin(a) * r * 0.93, r * 0.025, 0, 2 * math.pi); c.fill()
    ellipse(c, x, y, r * 0.86, r * 0.86, GOLD, 1.5)
    c.set_source_rgba(*GOLD_D, 0.7); c.set_line_width(0.9)
    for i in range(60):
        a = i * 2 * math.pi / 60 + t * 0.05
        c.move_to(x + math.cos(a) * r * 0.12, y + math.sin(a) * r * 0.12); c.line_to(x + math.cos(a) * r * 0.84, y + math.sin(a) * r * 0.84); c.stroke()


def crown(c, x, y, w, h, fill=GOLD):
    pts = [(x - w / 2, y), (x - w / 2, y - h * 0.55), (x - w * 0.3, y - h * 0.35), (x - w * 0.15, y - h * 0.8),
           (x, y - h * 0.45), (x + w * 0.15, y - h * 0.8), (x + w * 0.3, y - h * 0.35), (x + w / 2, y - h * 0.55), (x + w / 2, y)]
    pts = [(x - w / 2, y), (x - w * 0.42, y - h * 0.55), (x - w * 0.22, y - h * 0.4), (x, y - h), (x + w * 0.22, y - h * 0.4), (x + w * 0.42, y - h * 0.55), (x + w / 2, y)]
    poly(c, pts, fill, 1.8)
    c.set_source_rgb(*RED); c.arc(x, y - h * 0.3, w * 0.06, 0, 2 * math.pi); c.fill()


def ribbon_tails(c):
    pass
