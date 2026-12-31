"""Vertical reel from 9:16 paintings: slow zoom/pan per shot, crossfades, golden dust, vignette, caption boxes at the top."""
import math, re, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, features

W, H, FPS, XF = 1080, 1920, 24, 0.25
DUST = True        # golden dust particles
TOP_CAPS = False
PARALLAX = False
LIVING = False        # 'living painting' motion (living.py): breathing, sway, 3D camera, scene particles
SCENE_TEXT = []       # picture prompts, to choose each scene's particles
CLIPS = {}            # picture index -> animated clip (manual_clips/): played in place of the still picture
PART = None
END_CTA = True       # big 'कमेंट में लिखिए जय श्री ...' card over the last line
COVER_TITLE = True   # big title card over the first seconds (PART adds a 'भाग N' badge)
CAP_Y = 1360
FRAME = False   # Pichwai look: red/blue star border + cream ribbon captions   # lower third: keeps faces in the painting clear (above Instagram's bottom buttons)


def ease(k): k = min(1, max(0, k)); return k * k * (3 - 2 * k)


def _cover(path):
    im = Image.open(path).convert('RGB'); s = max(W / im.width, H / im.height) * 1.25
    im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS).filter(ImageFilter.UnsharpMask(2, 50, 2))
    return im


def _glow(r):
    g = np.mgrid[-r:r + 1, -r:r + 1]; a = np.exp(-(g[0] ** 2 + g[1] ** 2) / (2 * (r / 2.6) ** 2))
    return (a[..., None] * np.array([255, 205, 120])).astype(np.float32)


DEVA_DIGITS = str.maketrans('0123456789', '०१२३४५६७८९')


def hindi_text(t):
    return re.sub(r'\s*[-\u2010-\u2015]+\s*', ' ', t.translate(DEVA_DIGITS).replace('%', ' प्रतिशत').replace('/', ' '))   # the Devanagari font has no dash glyphs


def _frame_overlay():
    """Static red/blue border with gold stars and a gold inner line (RGBA, drawn once)."""
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    B, GOLD, RED, BLUE, CREAM = 64, (214, 170, 70, 255), (190, 48, 42, 255), (34, 50, 136, 255), (246, 236, 210, 255)
    for side in range(4):
        horiz = side < 2; n = 12 if horiz else 20; L = W if horiz else H
        for k in range(n):
            a, b = k * L / n, (k + 1) * L / n
            box = [(a, 0, b, B), (a, H - B, b, H), (0, a, B, b), (W - B, a, W, b)][side]
            d.rectangle(box, fill=RED if k % 2 else BLUE)
            cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
            pts = [(a + (b - a) * t / 8, cy + (7 if t % 2 else -7)) for t in range(9)] if horiz else [(cx + (7 if t % 2 else -7), a + (b - a) * t / 8) for t in range(9)]
            d.line(pts, fill=CREAM, width=3)
    def star(x, y, r):
        d.polygon([(x + (r if i % 2 == 0 else r * .42) * math.cos(i * math.pi / 8), y + (r if i % 2 == 0 else r * .42) * math.sin(i * math.pi / 8)) for i in range(16)], fill=GOLD, outline=(90, 60, 20, 255))
    for k in range(7): star(k * W / 6, B / 2, 20); star(k * W / 6, H - B / 2, 20)
    for k in range(11): star(B / 2, k * H / 10, 20); star(W - B / 2, k * H / 10, 20)
    d.rectangle((B - 5, B - 5, W - B + 4, H - B + 4), outline=GOLD, width=5)
    return np.asarray(im, dtype=np.float32)


def render(images, shots, times, dur, lines_text, lang, font_dir, audio, out, handle='', log=print, hook=''):
    """images: paths; shots: image index per line; times: (start, end) per line"""
    imgs = {k: _cover(images[k]) for k in sorted(set(shots))}
    deps = {}
    scenes = {}
    if PARALLAX or LIVING:
        try:
            import depth, cv2
            for k, im in imgs.items(): deps[k] = Image.fromarray(depth.depth(im), 'F')
            gx, gy = np.meshgrid(np.arange(W, dtype=np.float32), np.arange(H, dtype=np.float32))
            if LIVING:
                import living
                for k in imgs: scenes[k] = living.Scene(W, H, living.kinds_for(SCENE_TEXT[k] if k < len(SCENE_TEXT) else ''), seed=k)
                log('  living motion: ' + ', '.join(f'{k + 1}:{"/".join(sc.kinds)}' for k, sc in scenes.items()))
        except Exception as e:
            log(f'  parallax off: {e}'); deps = {}; scenes = {}
    # one shot per run of lines with the same image
    segs = []
    for i, k in enumerate(shots):
        if segs and segs[-1]['img'] == k: segs[-1]['lines'].append(i)
        else: segs.append({'img': k, 'lines': [i]})
    for j, s in enumerate(segs):
        s['t0'] = 0.0 if j == 0 else times[s['lines'][0]][0] - 0.1
    for j, s in enumerate(segs):
        s['t1'] = segs[j + 1]['t0'] if j + 1 < len(segs) else dur
        mode = j % 4  # alternate motions: in, out, pan right, pan left
        s['dir'] = 1 if j % 2 == 0 else -1
        s['mv'] = [((0.5, 0.5, 1.0), (0.5, 0.48, 1.12)), ((0.5, 0.45, 1.14), (0.5, 0.5, 1.02)),
                   ((0.42, 0.5, 1.12), (0.58, 0.48, 1.12)), ((0.58, 0.48, 1.12), (0.42, 0.5, 1.12))][mode]

    import tempfile
    for j, s in enumerate(segs):   # animated clips: fit each to its shot (cover-crop, play up to 1.25x faster, never slow motion; a short clip plays forward then back)
        src = CLIPS.get(s['img'])
        if not src: continue
        try:
            import cv2
            need = (s['t1'] - s['t0']) + 2 * XF
            L = float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', src], capture_output=True, text=True).stdout.strip() or 0)
            slow = min(1.0, max(0.8, need / max(L, 0.1)))
            if need > L * slow + 0.3:   # longer shot than the clip: forward + backward loop, no frozen frame
                bo = tempfile.mktemp(suffix='.mp4')
                subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', src, '-an', '-filter_complex', '[0:v]split[a][b];[b]reverse,trim=start_frame=1[r];[a][r]concat=n=2:v=1[o]',
                                '-map', '[o]', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '14', bo], check=True)
                src = bo; L = 2 * L
            fit = tempfile.mktemp(suffix='.mp4')
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-stream_loop', '-1', '-i', src, '-an', '-vf',
                            f'scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,crop={W}:{H},unsharp=5:5:0.6,setpts={slow:.3f}*PTS,fps={FPS}',
                            '-t', f'{need:.2f}', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '12', fit], check=True)
            s['cap'] = cv2.VideoCapture(fit); s['ci'] = -1; s['cf'] = None; s['c0'] = s['t0'] - XF
            log(f'  picture {s["img"] + 1}: animated clip ({L:.1f}s, speed {1 / slow:.2f}x)')
        except Exception as e:
            log(f'  picture {s["img"] + 1}: clip not usable ({str(e)[:120]}), using the still picture')

    if deps:   # with depth parallax doing the work, keep the flat camera move gentle
        for s in segs: (a, b) = s['mv']; s['mv'] = ((a[0], a[1], 1.04 + (a[2] - 1) * 0.4), (b[0], b[1], 1.04 + (b[2] - 1) * 0.4))

    def frame(s, t):
        if 'cap' in s:
            idx = max(0, int((t - s['c0']) * FPS))
            while s['ci'] < idx:
                ok, fr = s['cap'].read()
                if not ok: break
                s['cf'] = fr; s['ci'] += 1
            if s['cf'] is not None: return s['cf'][..., ::-1].astype(np.float32)
        (cx0, cy0, z0), (cx1, cy1, z1) = s['mv']; k = ease((t - s['t0'] + XF / 2) / (s['t1'] - s['t0'] + XF))
        cx, cy, z = cx0 + (cx1 - cx0) * k, cy0 + (cy1 - cy0) * k, z0 + (z1 - z0) * k
        im = imgs[s['img']]; Ws, Hs = im.size
        # window that is z times smaller than the largest 9:16 window
        wh0 = min(Hs, Ws * H / W); wh = wh0 / z; ww = wh * W / H; sc = wh / H   # works for 9:16 and 16:9
        left = min(max(cx * Ws - ww / 2, 0), Ws - ww); top_ = min(max(cy * Hs - wh / 2, 0), Hs - wh)
        f = np.asarray(im.transform((W, H), Image.AFFINE, (sc, 0, left, 0, sc, top_), resample=Image.BILINEAR), dtype=np.float32)
        if s['img'] in deps:
            dm = np.asarray(deps[s['img']].transform((W, H), Image.AFFINE, (sc, 0, left, 0, sc, top_), resample=Image.BILINEAR), dtype=np.float32)
            # near parts drift sideways and come forward more than the far background, like a slow camera move through the scene
            if s['img'] in scenes: return scenes[s['img']].warp(f, dm, t, k, s['dir'], gx, gy)
            side = s['dir'] * 34 * (k - 0.5); push = 0.055 * k
            mx = gx - dm * side - (gx - W / 2) * dm * push; my = gy - (gy - H * 0.55) * dm * push
            f = cv2.remap(f, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        return f

    yy, xx = np.mgrid[0:H, 0:W]; d = np.sqrt(((xx - W / 2) / (W * 0.75)) ** 2 + ((yy - H * 0.52) / (H * 0.7)) ** 2)
    vig = (1 - 0.5 * np.clip(d - 0.35, 0, 1) ** 1.6)[..., None].astype(np.float32)
    spr = [_glow(r) for r in (6, 9, 13)]; rng = np.random.default_rng(7)
    P = [(rng.random(), rng.random(), 0.02 + rng.random() * 0.05, rng.random() * 6.28, int(rng.integers(0, 3)), 0.25 + rng.random() * 0.45) for _ in range(50)]

    def dust(f, t):
        for (x0, y0, sp, ph, si, a) in P:
            y = ((y0 - t * sp) % 1.0) * (H + 80) - 40; x = (x0 * W + math.sin(t * 0.7 + ph) * 30) % W
            s = spr[si]; r = s.shape[0] // 2; xi, yi = int(x), int(y)
            x1, x2, y1, y2 = max(xi - r, 0), min(xi + r + 1, W), max(yi - r, 0), min(yi + r + 1, H)
            if x1 < x2 and y1 < y2:
                f[y1:y2, x1:x2] += s[y1 - (yi - r):y2 - (yi - r), x1 - (xi - r):x2 - (xi - r)] * a * (0.6 + 0.4 * math.sin(t * 3 + ph * 5))

    # captions: 4-6 word chunks, timed by characters within the line
    raqm = features.check('raqm')
    if lang == 'hi' and not raqm: log('WARNING: libraqm missing, Hindi letters may render incorrectly')
    lay = ImageFont.Layout.RAQM if raqm else ImageFont.Layout.BASIC
    font = ImageFont.truetype(f'{font_dir}/' + ('NotoDeva.ttf' if lang == 'hi' else 'Inter-ExtraBold.otf'), (46 if TOP_CAPS else 58) if lang == 'hi' else (44 if TOP_CAPS else 54), layout_engine=lay)
    small = ImageFont.truetype(f'{font_dir}/Inter-ExtraBold.otf', 34)
    clean = (lambda w: re.sub(r'[,:;।?!"\'‘’“”…]', '', re.sub(r'[—–]', ' ', hindi_text(w)))) if lang == 'hi' else (lambda w: w)
    chunks = []
    maxw = 6
    for li, text in enumerate(lines_text):
        ws = text.split(); s0, e0 = times[li]; total = sum(len(w) + 1 for w in ws); acc = 0; cur = []
        for j, w in enumerate(ws):
            cur.append(w)
            if j == len(ws) - 1 or len(cur) >= maxw or (len(cur) >= 3 and w[-1] in ',:;।'):
                c0 = s0 + (e0 - s0) * acc / total; acc += sum(len(x) + 1 for x in cur)
                chunks.append({'line': li, 's': c0 - 0.05, 'end_line': e0, 'text': ' '.join(clean(x) for x in cur).strip()}); cur = []
    for k, c in enumerate(chunks):
        nx = chunks[k + 1]['s'] if k + 1 < len(chunks) else dur
        c['e'] = nx if k + 1 == len(chunks) or chunks[k + 1]['line'] == c['line'] or nx - c['end_line'] < 0.6 else c['end_line'] + 0.35

    def cap_img(text):
        dr = ImageDraw.Draw(Image.new('RGBA', (10, 10))); lines_, cur = [], ''
        for w in text.split(' '):
            t2 = (cur + ' ' + w).strip()
            if dr.textlength(t2, font=font) > 820 and cur: lines_.append(cur); cur = w
            else: cur = t2
        lines_.append(cur)
        lh = int(font.size * 1.45); tw = max(dr.textlength(l, font=font) for l in lines_)
        bw, bh = (int(tw + 56), int(lh * len(lines_) + 28)) if TOP_CAPS else (int(tw + 76), int(lh * len(lines_) + 44))
        if FRAME:   # cream ribbon with folded tails, dark text
            bw = max(bw, 560); tail = 70; im = Image.new('RGBA', (bw + 2 * tail, bh + 24), (0, 0, 0, 0)); d2 = ImageDraw.Draw(im)
            ink, back = (80, 55, 30, 255), (222, 206, 166, 255)
            for x1, x2 in ((0, tail + 10), (bw + 2 * tail, bw + tail - 10)):
                d2.polygon([(x1, 24), (x2, 24), (x2, bh + 22), (x1, bh + 22), ((x1 + x2) / 2 + (-12 if x1 == 0 else 12) * 0 + (18 if x1 == 0 else -18), (bh + 46) / 2)], fill=back, outline=ink)
            d2.rectangle((tail, 0, tail + bw, bh), fill=(247, 238, 214, 255), outline=ink, width=4)
            for i, l in enumerate(lines_): d2.text((tail + bw / 2, 22 + lh * i + lh / 2), l, font=font, fill=(62, 32, 20, 255), anchor='mm')
            return np.asarray(im, dtype=np.float32)
        im = Image.new('RGBA', (bw, bh), (0, 0, 0, 0)); d2 = ImageDraw.Draw(im)
        if TOP_CAPS: d2.rounded_rectangle((0, 0, bw - 1, bh - 1), radius=16, fill=(26, 22, 34, 225))
        else: d2.rounded_rectangle((0, 0, bw - 1, bh - 1), radius=30, fill=(18, 16, 38, 205), outline=(242, 194, 48, 110), width=2)
        for i, l in enumerate(lines_): d2.text((bw / 2, (14 if TOP_CAPS else 22) + lh * i + lh / 2), l, font=font, fill=(255, 255, 255, 255), anchor='mm')
        return np.asarray(im, dtype=np.float32)
    for c in chunks: c['img'] = cap_img(c['text'])
    tag = None
    if handle:
        ti = Image.new('RGBA', (600, 60), (0, 0, 0, 0)); ImageDraw.Draw(ti).text((300, 30), handle, font=small, fill=(255, 255, 255, 150), anchor='mm')
        tag = np.asarray(ti, dtype=np.float32)

    # big hook title for the first seconds: it is what people see while scrolling and in the Shorts grid
    hook_img = None
    hook = re.sub(r'[^\u0000-\uFFFF]|[\uFE00-\uFE0F\u200d]|#\w+', '', hook).strip()
    import unicodedata; hook = ''.join(ch for ch in hook if unicodedata.category(ch) != 'So').strip()   # symbols/emoji the font cannot draw
    hook = re.sub(r'^(भाग|Part)\s*\d+\s*:?\s*', '', hook).strip()   # the part number goes in its own badge
    if lang == 'hi': hook = re.sub(r'[?!,:;\'"‘’“”…]', '', re.sub(r'[—–]', ' ', hindi_text(hook))).strip()   # the Devanagari font has no Latin punctuation
    if hook and COVER_TITLE:
        hf = ImageFont.truetype(f'{font_dir}/' + ('NotoDeva.ttf' if lang == 'hi' else 'Inter-ExtraBold.otf'), 104 if lang == 'hi' else 92, layout_engine=lay)
        dr = ImageDraw.Draw(Image.new('RGBA', (10, 10))); hl, cur = [], ''
        for w in hook.split():
            t2 = (cur + ' ' + w).strip()
            if dr.textlength(t2, font=hf) > 900 and cur: hl.append(cur); cur = w
            else: cur = t2
        hl.append(cur); lh = int(hf.size * 1.4); top = 130 if PART else 60; bh = lh * len(hl) + top + 60
        hi_ = Image.new('RGBA', (W, bh), (0, 0, 0, 0)); g = Image.new('L', (W, bh), 0); gd = ImageDraw.Draw(g)
        for y in range(bh): gd.line((0, y, W, y), fill=int(175 * math.sin(math.pi * y / bh)))
        hi_.paste(Image.new('RGBA', (W, bh), (12, 6, 4, 255)), (0, 0), g); d3 = ImageDraw.Draw(hi_)
        for i, l in enumerate(hl):
            y = top + lh * i + lh / 2
            d3.text((W / 2, y + 4), l, font=hf, fill=(0, 0, 0, 200), anchor='mm', stroke_width=6, stroke_fill=(0, 0, 0, 200))
            d3.text((W / 2, y), l, font=hf, fill=(255, 226, 150, 255) if i == len(hl) - 1 else (255, 255, 255, 255), anchor='mm', stroke_width=3, stroke_fill=(40, 15, 5, 255))
        if PART:   # saffron 'भाग 1/3' badge above the title, like series covers
            bf = ImageFont.truetype(f'{font_dir}/' + ('NotoDeva.ttf' if lang == 'hi' else 'Inter-ExtraBold.otf'), 54, layout_engine=lay)
            nf = ImageFont.truetype(f'{font_dir}/Inter-ExtraBold.otf', 48)   # the Devanagari font has no Latin digits or '/'
            parts_ = [(f'भाग {PART[0]}'.translate(DEVA_DIGITS), bf)] if lang == 'hi' else [(f'PART {PART[0]}', nf)]
            if PART[1]: parts_ += [('/', nf), (f'{PART[1]}'.translate(DEVA_DIGITS), bf)] if lang == 'hi' else [(f'/{PART[1]}', nf)]
            lens = [d3.textlength(t_, font=f_) for t_, f_ in parts_]
            bw_ = int(sum(lens)) + 76; x = (W - bw_) // 2 + 38
            d3.rounded_rectangle(((W - bw_) // 2, 30, (W + bw_) // 2, 112), radius=41, fill=(226, 92, 30, 255), outline=(255, 226, 150, 255), width=3)
            for (t_, f_), l_ in zip(parts_, lens): d3.text((x, 71), t_, font=f_, fill=(255, 255, 255, 255), anchor='lm'); x += l_
        hook_img = np.asarray(hi_, dtype=np.float32)
    HOOK_T = max(2.8, min(3.6, times[0][1] if times else 2.8))

    # comment card over the last line: most people watch muted, so the 'comment Jai Shri ...' ask must be seen, not only heard
    cta_img, CTA_T = None, None
    mt = re.search(r"(?:कमेंट में लिखिए|comment)\s*['‘\"“]([^'’\"”]+)['’\"”]", lines_text[-1] if lines_text else '', re.I)
    if mt and END_CTA and times:
        chant = re.sub(r'[!?,.।]', '', hindi_text(mt.group(1))).strip()
        sf = ImageFont.truetype(f'{font_dir}/' + ('NotoDeva.ttf' if lang == 'hi' else 'Inter-ExtraBold.otf'), 62, layout_engine=lay)
        bf2 = ImageFont.truetype(f'{font_dir}/' + ('NotoDeva.ttf' if lang == 'hi' else 'Inter-ExtraBold.otf'), 118, layout_engine=lay)
        top_t = 'कमेंट में लिखिए' if lang == 'hi' else 'Comment below'
        dd = ImageDraw.Draw(Image.new('RGBA', (10, 10))); cw = int(max(dd.textlength(chant, font=bf2), dd.textlength(top_t, font=sf))) + 120; ch = 300
        cimg = Image.new('RGBA', (cw, ch), (0, 0, 0, 0)); d4 = ImageDraw.Draw(cimg)
        d4.rounded_rectangle((0, 0, cw - 1, ch - 1), radius=48, fill=(150, 40, 10, 235), outline=(255, 210, 120, 255), width=6)
        d4.text((cw / 2, 78), top_t, font=sf, fill=(255, 240, 210, 255), anchor='mm')
        d4.text((cw / 2, 190), chant, font=bf2, fill=(255, 220, 120, 255), anchor='mm', stroke_width=3, stroke_fill=(60, 15, 0, 255))
        if cw > W - 40: cimg = cimg.resize((W - 40, int(ch * (W - 40) / cw)), Image.LANCZOS)
        cta_img = np.asarray(cimg, dtype=np.float32); CTA_T = times[-1][0]

    def paste(f, im, x0, y0, a=1.0):
        h, w = im.shape[:2]; al = im[..., 3:4] / 255 * a
        f[y0:y0 + h, x0:x0 + w] = f[y0:y0 + h, x0:x0 + w] * (1 - al) + im[..., :3] * al

    fr_img = _frame_overlay() if FRAME else None
    N = int(dur * FPS)
    ff = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                           '-i', audio, '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k',
                           '-movflags', '+faststart', '-shortest', out], stdin=subprocess.PIPE)
    for n in range(N):
        t = n / FPS; j = max(i for i in range(len(segs)) if segs[i]['t0'] <= t); s = segs[j]
        f = frame(s, t)
        if j + 1 < len(segs) and t > segs[j + 1]['t0'] - XF:
            a = ease((t - (segs[j + 1]['t0'] - XF)) / XF); f = f * (1 - a) + frame(segs[j + 1], t) * a
        if s['img'] in scenes and 'cap' not in s:   # scene particles fade with the crossfade
            a2 = 1 - (ease((t - (segs[j + 1]['t0'] - XF)) / XF) if j + 1 < len(segs) and t > segs[j + 1]['t0'] - XF else 0)
            scenes[s['img']].effects(f, t, a2)
            if a2 < 1 and segs[j + 1]['img'] in scenes: scenes[segs[j + 1]['img']].effects(f, t, 1 - a2)
        if not FRAME: f *= vig
        if DUST: dust(f, t)
        hooking = hook_img is not None and t < HOOK_T
        if cta_img is not None and t >= CTA_T:   # pops in, then a gentle pulse
            k = min(1, (t - CTA_T) / 0.25); ch_, cw_ = cta_img.shape[:2]
            paste(f, cta_img, (W - cw_) // 2, CAP_Y - 110 + int(12 * math.sin(6 * (t - CTA_T))), k)   # in the caption's place: faces stay clear
        if hooking:
            paste(f, hook_img, 0, 330 if not TOP_CAPS else 260, min(1, (HOOK_T - t) / 0.3))
        for c in chunks:
            if hooking or (cta_img is not None and t >= CTA_T): break
            if c['s'] <= t < c['e']:
                k = min(1, (t - c['s']) / 0.15); h, w = c['img'].shape[:2]
                paste(f, c['img'], (W - w) // 2, CAP_Y - h // 2 + int((1 - k) * 14), k * min(1, (c['e'] - t) / 0.12)); break
        if FRAME: paste(f, fr_img, 0, 0)
        if tag is not None: paste(f, tag, (W - 600) // 2 if not TOP_CAPS else W - 640, 150 if not TOP_CAPS else 58)
        f *= min(1, (dur - t) / 0.6)   # no fade-in: the very first frame is the thumbnail
        ff.stdin.write(np.clip(f, 0, 255).astype(np.uint8).tobytes())
        if n % 240 == 0: log(f'  render {n}/{N}')
    ff.stdin.close(); ff.wait()
    if ff.returncode: raise RuntimeError('ffmpeg failed')
    return out, [s['t0'] for s in segs[1:]]
