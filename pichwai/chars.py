"""Code-drawn characters in the flat Pichwai storybook look. Each draw function puts the feet (or seat) at (0, 0),
faces right, and is about 260 units tall at scale 1. Use place(c, fn, x, y, s, facing, **kw)."""
import math
from .prims import *

SKIN = hexc('e2b49a'); SKIN_D = hexc('c9937a')
BLUE_SKIN = hexc('5f86cf'); SILVER_SKIN = hexc('ecebf4'); GOLD_SKIN = hexc('e7c27a'); BROWN_SKIN = hexc('c58f6e')
ELE = hexc('e3a596'); MONKEY = hexc('b9824f'); MONKEY_FACE = hexc('ecc9a3')
HAIR = hexc('2a1d1a')
TEAL = hexc('2f8f86'); ROBE_RED = hexc('c33b2c'); SAFFRON = hexc('d9822b'); YELLOW = hexc('e8b83a'); WHITE_R = hexc('f2eee4')
PINK = hexc('d8607a'); GREEN_R = hexc('3f8a4f'); BROWN_R = hexc('9a6a3a'); NAVY = hexc('2b3c8f')


def place(c, fn, x, y, s=1.0, facing=1, alpha=1.0, **kw):
    c.save(); c.translate(x, y); c.scale(s * facing, s)
    if alpha < 1: c.push_group()
    fn(c, **kw)
    if alpha < 1: c.pop_group_to_source(); c.paint_with_alpha(alpha)
    c.restore()


# ---------------------------------------------------------------- body parts
def robe(c, top=-130, w0=54, w1=68, col=ROBE_RED, short=False):
    bot = -40 if short else 0
    c.move_to(-w0 / 2, top); c.line_to(w0 / 2, top); c.line_to(w1 / 2, bot - 8)
    c.curve_to(w1 / 2, bot, w1 / 2 - 6, bot, w1 / 2 - 10, bot); c.line_to(-w1 / 2 + 10, bot)
    c.curve_to(-w1 / 2 + 6, bot, -w1 / 2, bot, -w1 / 2, bot - 8); c.close_path()
    fill_stroke(c, col)
    dotted_line(c, -w1 / 2 + 6, bot - 9, w1 / 2 - 6, bot - 9, 11, 1.7)
    c.set_source_rgb(*GOLD); c.set_line_width(3); c.move_to(-w0 / 2 + 1, top + 6); c.line_to(w0 / 2 - 1, top + 6); c.stroke()


def feet(c, col=SKIN):
    ellipse(c, 12, -2, 11, 5, col, 1.6); ellipse(c, -10, -2, 10, 5, col, 1.6)


def torso(c, skin, sash=TEAL, top=-188, bot=-128, w=50, bare=True):
    rrect(c, -w / 2, top, w, bot - top + 4, 14, skin)
    if sash:
        c.move_to(-w / 2 + 4, top + 10); c.line_to(-w / 2 + 14, top + 4); c.line_to(w / 2 - 2, bot - 4); c.line_to(w / 2 - 12, bot + 2); c.close_path()
        fill_stroke(c, sash, 1.5)
    c.set_source_rgb(1, 1, 1)
    for i in range(9):
        a = math.pi * (0.15 + 0.7 * i / 8); c.arc(math.cos(a) * 16 + 4, top + 6 + math.sin(a) * 12, 1.8, 0, 2 * math.pi); c.fill()


def arm(c, skin, sx, sy, hx, hy, ex=None, ey=None):
    """Upper arm and forearm as a thick outlined stroke, hand as a small circle."""
    if ex is None: ex, ey = (sx + hx) / 2 + 6, (sy + hy) / 2 + 10
    for wdt, col in ((13, INK), (10, skin)):
        c.set_source_rgb(*col); c.set_line_width(wdt); c.set_line_cap(1); c.set_line_join(1)
        c.move_to(sx, sy); c.line_to(ex, ey); c.line_to(hx, hy); c.stroke()
    ellipse(c, hx, hy, 6.5, 6.5, skin, 1.5)
    c.set_source_rgb(*GOLD); c.set_line_width(3); c.move_to(hx - 6, hy + 9); c.line_to(hx + 2, hy + 9); c.stroke()


def human_head(c, skin, hx=0, hy=-218, r=30, beard=False, hair=True, long_hair=True, tilak=True, mood='calm'):
    if hair and long_hair:
        c.move_to(hx - r * 0.2, hy - r * 0.8); c.curve_to(hx - r * 1.4, hy - r * 0.6, hx - r * 1.25, hy + r * 1.6, hx - r * 0.6, hy + r * 2.4)
        c.line_to(hx - r * 0.1, hy + r * 1.4); c.close_path(); fill_stroke(c, HAIR, 1.5)
    ellipse(c, hx, hy, r * 0.92, r, skin)
    # nose bump on the facing side
    c.move_to(hx + r * 0.88, hy - r * 0.15); c.curve_to(hx + r * 1.15, hy + r * 0.05, hx + r * 1.1, hy + r * 0.25, hx + r * 0.85, hy + r * 0.25)
    c.set_source_rgb(*skin); c.fill_preserve(); c.set_source_rgb(*INK); c.set_line_width(1.6); c.stroke()
    if hair:   # a cap of hair over the top and back of the head, leaving the face clear
        c.move_to(hx - r * 0.95, hy + r * 0.2); c.curve_to(hx - r * 1.05, hy - r * 1.15, hx + r * 0.55, hy - r * 1.25, hx + r * 0.7, hy - r * 0.62)
        c.curve_to(hx + r * 0.2, hy - r * 0.72, hx - r * 0.35, hy - r * 0.6, hx - r * 0.45, hy + r * 0.25); c.close_path(); fill_stroke(c, HAIR, 1.5)
    # eye
    c.set_source_rgb(*INK)
    if mood == 'angry':
        c.set_line_width(2.2); c.move_to(hx + r * 0.25, hy - r * 0.28); c.line_to(hx + r * 0.62, hy - r * 0.12); c.stroke()
    if mood == 'sad':
        c.set_line_width(2); c.arc(hx + r * 0.45, hy - r * 0.02, r * 0.12, 0.1, math.pi - 0.1); c.stroke()
    else:
        ellipse(c, hx + r * 0.45, hy - r * 0.05, r * 0.08, r * 0.12, INK, 0)
    if beard:
        c.move_to(hx - r * 0.6, hy + r * 0.3); c.curve_to(hx - r * 0.4, hy + r * 1.7, hx + r * 0.6, hy + r * 1.5, hx + r * 0.9, hy + r * 0.45)
        c.line_to(hx + r * 0.4, hy + r * 0.6); c.close_path(); fill_stroke(c, beard if isinstance(beard, tuple) else HAIR, 1.5)
    else:
        c.set_source_rgb(*SKIN_D if skin == SKIN else INK); c.set_line_width(1.6)
        c.move_to(hx + r * 0.55, hy + r * 0.48); c.curve_to(hx + r * 0.65, hy + r * (0.6 if mood != 'sad' else 0.42), hx + r * 0.8, hy + r * 0.5, hx + r * 0.8, hy + r * 0.45); c.stroke()
    if tilak:
        c.set_source_rgb(*RED); c.set_line_width(2.4); c.move_to(hx + r * 0.6, hy - r * 0.62); c.line_to(hx + r * 0.6, hy - r * 0.38); c.stroke()


def elephant_head(c, hx=0, hy=-215):
    ellipse(c, hx - 30, hy + 4, 26, 34, ELE)                       # ear behind
    ellipse(c, hx - 30, hy + 4, 16, 22, hexc('d48d80'), 0)
    ellipse(c, hx, hy, 36, 36, ELE)
    # trunk curling down to the hand
    for wdt, col in ((18, INK), (14.5, ELE)):
        c.set_source_rgb(*col); c.set_line_width(wdt); c.set_line_cap(1)
        c.move_to(hx + 28, hy + 8); c.curve_to(hx + 48, hy + 30, hx + 40, hy + 62, hx + 24, hy + 70); c.stroke()
    c.set_source_rgb(*INK); c.set_line_width(1.2)
    for k in range(4): c.move_to(hx + 34 + k * 2, hy + 22 + k * 9); c.line_to(hx + 44 + k * 1, hy + 20 + k * 9); c.stroke()
    # tusk
    c.move_to(hx + 26, hy + 22); c.curve_to(hx + 40, hy + 30, hx + 46, hy + 30, hx + 50, hy + 26); c.line_to(hx + 28, hy + 16); c.close_path(); fill_stroke(c, CREAM, 1.4)
    ellipse(c, hx + 14, hy - 6, 3, 4.5, INK, 0)
    c.set_source_rgb(*RED); c.arc(hx + 18, hy - 22, 3, 0, 2 * math.pi); c.fill()
    c.set_source_rgb(1, 1, 1)
    for i in range(10): a = math.pi * (0.2 + 0.6 * i / 9); c.arc(hx + math.cos(a) * 30 - 4, hy + math.sin(a) * 22 + 12, 1.6, 0, 2 * math.pi); c.fill()


def monkey_head(c, hx=0, hy=-218):
    ellipse(c, hx - 24, hy - 2, 9, 11, MONKEY)
    ellipse(c, hx, hy, 30, 30, MONKEY)
    c.move_to(hx - 4, hy - 14); c.curve_to(hx + 20, hy - 24, hx + 40, hy - 8, hx + 38, hy + 10); c.curve_to(hx + 36, hy + 26, hx + 6, hy + 26, hx - 2, hy + 12); c.close_path()
    fill_stroke(c, MONKEY_FACE, 1.6)
    ellipse(c, hx + 16, hy - 6, 3, 4, INK, 0)
    c.set_source_rgb(*INK); c.set_line_width(1.6); c.move_to(hx + 14, hy + 15); c.curve_to(hx + 22, hy + 20, hx + 30, hy + 18, hx + 34, hy + 12); c.stroke()
    c.set_source_rgb(*RED); c.set_line_width(2.4); c.move_to(hx + 14, hy - 26); c.line_to(hx + 14, hy - 18); c.stroke()


# ---------------------------------------------------------------- held things
def trident(c, x, y, h=95):
    c.set_source_rgb(*GOLD_D); c.set_line_width(4); c.move_to(x, y + 40); c.line_to(x, y - h); c.stroke()
    c.set_line_width(3.5); c.set_source_rgb(*GOLD)
    c.move_to(x - 18, y - h + 8); c.curve_to(x - 18, y - h - 10, x - 10, y - h - 18, x - 12, y - h - 30); c.stroke()
    c.move_to(x + 18, y - h + 8); c.curve_to(x + 18, y - h - 10, x + 10, y - h - 18, x + 12, y - h - 30); c.stroke()
    c.move_to(x - 18, y - h + 8); c.line_to(x + 18, y - h + 8); c.stroke()
    c.move_to(x, y - h); c.line_to(x, y - h - 38); c.stroke()
    c.set_source_rgb(*INK); c.set_line_width(1)
    for dx in (-12, 0, 12):
        c.move_to(x + dx, y - h - (30 if dx else 38)); c.line_to(x + dx, y - h - (36 if dx else 46)); c.stroke()


def spear(c, x, y, h=110):
    c.set_source_rgb(*GOLD_D); c.set_line_width(4); c.move_to(x, y + 60); c.line_to(x, y - h); c.stroke()
    poly(c, [(x - 7, y - h), (x, y - h - 28), (x + 7, y - h)], GOLD, 1.5)


def veena(c, x, y):
    c.set_source_rgb(*GOLD_D); c.set_line_width(5); c.move_to(x - 30, y + 40); c.line_to(x + 34, y - 50); c.stroke()
    ellipse(c, x - 28, y + 40, 18, 18, GOLD, 1.8); ellipse(c, x + 30, y - 52, 10, 10, GOLD, 1.5)


def modak(c, x, y):
    c.move_to(x - 10, y + 8); c.curve_to(x - 12, y - 6, x - 2, y - 14, x, y - 16); c.curve_to(x + 2, y - 14, x + 12, y - 6, x + 10, y + 8); c.close_path()
    fill_stroke(c, YELLOW, 1.5)


def bow(c, x, y, h=150):
    c.set_source_rgb(*BROWN_R); c.set_line_width(5); c.arc_negative(x - h * 0.55, y, h * 0.62, 0.85, -0.85); c.stroke()
    c.set_source_rgb(*INK); c.set_line_width(1.2)
    a = 0.85; c.move_to(x - h * 0.55 + h * 0.62 * math.cos(a), y + h * 0.62 * math.sin(a)); c.line_to(x - h * 0.55 + h * 0.62 * math.cos(a), y - h * 0.62 * math.sin(a)); c.stroke()


def mace(c, x, y):
    c.set_source_rgb(*GOLD_D); c.set_line_width(6); c.move_to(x, y + 20); c.line_to(x + 10, y - 90); c.stroke()
    ellipse(c, x + 12, y - 108, 24, 24, GOLD, 2)


def flute(c, x, y):
    c.set_source_rgb(*hexc('b98a3c')); c.set_line_width(5); c.move_to(x - 10, y + 2); c.line_to(x + 60, y - 10); c.stroke()


def lotus_bloom(c, x, y, s=1.0):
    lotus(c, x, y, 14 * s)


# ---------------------------------------------------------------- generic figure
def figure(c, skin=SKIN, robe_col=ROBE_RED, sash=TEAL, head='human', crown_on=True, crown_col=GOLD, beard=False,
           long_hair=True, pose='down', item=None, mood='calm', hair=True, moon_on_head=False, bun=False, short=False, t=0.0):
    feet(c, skin if skin != BLUE_SKIN else BLUE_SKIN)
    robe(c, col=robe_col, short=short)
    # back arm first
    torso(c, skin, sash)
    hx, hy = 0, -218
    if head == 'elephant': elephant_head(c, hx, hy + 2); top = hy - 36
    elif head == 'monkey': monkey_head(c, hx, hy); top = hy - 30
    else: human_head(c, skin, hx, hy, 30, beard, hair, long_hair, mood=mood); top = hy - 30
    if bun:
        ellipse(c, hx - 4, top - 10, 15, 13, HAIR, 1.5)
    if crown_on: crown(c, hx - 2, top + 8, 50, 36, crown_col)
    if moon_on_head: crescent(c, hx - 14, top + 2 - (16 if crown_on else 0), 13, CREAM, 1.0, 0.7)
    # front arm by pose
    sx, sy = 18, -176
    if pose == 'down': hxh, hyh = 26, -122
    elif pose == 'raise': hxh, hyh = 44, -238
    elif pose == 'point': hxh, hyh = 78, -178
    elif pose == 'bless': hxh, hyh = 40, -190
    elif pose == 'namaste': hxh, hyh = 30, -170
    elif pose == 'hold': hxh, hyh = 34, -150
    elif pose == 'mouth': hxh, hyh = 30, -160
    else: hxh, hyh = 26, -122
    if pose == 'namaste':
        arm(c, skin, sx, sy, hxh, hyh, 34, -150); arm(c, skin, -12, sy, hxh - 4, hyh + 2, 8, -140)
    else:
        arm(c, skin, sx, sy, hxh, hyh)
    if item == 'trident': trident(c, hxh, hyh)
    elif item == 'spear': spear(c, hxh, hyh)
    elif item == 'modak': modak(c, hxh + 2, hyh - 6)
    elif item == 'veena': veena(c, hxh - 10, hyh + 10)
    elif item == 'bow': bow(c, hxh + 6, hyh)
    elif item == 'mace': mace(c, hxh, hyh)
    elif item == 'flute': flute(c, hxh - 26, hyh - 8)
    elif item == 'lotus': lotus_bloom(c, hxh + 4, hyh - 4)
    if pose == 'bless':   # open palm facing out
        ellipse(c, hxh + 4, hyh - 4, 9, 11, skin, 1.5)


# ---------------------------------------------------------------- the cast
def shiva(c, pose='bless', item='trident', moon_on_head=True, mood='calm', t=0.0):
    figure(c, BLUE_SKIN, hexc('c9a256'), None, crown_on=False, bun=True, pose=pose, item=item, moon_on_head=moon_on_head, mood=mood)
    # snake around the neck
    c.set_source_rgb(*hexc('3e7a52')); c.set_line_width(5); c.move_to(-20, -186); c.curve_to(-4, -170, 16, -170, 22, -186); c.stroke()
    # tiger-stripe marks on the robe
    c.set_source_rgb(*INK); c.set_line_width(2.4)
    for i in range(5): y = -110 + i * 20; c.move_to(-20 + (i % 2) * 6, y); c.line_to(-4 + (i % 2) * 6, y + 4); c.stroke()


def parvati(c, pose='down', item=None, t=0.0):
    figure(c, SKIN, ROBE_RED, TEAL, pose=pose, item=item)


def ganesha(c, pose='mouth', item='modak', t=0.0):
    figure(c, ELE, ROBE_RED, TEAL, head='elephant', pose=pose, item=item)


def kartikeya(c, pose='hold', item='spear', t=0.0):
    figure(c, SKIN, TEAL, ROBE_RED, pose=pose, item=item)


def narad(c, pose='hold', item='veena', t=0.0):
    figure(c, SKIN, SAFFRON, None, crown_on=False, hair=False, long_hair=False, bun=True, pose=pose, item=item, beard=False)


def chandra(c, pose='namaste', mood='calm', glow=1.0, t=0.0):
    if glow > 0:
        g = __import__('cairocffi').RadialGradient(0, -150, 20, 0, -150, 190)
        g.add_color_stop_rgba(0, 0.9, 0.93, 1, 0.55 * glow); g.add_color_stop_rgba(1, 0.9, 0.93, 1, 0)
        c.set_source(g); c.arc(0, -150, 190, 0, 2 * math.pi); c.fill()
    figure(c, SILVER_SKIN, WHITE_R, hexc('7fa6d9'), crown_col=hexc('dfe3ee'), pose=pose, mood=mood, moon_on_head=True)


def rohini(c, pose='down', t=0.0):
    figure(c, SKIN, PINK, YELLOW, crown_col=GOLD, pose=pose, item='lotus' if pose == 'hold' else None)


def daksha(c, pose='point', mood='angry', t=0.0):
    figure(c, BROWN_SKIN, SAFFRON, ROBE_RED, beard=True, pose=pose, mood=mood)


def brahma(c, pose='bless', t=0.0):
    # side faces behind the main one
    human_head(c, GOLD_SKIN, -26, -222, 22, beard=CREAM, long_hair=False, tilak=False)
    figure(c, GOLD_SKIN, YELLOW, ROBE_RED, beard=CREAM, pose=pose)


def hanuman(c, pose='hold', item='mace', t=0.0):
    # tail
    c.set_source_rgb(*INK); c.set_line_width(9); c.move_to(-20, -40); c.curve_to(-90, -40, -80, -160, -50, -150); c.stroke()
    c.set_source_rgb(*MONKEY); c.set_line_width(6); c.move_to(-20, -40); c.curve_to(-90, -40, -80, -160, -50, -150); c.stroke()
    figure(c, MONKEY, ROBE_RED, SAFFRON, head='monkey', pose=pose, item=item)


def rama(c, pose='hold', item='bow', t=0.0):
    figure(c, hexc('6a9fd0'), YELLOW, ROBE_RED, pose=pose, item=item)


def sita(c, pose='down', t=0.0):
    figure(c, SKIN, ROBE_RED, YELLOW, pose=pose)


def lakshmana(c, pose='hold', item='bow', t=0.0):
    figure(c, SKIN, SAFFRON, TEAL, pose=pose, item=item)


def krishna(c, pose='mouth', item='flute', t=0.0):
    figure(c, hexc('4f78c8'), YELLOW, ROBE_RED, pose=pose, item=item)
    # peacock feather on the crown
    ellipse(c, 6, -268, 6, 14, TEAL, 1.2); ellipse(c, 6, -272, 3, 5, NAVY, 0)


def ravana(c, pose='point', t=0.0):
    for k, dx in enumerate((-80, -56, -32, 32, 56, 80, -104, 104, 128)):
        human_head(c, BROWN_SKIN, dx * 0.9, -226 + abs(dx) * 0.05, 22, beard=HAIR, long_hair=False, tilak=False, mood='angry')
        crown(c, dx * 0.9, -250 + abs(dx) * 0.05, 34, 24)
    figure(c, BROWN_SKIN, hexc('3b2a55'), ROBE_RED, beard=True, pose=pose, mood='angry')


def sage(c, pose='bless', t=0.0):
    figure(c, SKIN, SAFFRON, None, crown_on=False, hair=False, long_hair=False, bun=True, beard=CREAM, pose=pose)


def king(c, pose='down', robe_col=ROBE_RED, t=0.0):
    figure(c, SKIN, robe_col, YELLOW, beard=True, pose=pose)


# ---------------------------------------------------------------- animals and props
def mouse(c, t=0.0):
    ellipse(c, 0, -12, 22, 13, hexc('9aa0aa'))
    ellipse(c, 20, -18, 9, 8, hexc('9aa0aa')); ellipse(c, 16, -27, 5, 5, hexc('c7b8be'), 1.2)
    ellipse(c, 24, -20, 1.6, 1.6, INK, 0)
    c.set_source_rgb(*INK); c.set_line_width(1.6); c.move_to(-22, -10); c.curve_to(-40, -8, -42, -24, -50, -18); c.stroke()


def peacock(c, rider=None, t=0.0, flap=0.0):
    """Peacock seen from the side with a big fanned tail of ring-chains; optional rider function."""
    for i in range(9):
        a = math.pi * (0.62 + 0.55 * i / 8) + flap * 0.05
        x1, y1 = math.cos(a) * 150, math.sin(a) * 150 - 40
        c.set_source_rgb(*hexc('2d6a4f')); c.set_line_width(2.5); c.move_to(-10, -40); c.line_to(x1, y1); c.stroke()
    for i in range(22):
        a = math.pi * (0.6 + 0.6 * i / 21) + flap * 0.05
        ellipse(c, math.cos(a) * 150, math.sin(a) * 150 - 40, 7, 7, GOLD, 1.6)
        ellipse(c, math.cos(a) * 150, math.sin(a) * 150 - 40, 3, 3, NAVY, 0)
    c.move_to(-40, -30); c.curve_to(-30, -70, 40, -70, 50, -40); c.curve_to(40, -10, -20, -6, -40, -30); c.close_path(); fill_stroke(c, NAVY)
    dotted_line(c, -30, -26, 40, -32, 9, 1.8)
    c.set_source_rgb(*INK); c.set_line_width(9); c.move_to(44, -48); c.curve_to(60, -70, 62, -90, 70, -100); c.stroke()
    c.set_source_rgb(*NAVY); c.set_line_width(6); c.move_to(44, -48); c.curve_to(60, -70, 62, -90, 70, -100); c.stroke()
    ellipse(c, 72, -102, 7, 6, NAVY, 1.4); poly(c, [(78, -104), (90, -100), (78, -98)], GOLD, 1)
    if rider: place(c, rider, 6, -50, 0.42)
    else:
        rrect(c, -24, -64, 50, 16, 7, TEAL, 1.6)


def throne(c, col=GOLD, w=150, h=70):
    c.move_to(-w / 2, 0); c.curve_to(-w / 2, -h * 1.3, w / 2, -h * 1.3, w / 2, 0); c.close_path(); fill_stroke(c, col)
    c.set_source_rgba(*INK, 0.6); c.set_line_width(2)
    for i in range(4): x = -w * 0.3 + i * w * 0.2; c.move_to(x, -h * 0.55); c.line_to(x + 12, -h * 0.5); c.stroke()
    ellipse(c, -w * 0.38, -10, 9, 9, hexc('4f78c8'), 1.5); ellipse(c, w * 0.38, -10, 9, 9, hexc('4f78c8'), 1.5)
    rrect(c, -w * 0.65, 0, w * 1.3, 18, 3, RED, 2)
    dotted_line(c, -w * 0.6, 9, w * 0.6, 9, 22, 1.8)
    poly(c, [(-w * 0.75, 18), (w * 0.75, 18), (w * 0.85, 44), (-w * 0.85, 44)], hexc('a99ad0'), 2)


def lingam(c, glow=0.0):
    if glow > 0:
        g = __import__('cairocffi').RadialGradient(0, -60, 10, 0, -60, 160)
        g.add_color_stop_rgba(0, 1, 0.86, 0.45, 0.8 * glow); g.add_color_stop_rgba(1, 1, 0.86, 0.45, 0)
        c.set_source(g); c.arc(0, -60, 160, 0, 2 * math.pi); c.fill()
    ellipse(c, 0, -8, 60, 14, hexc('5b5f6e'))
    c.move_to(-26, -14); c.line_to(-26, -70); c.curve_to(-26, -108, 26, -108, 26, -70); c.line_to(26, -14); c.close_path(); fill_stroke(c, hexc('4a4e5c'))
    c.set_source_rgb(1, 1, 1); c.set_line_width(2.5)
    for y in (-70, -62, -54): c.move_to(-18, y); c.line_to(18, y); c.stroke()
    c.set_source_rgb(*RED); c.arc(0, -48, 4, 0, 2 * math.pi); c.fill()


def plant(c, wilt=0.0, t=0.0):
    """A small flowering plant; wilt 0..1 turns it brown and droops it."""
    green = tuple(GREEN_R[i] * (1 - wilt) + hexc('8a6a3a')[i] * wilt for i in range(3))
    c.set_source_rgb(*INK); c.set_line_width(4); c.move_to(0, 0); c.curve_to(0, -40, 6 * wilt, -60, 20 * wilt, -70 + 25 * wilt); c.stroke()
    c.set_source_rgb(*green); c.set_line_width(2.5); c.move_to(0, 0); c.curve_to(0, -40, 6 * wilt, -60, 20 * wilt, -70 + 25 * wilt); c.stroke()
    for k, (dx, dy, a) in enumerate(((-14, -30, -0.7), (14, -42, 0.7), (-12, -55, -0.5))):
        c.save(); c.translate(dx * 0.4, dy); c.rotate(a + wilt * (1.2 if a > 0 else -0.4))
        ellipse(c, dx * 0.5, 0, 13, 6, green, 1.4); c.restore()
    flower = tuple(hexc('e8607a')[i] * (1 - wilt) + hexc('7a5a3a')[i] * wilt for i in range(3))
    ellipse(c, 20 * wilt, -72 + 25 * wilt, 8, 8, flower, 1.4)


def pavilion(c, w=220, h=260):
    """A palace pavilion: platform, two pillars, a dome with a finial."""
    rrect(c, -w / 2 - 10, -24, w + 20, 24, 3, hexc('a99ad0'))
    for x in (-w / 2 + 14, w / 2 - 14):
        rrect(c, x - 9, -h * 0.62, 18, h * 0.62 - 24, 4, CREAM)
    rrect(c, -w / 2, -h * 0.68, w, 22, 4, RED); dotted_line(c, -w / 2 + 6, -h * 0.68 + 11, w / 2 - 6, -h * 0.68 + 11, 20, 1.8)
    c.move_to(-w / 2 + 10, -h * 0.68); c.curve_to(-w / 2 + 10, -h * 1.05, w / 2 - 10, -h * 1.05, w / 2 - 10, -h * 0.68); c.close_path(); fill_stroke(c, GOLD)
    c.set_source_rgb(*GOLD_D); c.set_line_width(3); c.move_to(0, -h * 0.92); c.line_to(0, -h * 1.04); c.stroke()
    ellipse(c, 0, -h * 1.06, 7, 7, GOLD, 1.5)
    # hanging curtain
    c.move_to(-w / 2 + 23, -h * 0.65); c.curve_to(-w / 4, -h * 0.5, w / 4, -h * 0.5, w / 2 - 23, -h * 0.65); c.set_source_rgba(*RED, 0.9); c.set_line_width(5); c.stroke()


CAST = {'shiva': shiva, 'parvati': parvati, 'ganesha': ganesha, 'kartikeya': kartikeya, 'narad': narad, 'chandra': chandra,
        'rohini': rohini, 'daksha': daksha, 'brahma': brahma, 'hanuman': hanuman, 'rama': rama, 'sita': sita,
        'lakshmana': lakshmana, 'krishna': krishna, 'ravana': ravana, 'sage': sage, 'king': king,
        'mouse': mouse, 'peacock': peacock, 'throne': throne, 'lingam': lingam, 'plant': plant, 'pavilion': pavilion}
