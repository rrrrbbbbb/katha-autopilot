"""Animated explainer-style trial (posts nothing): flat 2D cut-out characters that move over separate
backgrounds (walk, hop, pop-in, fall), drifting clouds, typewriter gold heading, pill captions with a
yellow keyword, speech bubbles. Output: previews/trial.mp4"""
import os, io, math, time, subprocess, unicodedata, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, features
import images, voice
from render import hindi_text

W, H, FPS, XF = 1080, 1920, 30, 0.25
BASE = 1500   # where characters' feet stand
CH = ('full body, one single character, centered, isolated on a plain flat white background, no ground, no shadow, '
      'flat 2D vector illustration, clean simple shapes, soft gradients, cute explainer animation style, Indian')
BG = ('empty scene with no people and no animals, flat 2D vector illustration background, soft gradient sky, simple clean '
      'shapes, explainer animation style, vertical 9:16, no text, no letters')
BOY = 'a slim 16-year-old Indian boy sage, short black hair, bare chest, saffron dhoti, rudraksha beads'
ART = {
    'b_ashram': (BG, 'a peaceful forest hermitage with a small thatched hut, dusk sky with pink and orange clouds, green hills'),
    'b_temple': (BG, 'inside an ancient Indian stone temple at night, warm oil lamps on the walls, stone pillars, plain stone floor'),
    'b_forest': (BG, 'a dark forest path at midnight under a big full moon, purple and blue tones'),
    'c_parents': (CH, 'an old Indian sage with a long white beard and saffron robe and his wife in a red sari, standing side by side with folded hands, worried faces'),
    'c_boy': (CH, f'{BOY}, standing calmly with a gentle smile'),
    'c_hug': (CH, f'{BOY}, sitting and hugging a black stone Shiva lingam tightly, eyes closed, scared'),
    'c_yama': (CH, 'Yamraj the god of death with dark green skin, golden crown and black clothes, riding a big black buffalo, holding a rope noose, side view walking to the left'),
    'c_shiva': (CH, 'Lord Shiva with blue skin, matted hair with a crescent moon, snake around the neck, tiger-skin cloth, holding a trident, powerful angry pose, facing forward'),
}
LINES = [('ऋषि मृकंडु को वरदान मिला पुत्र होगा पर आयु सिर्फ़ 16 साल', 'सिर्फ़', [0, 1]),
         ('सोलहवें साल बालक मार्कंडेय शिवलिंग से लिपट गए', 'शिवलिंग', [2]),
         ('आधी रात यमराज भैंसे पर आए और मौत का फंदा फेंका', 'फंदा', [3]),
         ('तभी शिवलिंग फटा और स्वयं महाकाल प्रकट हुए', 'महाकाल', [4])]
# scene: background, heading, bubble, [(character, x (0-1), height px, motion, delay s)]
SCENES = [
    ('b_ashram', 'वरदान', None, [('c_parents', .5, 900, 'pop', 0)]),
    ('b_ashram', 'सिर्फ़ 16 साल', ('मेरा बेटा', .30, 640), [('c_parents', .30, 760, 'idle', 0), ('c_boy', .74, 800, 'hop', .2)]),
    ('b_temple', 'अंतिम रात', None, [('c_hug', .5, 880, 'tremble', 0)]),
    ('b_forest', 'यमराज आए', ('चलो बालक', .55, 520), [('c_yama', .5, 900, 'walk', 0)]),
    ('b_temple', 'महाकाल', ('मेरे भक्त को मत छूना', .55, 380),
     [('c_hug', .22, 560, 'tremble', 0), ('c_yama', .86, 620, 'fall', .9), ('c_shiva', .55, 1150, 'glow', 0)]),
]
TITLE, SUB = 'यमराज भी हार गए', 'मार्कंडेय की अनकही कथा'

os.makedirs('trial/anim', exist_ok=True); os.makedirs('previews', exist_ok=True)
sess = None
art = {}
OFF = set()
for k, (style, desc) in ART.items():
    p = f'trial/anim/{k}.png'
    if not os.path.exists(p):
        w, h = (768, 1344) if k.startswith('b_') else (768, 1024)
        for attempt in range(8):
            if 'cf' not in OFF:
                try:
                    im = Image.open(io.BytesIO(images._cloudflare(f'{desc}. {style}', 777 + attempt, w, h, images.CF_MODEL))).convert('RGB'); break
                except Exception as e:
                    print(k, 'cloudflare:', str(e)[:100]); OFF.add('cf')
            im, err = images._get(f'{desc}. {style}', 777 + attempt, 'flux', '', '')   # free Pollinations: 1 picture per 45 s
            time.sleep(50)
            if im is not None: im = im.convert('RGB'); break
            print(k, 'pollinations:', str(err)[:120])
        else: raise SystemExit(f'{k}: no picture')
        if k.startswith('c_'):
            from rembg import remove, new_session
            sess = sess or new_session('isnet-general-use')
            im = remove(im, session=sess); im = im.crop(im.getchannel('A').point(lambda a: 255 if a > 40 else 0).getbbox())
        im.save(p); print('made', k, im.size)
    art[k] = Image.open(p).convert('RGBA' if k.startswith('c_') else 'RGB')

def cover(im, z=1.0, dx=0):
    s = max(W / im.width, H / im.height) * 1.08 * z; big = im.resize((round(im.width * s), round(im.height * s)), Image.BILINEAR)
    x = (big.width - W) / 2 + dx; y = (big.height - H) / 2
    return big.crop((int(x), int(y), int(x) + W, int(y) + H))

def sized(k, h):
    im = art[k]; return im.resize((max(1, round(im.width * h / im.height)), h), Image.LANCZOS)
cache = {}
def char(k, h):
    if (k, h) not in cache: cache[(k, h)] = sized(k, h)
    return cache[(k, h)]

wav, times, dur = voice.make([hindi_text(l) for l, _, _ in LINES], 'hi-IN-SwaraNeural', '-6%', 'trial/voice')
with wave.open(wav) as w_: sr = w_.getframerate(); v = np.frombuffer(w_.readframes(w_.getnframes()), np.int16) / 32768
t_ = np.arange(len(v)) / sr; drone = np.zeros_like(t_)
for f0, amp in ((130.8, 1), (196.0, .6), (261.6, .5), (65.4, .7)):
    for hh in range(1, 6): drone += amp / hh * np.sin(2 * np.pi * f0 * hh * t_) * (0.6 + 0.4 * np.sin(2 * np.pi * (0.25 + hh * .07) * t_))
drone *= 0.06 / np.abs(drone).max() * np.minimum(1, np.minimum(t_, t_[-1] - t_) / 1.5)
voice.write_wav(wav, v + drone)

lay = ImageFont.Layout.RAQM if features.check('raqm') else ImageFont.Layout.BASIC
F = lambda s: ImageFont.truetype('NotoDeva.ttf', s, layout_engine=lay)
fcap, ftitle, fsub, fhead, fbub = F(60), F(132), F(58), F(100), F(54)
YEL, WHITE, GOLD = (255, 214, 64), (255, 255, 255), (240, 200, 110)

# soft clouds that drift across every scene
def cloud(w):
    im = Image.new('RGBA', (w, w // 2), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    for cx, cy, r in ((.3, .6, .22), (.5, .45, .28), (.7, .6, .2)): d.ellipse(((cx - r) * w, (cy - r) * w / 2 * 1.6, (cx + r) * w, (cy + r) * w / 2 * 1.6), fill=(255, 255, 255, 120))
    return im.filter(ImageFilter.GaussianBlur(w // 30))
CLOUDS = [(cloud(520), 180, 14), (cloud(380), 420, -9), (cloud(600), 720, 6)]

def clusters(s):   # Devanagari letters with their vowel signs, for the typewriter
    out = []
    for ch in s:
        if out and (unicodedata.category(ch) in ('Mn', 'Mc') or out[-1].endswith('्')): out[-1] += ch
        else: out.append(ch)
    return out

def ease(k): k = min(1, max(0, k)); return k * k * (3 - 2 * k)
def pop(k): k = min(1, max(0, k)); return 1 + 1.6 * (k - 1) ** 3 + 0.6 * (k - 1) ** 2 if k < 1 else 1

def put(fr, im, cx, base, scale=1.0, rot=0.0, alpha=1.0):
    if scale != 1: im = im.resize((max(1, int(im.width * scale)), max(1, int(im.height * scale))), Image.BILINEAR)
    if rot: im = im.rotate(rot, resample=Image.BILINEAR, expand=True)
    if alpha < 1: a = im.getchannel('A').point(lambda x: int(x * alpha)); im = im.copy(); im.putalpha(a)
    fr.paste(im, (int(cx - im.width / 2), int(base - im.height)), im)

def glow(fr, cx, cy, r, a):
    key = (r, round(a, 2))
    if key not in cache:
        g = Image.new('RGBA', (r * 3, r * 3), (0, 0, 0, 0)); ImageDraw.Draw(g).ellipse((r // 2, r // 2, r * 5 // 2, r * 5 // 2), fill=(255, 220, 120, int(170 * a)))
        cache[key] = g.filter(ImageFilter.GaussianBlur(r // 4))
    g = cache[key]; fr.paste(g, (int(cx - g.width / 2), int(cy - g.height / 2)), g)

def caption(fr, text, key):
    d = ImageDraw.Draw(fr); text = hindi_text(text); key = hindi_text(key)
    rows, cur = [], []
    for w in text.split(' '):
        if d.textlength(' '.join(cur + [w]), font=fcap) > 860 and cur: rows.append(cur); cur = [w]
        else: cur.append(w)
    rows.append(cur); y = 1610
    for r in rows:
        tw = d.textlength(' '.join(r), font=fcap); x = (W - tw) / 2
        d.rounded_rectangle((x - 26, y - 46, x + tw + 26, y + 42), radius=18, fill=(28, 24, 30))
        for w in r:
            d.text((x, y), w, font=fcap, fill=YEL if key in w else WHITE, anchor='lm'); x += d.textlength(w + ' ', font=fcap)
        y += 96

def bubble(fr, text, cx, cy, k):
    if k <= 0: return
    text = hindi_text(text); d0 = ImageDraw.Draw(Image.new('RGB', (1, 1))); tw = d0.textlength(text, font=fbub)
    bw, bh = int(tw + 70), 108; im = Image.new('RGBA', (bw, bh + 30), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, bw - 1, bh), radius=50, fill=(255, 255, 255, 245))
    d.polygon([(bw * .35, bh - 4), (bw * .35 + 40, bh - 4), (bw * .35 + 8, bh + 28)], fill=(255, 255, 255, 245))
    d.text((bw / 2, bh / 2), text, font=fbub, fill=(30, 30, 40), anchor='mm')
    s = pop(k); im = im.resize((max(1, int(bw * s)), max(1, int((bh + 30) * s))), Image.BILINEAR)
    fr.paste(im, (int(cx * W - im.width / 2), int(cy - im.height / 2)), im)

starts = []
for i, (_, _, sc) in enumerate(LINES):
    a0 = 0.0 if i == 0 else times[i][0] - 0.15
    a1 = times[i + 1][0] - 0.15 if i + 1 < len(LINES) else dur
    for j in range(len(sc)): starts.append(a0 + (a1 - a0) * j / len(sc))

def scene(i, t):   # t = seconds since the scene started
    bg, head, bub, chars = SCENES[i]
    fr = cover(art[bg], 1.0 + 0.012 * t, (i % 2 * 2 - 1) * 6 * t).convert('RGBA')
    for im, y, sp in CLOUDS: fr.paste(im, (int((sp * (t + i * 3) * 4) % (W + im.width) - im.width), y), im)
    for k, x, h, mo, dl in chars:
        tt = t - dl; im = char(k, h); cx = x * W
        if tt < 0 and mo in ('pop', 'hop', 'glow'): continue
        if mo == 'idle': put(fr, im, cx, BASE + 5 * math.sin(t * 2.4), 1 + 0.008 * math.sin(t * 2.4))
        elif mo == 'pop': put(fr, im, cx, BASE, pop(tt / 0.45) * (1 + 0.008 * math.sin(t * 2.4)))
        elif mo == 'hop': put(fr, im, cx, BASE - 60 * abs(math.sin(min(tt, 1.0) * math.pi * 2)) * (tt < 1), pop(tt / 0.35))
        elif mo == 'tremble': put(fr, im, cx + 4 * math.sin(t * 40), BASE, 1, 1.2 * math.sin(t * 23))
        elif mo == 'walk':
            cx = W * (1.25 - 0.8 * ease(t / 2.6)); step = abs(math.sin(t * 7)) if t < 2.6 else 0
            put(fr, im, cx, BASE - 22 * step, 1, 2.5 * math.sin(t * 7) * (t < 2.6))
        elif mo == 'fall':
            k2 = ease(tt / 0.8) if tt > 0 else 0
            put(fr, im, cx + 120 * k2, BASE + 200 * k2, 1, -75 * k2, 1 - 0.3 * k2)
        elif mo == 'glow':
            glow(fr, cx, BASE - h * .55, int(h * .55), min(1, tt / .5) * (0.85 + 0.15 * math.sin(t * 5)))
            put(fr, im, cx, BASE + (1 - ease(tt / .6)) * 150, pop(tt / .5))
    return fr, head, bub

n = int(dur * FPS)
ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                       '-i', wav, '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-shortest',
                       'previews/trial.mp4'], stdin=subprocess.PIPE)
for f in range(n):
    t = f / FPS
    i = max(j for j in range(len(starts)) if starts[j] <= t); st = starts[i]
    fr, head, bub = scene(i, t - st)
    end = starts[i + 1] if i + 1 < len(starts) else dur + 9
    if t > end - XF: fr = Image.blend(fr, scene(i + 1, 0)[0], (t - (end - XF)) / XF)
    d = ImageDraw.Draw(fr)
    if t < 1.4:
        d.text((W / 2, 300), hindi_text(TITLE), font=ftitle, fill=YEL, anchor='mm', stroke_width=8, stroke_fill=(20, 10, 0))
        d.text((W / 2, 440), hindi_text(SUB), font=fsub, fill=WHITE, anchor='mm', stroke_width=5, stroke_fill=(20, 10, 0))
    else:
        cl = clusters(hindi_text(head)); shown = ''.join(cl[:int((t - max(st, 1.4)) / 0.07) + 1])
        d.text((W / 2, 250), shown, font=fhead, fill=GOLD, anchor='mm', stroke_width=4, stroke_fill=(40, 25, 10))
        if bub: bubble(fr, bub[0], bub[1], bub[2], (t - st - 0.6) / 0.3)
    li = max([j for j, (s, e) in enumerate(times) if s - 0.1 <= t] or [0])
    if t >= times[0][0] - 0.1: caption(fr, LINES[li][0], LINES[li][1])
    ff.stdin.write(fr.convert('RGB').tobytes())
ff.stdin.close(); ff.wait()
print('done', round(dur, 1), 's')
