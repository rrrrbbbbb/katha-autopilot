"""Long 16:9 YouTube videos from a script in longform/<id>.json.

Each picture fills the frame height, sharp in the middle, over a soft blurred copy of itself; each chapter gets a
title card; the description gets chapter timestamps (YouTube turns them into clickable chapters).

    python longform.py longform/long-01-sampurna-ramayana.json [--dry-run]
"""
import os, re, json, glob, argparse, shutil, subprocess
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageEnhance, features
import voice, audio, render, youtube

ROOT = os.path.dirname(os.path.abspath(__file__))
W, H = 1920, 1080
NUM = ['एक', 'दो', 'तीन', 'चार', 'पाँच', 'छह', 'सात', 'आठ', 'नौ', 'दस']
LAY = ImageFont.Layout.RAQM if features.check('raqm') else ImageFont.Layout.BASIC


def font(size, latin=False):
    return ImageFont.truetype(f"{ROOT}/{'Inter-ExtraBold.otf' if latin else 'NotoDeva.ttf'}", size, layout_engine=LAY)


def backdrop(im):
    s = max(W / im.width, H / im.height)
    bg = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
    bg = bg.crop(((bg.width - W) // 2, (bg.height - H) // 2, (bg.width - W) // 2 + W, (bg.height - H) // 2 + H))
    bg = bg.resize((W // 8, H // 8)).filter(ImageFilter.GaussianBlur(6)).resize((W, H), Image.BICUBIC)
    return ImageEnhance.Brightness(bg).enhance(0.45)


def slide(path, out):
    im = Image.open(path).convert('RGB')
    bg = backdrop(im)
    if im.width / im.height >= W / H * 0.95:   # already wide: fill the frame
        bg = backdrop(im); s = max(W / im.width, H / im.height)
        fg = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
        bg.paste(fg, ((W - fg.width) // 2, (H - fg.height) // 2))
    else:
        s = H / im.height; fg = im.resize((round(im.width * s), H), Image.LANCZOS)
        sh = Image.new('L', (W, H), 0); ImageDraw.Draw(sh).rectangle(((W - fg.width) // 2 - 10, 0, (W + fg.width) // 2 + 10, H), fill=170)
        bg.paste((0, 0, 0), (0, 0), sh.filter(ImageFilter.GaussianBlur(28)))
        bg.paste(fg, ((W - fg.width) // 2, 0))
    bg.save(out, quality=94); return out


def card(next_img, n, title, out):
    bg = backdrop(Image.open(next_img).convert('RGB'))
    bg = ImageEnhance.Brightness(bg).enhance(0.8)
    d = ImageDraw.Draw(bg)
    d.text((W / 2, H / 2 - 120), f'अध्याय {n}', font=font(64), fill=(240, 200, 120), anchor='mm')
    d.line((W / 2 - 160, H / 2 - 60, W / 2 + 160, H / 2 - 60), fill=(240, 200, 120), width=3)
    d.text((W / 2, H / 2 + 40), title, font=font(110), fill=(255, 255, 255), anchor='mm', stroke_width=4, stroke_fill=(40, 15, 5))
    bg.save(out, quality=94); return out


def thumbnail(img, words, out):
    bg = slide(img, out + '.tmp.jpg'); bg = Image.open(bg).resize((1280, 720), Image.LANCZOS)
    d = ImageDraw.Draw(bg)
    for i, w in enumerate(words):
        f = font(120 if i == len(words) - 1 else 84)
        y = 470 + i * 130 - (len(words) - 1) * 65
        d.text((640, y), w, font=f, fill=(255, 214, 120) if i == len(words) - 1 else (255, 255, 255), anchor='mm', stroke_width=8, stroke_fill=(30, 8, 2))
    bg.save(out, quality=92); os.remove(out + '.tmp.jpg'); return out


def expand(script, work):
    """-> lines, shots, slide paths, chapter-start line indexes"""
    lines, shots, slides, chapters, cache = [], [], [], [], {}
    segs = script['segments']; n = 0

    def img_index(path):
        if path not in cache:
            cache[path] = len(slides); slides.append(slide(path, f'{work}/s{len(slides):03d}.jpg'))
        return cache[path]

    def first_img(j):
        for s in segs[j:]:
            if 'img' in s: return s['img']
            if 'story' in s: return sorted(glob.glob(f"{ROOT}/manual_images/{s['story']}/*.jpg"))[0]
    expand.cache = cache
    for j, s in enumerate(segs):
        if 'chapter' in s:
            n += 1; chapters.append((len(lines), s['chapter']))
            slides.append(card(first_img(j + 1), NUM[n - 1] if n <= 10 else n, s['chapter'], f'{work}/c{n:02d}.jpg'))
            lines.append(f"अध्याय {NUM[n - 1]}: {s['chapter']}।"); shots.append(len(slides) - 1)
        elif 'img' in s:
            k = img_index(s['img'])
            for l in s['lines']: lines.append(l); shots.append(k)
        elif 'story' in s:
            st = next(x for f in sorted(glob.glob(f'{ROOT}/week*.json')) for x in json.load(open(f, encoding='utf-8')) if x['id'] == s['story']) \
                if any(x['id'] == s['story'] for f in glob.glob(f'{ROOT}/week*.json') for x in json.load(open(f, encoding='utf-8'))) \
                else json.load(open(f"{ROOT}/auto_stories/{s['story']}.json", encoding='utf-8'))
            pics = sorted(glob.glob(f"{ROOT}/manual_images/{s['story']}/*.jpg"))
            for l in s.get('pre', []): lines.append(l); shots.append(img_index(pics[0]))
            keep = len(st['lines_hi']) - 1   # drop the story's own "comment below" line
            for l, sh in zip(st['lines_hi'][:keep], st['shots'][:keep]):
                lines.append(l); shots.append(img_index(pics[min(sh, len(pics) - 1)]))
    return lines, shots, slides, chapters


def ts(t):
    t = int(t); return f'{t // 60}:{t % 60:02d}' if t < 3600 else f'{t // 3600}:{t % 3600 // 60:02d}:{t % 60:02d}'


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('script'); ap.add_argument('--dry-run', action='store_true'); a = ap.parse_args()
    cfg = json.load(open(f'{ROOT}/config.json', encoding='utf-8'))
    sc = json.load(open(a.script, encoding='utf-8'))
    work = f"{ROOT}/out/{sc['id']}"; shutil.rmtree(work, ignore_errors=True); os.makedirs(work)
    lines, shots, slides, chapters = expand(sc, work)
    print(f"{sc['id']}: {len(lines)} lines, {len(slides)} slides, {len(chapters)} chapters", flush=True)
    vpath, times, dur = voice.make(lines, cfg['voice_hi'], cfg.get('voice_rate', '+0%'), f'{work}/voice', log=print, speed=1.0)   # calmer than the Shorts
    cuts = [times[i][0] - 0.1 for i in range(1, len(shots)) if shots[i] != shots[i - 1]]
    mix = audio.mix(vpath, dur, cuts, [times[i][0] for i, _ in chapters], f'{work}/mix.wav')
    render.W, render.H, render.CAP_Y = W, H, 930
    video = f'{work}/{sc["id"]}.mp4'
    render.render(slides, shots, times, dur, lines, 'hi', ROOT, mix, video, cfg.get('handle', ''), print, sc.get('hook', ''))
    print(f'video ready: {dur / 60:.1f} min', flush=True)
    chap = '\n'.join(['0:00 शुरुआत'] + [f'{ts(times[i][0])} अध्याय {k + 1}: {t}' for k, (i, t) in enumerate(chapters)])
    desc = (f"{sc['intro']}\n\n{chap}\n\nस्रोत: {sc['source']}\n\n{cfg.get('description_footer_hi', '')}\n\n"
            + ' '.join('#' + re.sub(r'\s+', '', t) for t in sc['tags'][:6]))
    thumb = thumbnail(sc['segments'][0]['img'], sc['thumb'], f'{work}/thumb.jpg')
    os.makedirs(f'{ROOT}/previews', exist_ok=True)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', video, '-vf', f'fps=12/{dur:.0f},scale=384:-1,tile=4x3', '-frames:v', '1', f"{ROOT}/previews/{sc['id']}.jpg"], check=False)
    shutil.copy(thumb, f"{ROOT}/previews/{sc['id']}-thumb.jpg")
    open(f"{ROOT}/previews/{sc['id']}-description.txt", 'w', encoding='utf-8').write(sc['title'] + '\n\n' + desc)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', video, '-vf', 'scale=640:-2', '-c:v', 'libx264', '-crf', '34', '-preset', 'veryfast', '-c:a', 'aac', '-b:a', '48k', f"{ROOT}/previews/{sc['id']}-small.mp4"], check=False)
    if a.dry_run:
        print('dry run: not uploading'); return
    vid = youtube.upload(video, sc['title'], desc, sc['tags'], log=print)
    try:
        youtube.set_thumbnail(vid, thumb); print('thumbnail set')
    except Exception as e:
        print(f'thumbnail not set (YouTube allows custom thumbnails only on phone-verified channels): {str(e)[:150]}')
    rec_p = f'{ROOT}/longform_posted.json'
    rec = json.load(open(rec_p)) if os.path.exists(rec_p) else []
    rec.append({'id': sc['id'], 'youtube': vid, 'minutes': round(dur / 60, 1)}); json.dump(rec, open(rec_p, 'w'), indent=1)
    print(f'long video: https://youtube.com/watch?v={vid}')


if __name__ == '__main__':
    main()
