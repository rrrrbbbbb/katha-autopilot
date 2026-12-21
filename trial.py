"""10-second style trial (posts nothing): warm painted miniature pictures, title cover,
slow zoom + soft crossfades, captions with one yellow keyword. Output: previews/trial.mp4"""
import os, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFont, features
import images, voice
from render import hindi_text

W, H, FPS, XF = 1080, 1920, 30, 0.5
STYLE = ('traditional Indian miniature painting, warm painted storybook illustration, soft oil-lamp and golden '
         'hour glow, earthy terracotta ochre and gold palette, gentle textured brushwork, expressive devotional '
         'faces, detailed ancient Indian temple setting, vertical 9:16, no text, no letters, no watermark')
PROMPTS = [
    'a young boy sage Markandeya, about 16 years old, saffron dhoti, hugging a stone Shiva lingam inside a lamp-lit stone temple, eyes closed in prayer',
    'Yamraj the god of death, dark green skin, crown, riding a black buffalo, throwing a rope noose toward the boy hugging the Shiva lingam, temple doorway',
    'Lord Shiva bursting out of the Shiva lingam in fierce blue form with trident, golden light filling the temple, the boy safe at his feet, Yamraj falling back',
]
LINES = [('16 साल में मौत तय थी, फिर भी यमराज हार गए', 'मौत'),
         ('बालक मार्कंडेय शिवलिंग से लिपट गए, और यमराज ने फंदा फेंका', 'फंदा'),
         ('तभी शिवलिंग फटा, और स्वयं महाकाल प्रकट हुए', 'महाकाल')]
TITLE, SUB = 'यमराज भी हार गए', 'मार्कंडेय की अनकही कथा'

os.makedirs('trial', exist_ok=True); os.makedirs('previews', exist_ok=True)
pics = images.make(PROMPTS, STYLE, 'trial/img', seed=4242, strict=True)
wav, times, dur = voice.make([hindi_text(l) for l, _ in LINES], 'hi-IN-MadhurNeural', '+8%', 'trial/voice')

lay = ImageFont.Layout.RAQM if features.check('raqm') else ImageFont.Layout.BASIC
F = lambda s: ImageFont.truetype('NotoDeva.ttf', s, layout_engine=lay)
fcap, ftitle, fsub = F(64), F(132), F(58)
YEL, WHITE = (255, 214, 64), (255, 255, 255)

def load(p):
    im = Image.open(p).convert('RGB'); s = max(W / im.width, H / im.height) * 1.12
    return im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
srcs = [load(p) for p in pics]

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

# which picture shows when: one per voice line
starts = [0.0] + [times[i][0] - 0.2 for i in range(1, len(times))]
n = int(dur * FPS)
ff = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                       '-i', wav, '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-shortest',
                       'previews/trial.mp4'], stdin=subprocess.PIPE)
for f in range(n):
    t = f / FPS
    i = max(j for j in range(len(starts)) if starts[j] <= t)
    end = starts[i + 1] if i + 1 < len(starts) else dur
    k = (t - starts[i]) / max(0.1, end - starts[i] + XF)
    fr = shot(i, k)
    if i + 1 < len(starts) and t > end - XF:            # soft crossfade into the next picture
        a = (t - (end - XF)) / XF; fr = Image.blend(fr, shot(i + 1, 0), a)
    if t < 1.6:                                          # title cover (also the thumbnail)
        d = ImageDraw.Draw(fr)
        outlined(d, (W / 2, 330), hindi_text(TITLE), ftitle, YEL, 8)
        outlined(d, (W / 2, 470), hindi_text(SUB), fsub, WHITE, 5)
    li = max([j for j, (s, e) in enumerate(times) if s - 0.1 <= t] or [0])
    if t >= times[0][0] - 0.1: caption(fr, *LINES[li])
    ff.stdin.write(fr.tobytes())
ff.stdin.close(); ff.wait()
print('done', round(dur, 1), 's')
