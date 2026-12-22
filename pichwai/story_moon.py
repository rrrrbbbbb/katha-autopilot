"""Hand-made world for 'why Shiva wears the moon' (035): the first sample of the code-drawn look."""
import math
from .engine import Backdrop, Actor

HZ, SEA = 1120, 1560


def build(times):
    T = lambda i: times[min(i, len(times) - 1)][0]
    E = lambda i: times[min(i, len(times) - 1)][1]
    bd = Backdrop(seed=7, horizon=HZ, sea_top=SEA, moon=None)

    def sky_moon(t):   # the moon in the sky fades as the curse works, then flies down into Shiva's hair
        if t < T(2): return {'alpha': 1.0, 'phase': 0.55}
        if t < T(6): k = min(1, (t - T(2)) / (T(4) - T(2) + 0.01)); return {'alpha': 1 - 0.55 * k, 'phase': 0.55 + 0.33 * k}
        k = min(1, max(0, (t - T(7)) / 2.2))
        return {'x': 250 + (585 - 250) * k, 'y': 160 + (SEA - 210 - 160) * k, 's': 1 - 0.55 * k, 'alpha': 0.45 + 0.55 * k, 'phase': 0.88 - 0.25 * k}

    def moon_fn(c, alpha=1.0, phase=0.55):
        from .prims import crescent, GOLD
        crescent(c, 0, 0, 60, GOLD, alpha, phase)

    def front_waves(c, t=0.0):
        from .prims import hexc, INK
        import math as m_
        c.move_to(-170, 0)
        for k in range(8): c.curve_to(-170 + k * 42 + 10, -24 - 6 * m_.sin(t * 2 + k), -170 + k * 42 + 32, -24 - 6 * m_.sin(t * 2 + k), -170 + (k + 1) * 42, 0)
        path = c.copy_path(); c.line_to(170, 60); c.line_to(-170, 60); c.close_path()
        c.set_source_rgb(*hexc('2440a8')); c.fill(); c.new_path(); c.append_path(path)
        c.set_source_rgba(0.85, 0.9, 1, 0.9); c.set_line_width(2.5); c.stroke()

    def chandra_glow(t):
        if t < T(2): return {'glow': 1.0}
        return {'glow': max(0.15, 1 - (t - T(2)) / 6), 'mood': 'sad'}

    def plants(i):
        return lambda t: {'wilt': min(1, max(0, (t - T(3)) / 3.0))}

    def shiva_rise(t):
        k = min(1, max(0, (t - T(6)) / 2.5)); return {'y': SEA + 330 - 200 * k}

    def lingam_glow(t):
        return {'glow': min(1, max(0, (t - T(5)) / 2)) * (1 if t < T(7) + 3 else 0.6)}

    A = [
        # palace on the left: Chandra with Rohini, Daksha pointing in anger
        Actor('pavilion', 250, HZ + 170, 1.15, z=-1),
        Actor('rohini', 190, HZ + 160, 0.95, 1, pose='hold'),
        Actor('chandra', 300, HZ + 160, 0.95, -1, anim=chandra_glow, pose='down'),
        Actor('daksha', 470, HZ + 300, 1.05, -1, when=(T(2) - 0.2, 1e9), pose='point', mood='angry'),
        # drying plants and a weak Chandra on the right
        Actor('chandra', 840, HZ + 300, 0.95, -1, when=(T(3) - 0.2, 1e9), anim=lambda t: {'glow': 0.2, 'mood': 'sad'}, pose='down'),
        *[Actor('plant', x, HZ + y, 1.1, anim=plants(k)) for k, (x, y) in enumerate(((640, 250), (700, 330), (960, 220), (1000, 330), (760, 380)))],
        # Brahma on a lotus cloud, upper right
        Actor('brahma', 820, 520, 0.85, -1, pose='bless'),
        # beach: Chandra kneeling at the lingam
        Actor('lingam', 300, SEA - 40, 1.0, anim=lingam_glow),
        Actor('chandra', 170, SEA - 20, 0.85, 1, when=(T(5) - 0.2, 1e9), anim=lambda t: {'glow': 0.25}, pose='namaste'),
        # Shiva rising from the sea, moon to his hair
        Actor('shiva', 600, SEA + 330, 1.35, -1, z=2, when=(T(6) - 0.1, 1e9), anim=lambda t: {**shiva_rise(t), 'moon_on_head': t > T(7) + 2.0}, pose='bless'),
        Actor(front_waves, 600, SEA + 140, 1.0, z=2.5, when=(T(6) - 0.1, 1e9)),
        Actor(moon_fn, 250, 160, 1.0, z=3, anim=sky_moon),
    ]
    # Brahma sits on a cloud + lotus (drawn as part of his actor)
    from .prims import cloud, lotus
    def brahma_seat(c):
        cloud(c, 0, 0, 230); lotus(c, -40, -8, 16); lotus(c, 40, -8, 16)
    A.insert(0, Actor(brahma_seat, 820, 540, 1.0, z=-1))
    # one camera target per line: (cx, cy, zoom)
    shots = [
        (300, 330, 1.7),     # 0 hook: the moon in the sky, about to die
        (250, HZ + 40, 2.1),  # 1 Chandra and Rohini
        (380, HZ + 120, 1.9), # 2 Daksha curses
        (820, HZ + 180, 1.9), # 3 weak Chandra, wilting plants
        (820, 430, 2.0),      # 4 Brahma advises
        (250, SEA - 140, 2.1),# 5 Chandra prays at the lingam
        (600, SEA + 20, 1.7), # 6 Shiva rises
        (600, SEA - 120, 2.2),# 7 moon onto Shiva's head
        (540, 960, 1.0),      # 8 the whole world
    ]
    return bd, A, shots
