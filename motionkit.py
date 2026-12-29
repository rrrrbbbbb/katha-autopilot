"""Motion kit: paints the next Reels' pictures ahead of time and picks 2 key shots per Reel for the user to animate
in a free image-to-video app (Option 2). Clips the user sends go to manual_clips/<story id>/<picture no>.mp4 and
render.py plays them in place of the still picture. With no clip, the still picture is used as before.

    python motionkit.py [--n 2]    -> manual_images/<id>/NN.jpg and motion_kit/<id>/ (pictures + prompts.txt)
"""
import os, re, sys, json, glob, shutil, argparse, datetime, zlib
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)

PROMPT = """Write a motion prompt for an image-to-video AI (5 seconds) that animates this painting of a Hindu scripture scene.
Painting: {pic}
What the narrator says during it: {line}
Rules: one English sentence, max 35 words. Describe what the main character DOES (a clear, gentle, dignified action: raises hand in blessing,
turns head, eyes open, hair and cloth move in the wind, holds trident up, moon begins to glow...), plus one small background motion and the camera
(slow push-in). Keep the same painting style, no new people, no text, no fast or violent motion. Output only the sentence."""


def upcoming(n):
    import run
    state = json.load(open(f'{ROOT}/posted.json')); done = {p['id'] for p in state['posted']}
    today = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=5, minutes=30)).date().isoformat()
    left = [s for s in run.load_stories() if s['id'] not in done and s.get('post_on', '') <= today]
    left.sort(key=lambda s: s.get('priority', ''), reverse=True)   # newest trend first
    left.sort(key=lambda s: 0 if s.get('post_on') else (1 if s.get('priority') else 2))   # dated, then trending (trends.py), then the rest
    return left[:n]


def key_shots(story):
    """The opening picture (it stops the scroll) and the turning-point picture (about 70% in)."""
    shots = story['shots']; first = shots[0]
    turn = shots[min(len(shots) - 1, int(len(shots) * 0.7))]
    if turn == first: turn = next((k for k in reversed(shots) if k != first), first)
    return [first, turn] if turn != first else [first]


def motion_prompt(story, k):
    i = story['shots'].index(k); line = story.get('lines_en', story['lines_hi'])[i]
    try:
        import writer
        for m in ('gemini-3.6-flash', 'gemini-3.1-flash'):
            try:
                out = (writer._gemini(PROMPT.format(pic=story['prompts'][k], line=line), m) or '').strip()
                mm = re.search(r'"motion_prompt"\s*:\s*"(.+?)"', out, re.S)   # some replies come wrapped in JSON
                out = (mm.group(1) if mm else out).strip().strip('"')
                if 40 < len(out) < 400: return out
            except Exception as e: print(f'  prompt {m}: {str(e)[:100]}')
    except Exception: pass
    return f"The main figure slowly moves with calm divine grace, cloth and hair moving gently in the breeze, soft glowing light, slow camera push-in, same painting style. Scene: {story['prompts'][k][:160]}"


def main(n=2):
    import images
    cfg = json.load(open(f'{ROOT}/config.json', encoding='utf-8'))
    for story in upcoming(n):
        sid = story['id']; keep = f'{ROOT}/manual_images/{sid}'
        have = sorted(glob.glob(f'{keep}/*.jpg'))
        if len(have) < len(story['prompts']):
            print(f'painting {sid}')
            seed = zlib.crc32(sid.encode()) % 100000
            try:
                imgs = images.make(story['prompts'], cfg['style_prompt'], f'{ROOT}/out/kit-{sid}', seed, cfg.get('image_model', 'flux'), print, '', strict=True)
            except Exception as e:
                print(f'  could not paint {sid} now ({str(e)[:150]}); it will be painted at post time'); continue
            os.makedirs(keep, exist_ok=True)
            for i, p in enumerate(imgs): shutil.copy(p, f'{keep}/{i + 1:02d}.jpg')
        kit = f'{ROOT}/motion_kit/{sid}'
        if os.path.exists(f'{kit}/prompts.txt'): print(f'kit ready: {sid}'); continue
        os.makedirs(kit, exist_ok=True); txt = [story['title_hi'], '']
        for k in key_shots(story):
            name = f'picture-{k + 1:02d}.jpg'; shutil.copy(f'{keep}/{k + 1:02d}.jpg', f'{kit}/{name}')
            txt += [f'{name}:', motion_prompt(story, k), '']
        open(f'{kit}/prompts.txt', 'w', encoding='utf-8').write('\n'.join(txt))
        print(f'kit ready: {sid}\n' + '\n'.join(txt))


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--n', type=int, default=2); main(ap.parse_args().n)
