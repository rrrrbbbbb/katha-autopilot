"""10-second style trial (posts nothing): warm painted miniature pictures, title cover,
slow zoom + soft crossfades, captions with one yellow keyword. Output: previews/trial.mp4"""
import os, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFont, features
import images, voice
images.CF_MODEL = '@cf/black-forest-labs/flux-2-klein-9b'   # best model for every trial picture
from render import hindi_text

W, H, FPS, XF = 1080, 1920, 30, 0.5
STYLE = ('Indian miniature painting in Pahari Kangra and Pichwai style, soft opaque gouache on handmade paper, '
         'flat soft shading, fine thin outlines, delicate graceful faces with almond eyes, muted pastel palette of '
         'indigo blue, saffron, soft pink, cream and gold, ornate patterned textiles and curtains, decorative floral details, '
         'gentle diya glow, subtle paper texture, serene devotional mood, vertical 9:16, no text, no letters, no border, '
         'no watermark, not comic, not cartoon, not anime, not 3D, not photo')
BOY = 'a slim 16-year-old Indian boy sage with short black hair, bare chest, saffron dhoti, rudraksha beads'
PROMPTS = [
    f'{BOY}, sitting on the stone floor with both arms wrapped tightly around a black stone Shiva lingam, eyes closed, tears, small lamp-lit ancient stone temple at night, only this one boy in the picture, no other people',
    f'Yamraj the god of death standing at the temple door, dark green skin, golden crown, angry red eyes, throwing a long rope noose; inside, {BOY} clings to the black Shiva lingam; the noose falls around both the boy and the lingam, only these two figures, no Shiva, no other people',
    f'Lord Shiva rising out of the black Shiva lingam, blue skin, matted hair with crescent moon, trident raised, blazing golden light; {BOY} kneels behind Shiva safely; Yamraj in green skin and crown thrown backwards onto the temple floor',
    'an old sage with white beard and his wife in a forest ashram, kneeling with folded hands before a glowing Shiva lingam, a soft divine golden light blessing them, only these two people',
    f'{BOY} sitting between his weeping old father, a white-bearded sage, and his crying mother in a small lamp-lit hut, the parents holding him, only these three people',
    'Yamraj the god of death with dark green skin and golden crown riding a huge black buffalo through a dark forest at midnight towards a small lit temple, holding a rope noose, full moon, only Yamraj and the buffalo',
]
ORDER = [3, 4, 0, 5, 1, 2]   # story order of the pictures
LINES = [('ऋषि मृकंडु को वरदान मिला पुत्र होगा पर आयु सिर्फ़ 16 साल', 'सिर्फ़', [0, 1]),
         ('सोलहवें साल बालक मार्कंडेय शिवलिंग से लिपट गए', 'शिवलिंग', [2]),
         ('आधी रात यमराज भैंसे पर आए और मौत का फंदा फेंका', 'फंदा', [3, 4]),
         ('तभी शिवलिंग फटा और स्वयं महाकाल प्रकट हुए', 'महाकाल', [5])]
HEAD = ['वरदान', 'सिर्फ़ 16 साल', 'अंतिम रात', 'यमराज आए', 'मृत्यु का फंदा', 'महाकाल']
BUBBLE = {1: 'मेरा बेटा', 4: 'चलो बालक', 5: 'मेरे भक्त को मत छूना'}
TITLE, SUB = 'यमराज भी हार गए', 'मार्कंडेय की अनकही कथा'

os.makedirs('trial', exist_ok=True); os.makedirs('previews', exist_ok=True)
pics = images.make(PROMPTS, STYLE, 'trial/img', seed=4242, strict=True)
wav, times, dur = voice.make([hindi_text(l) for l, _, _ in LINES], 'hi-IN-SwaraNeural', '-6%', 'trial/voice')

import wave
with wave.open(wav) as w_: sr = w_.getframerate(); v = np.frombuffer(w_.readframes(w_.getnframes()), np.int16) / 32768
t_ = np.arange(len(v)) / sr; drone = np.zeros_like(t_)
for f0, amp in ((130.8, 1), (196.0, .6), (261.6, .5), (65.4, .7)):
    for h in range(1, 6): drone += amp / h * np.sin(2 * np.pi * f0 * h * t_) * (0.6 + 0.4 * np.sin(2 * np.pi * (0.25 + h * .07) * t_))
drone *= 0.06 / np.abs(drone).max() * np.minimum(1, np.minimum(t_, t_[-1] - t_) / 1.5)
voice.write_wav(wav, v + drone)

lay = ImageFont.Layout.RAQM if features.check('raqm') else ImageFont.Layout.BASIC
F = lambda s: ImageFont.truetype('NotoDeva.ttf', s, layout_engine=lay)
fcap, ftitle, fsub = F(64), F(132), F(58)
YEL, WHITE = (255, 214, 64), (255, 255, 255)

def load(p):
    im = Image.open(p).convert('RGB'); s = max(W / im.width, H / im.height) * 1.12
    return im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
srcs = [load(pics[j]) for j in ORDER]
fhead = F(96); fbub = F(52)

def shot(i, k):                 # slow zoom-in with a gentle sideways drift
    im = srcs[i]; z = 1.0 + 0.10 * k
    cw, ch = W * 1.05 / z, H * 1.05 / z
    cx = (im.width - cw) / 2 + (1 if i % 2 else -1) * 25 * k; cy = (im.height - ch) / 2
    return im.crop((int(cx), int(cy), int(cx + cw), int(cy + ch))).resize((W, H), Image.BILINEAR)

def outlined(d, xy, text, font, fill, sw=6):
    d.text(xy, text, font=font, fill=fill, anchor='mm', stroke_width=sw, stroke_fill=(20, 10, 0))

def caption(base, text, key):
    d = ImageDraw.Draw(base); text = hindi_text(text).replace(',', ''); key = hindi_text(key)
    words, rows, cur = text.split(' '), [], []
    for w in words:
        if d.textlength(' '.join(cur + [w]), font=fcap) > 880 and cur: rows.append(cur); cur = [w]
        else: cur.append(w)
    rows.append(cur); y = 1380
    for r in rows:
        total = d.textlength(' '.join(r), font=fcap); x = (W - total) / 2
        for w in r:
            wl = d.textlength(w, font=fcap)
            d.text((x, y), w, font=fcap, fill=YEL if key in w else WHITE, anchor='lm', stroke_width=5, stroke_fill=(15, 8, 0))
            x += wl + d.textlength(' ', font=fcap)
        y += 92

# scene timing: each line's time is split between its pictures
starts = []
for i, (_, _, sc) in enumerate(LINES):
    a0 = 0.0 if i == 0 else times[i][0] - 0.2
    a1 = times[i + 1][0] - 0.2 if i + 1 < len(LINES) else dur
    for j in range(len(sc)): starts.append(a0 + (a1 - a0) * j / len(sc))

def pop(k): k = min(1, max(0, k)); return 1 - (1 - k) ** 3 * (1 - 1.7 * k) if k < 1 else 1

def heading(fr, text, k):
    s_ = 0.6 + 0.4 * pop(k); im = Image.new('RGBA', (W, 200), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.text((W / 2, 100), hindi_text(text), font=fhead, fill=(242, 196, 92), anchor='mm', stroke_width=7, stroke_fill=(35, 18, 5))
    im = im.resize((int(W * s_), int(200 * s_)), Image.BILINEAR); fr.paste(im, ((W - im.width) // 2, 250 - im.height // 2), im)

def bubble(fr, text, k):
    if k <= 0: return
    d0 = ImageDraw.Draw(Image.new('RGB', (1, 1))); tw = d0.textlength(hindi_text(text), font=fbub)
    bw, bh = int(tw + 70), 110; im = Image.new('RGBA', (bw, bh + 30), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, bw - 1, bh), radius=50, fill=(255, 252, 240, 240), outline=(60, 35, 10), width=4)
    d.polygon([(bw * .3, bh - 4), (bw * .3 + 40, bh - 4), (bw * .3 + 5, bh + 28)], fill=(255, 252, 240, 240))
    d.text((bw / 2, bh / 2), hindi_text(text), font=fbub, fill=(40, 22, 8), anchor='mm')
    s_ = 0.3 + 0.7 * pop(k); im = im.resize((max(1, int(im.width * s_)), max(1, int(im.height * s_))), Image.BILINEAR)
    fr.paste(im, (int(W * .52 - im.width / 2), int(560 - im.height / 2)), im)

n = int(dur * FPS)
ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                       '-i', wav, '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-shortest',
                       'previews/trial.mp4'], stdin=subprocess.PIPE)
XF = 0.3
for f in range(n):
    t = f / FPS
    i = max(j for j in range(len(starts)) if starts[j] <= t)
    end = starts[i + 1] if i + 1 < len(starts) else dur
    k = (t - starts[i]) / max(0.1, end - starts[i] + XF)
    fr = shot(i, k)
    if i + 1 < len(starts) and t > end - XF:
        a = (t - (end - XF)) / XF; fr = Image.blend(fr, shot(i + 1, 0), a)
    if t < 1.4:
        d = ImageDraw.Draw(fr)
        outlined(d, (W / 2, 330), hindi_text(TITLE), ftitle, YEL, 8)
        outlined(d, (W / 2, 470), hindi_text(SUB), fsub, WHITE, 5)
    else:
        heading(fr, HEAD[i], (t - max(starts[i], 1.4)) / 0.35)
        if i in BUBBLE: bubble(fr, BUBBLE[i], (t - starts[i] - 0.5) / 0.3)
    li = max([j for j, (s, e) in enumerate(times) if s - 0.1 <= t] or [0])
    if t >= times[0][0] - 0.1: caption(fr, LINES[li][0], LINES[li][1])
    ff.stdin.write(fr.tobytes())
ff.stdin.close(); ff.wait()
print('done', round(dur, 1), 's')
