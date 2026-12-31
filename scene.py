"""One scene of a Reel, painted and animated on free Hugging Face GPUs (ZeroGPU), for the cinematic-3D look:
  - characters are designed once with FLUX.1-schnell  -> characters/<look>/<key>.jpg   (python scene.py --design STORY)
  - a scene with a character: FLUX.1-Kontext paints it FROM that character's design, so face/crown/clothes stay the same
  - a scene without one: FLUX.1-schnell
  - then Wan 2.2 animates it (i2v.py)
Cloudflare is the fallback for pictures.

    python scene.py STORY_ID N        -> out/<story>/NN.jpg and out/<story>/NN.mp4
    python scene.py --long ID K       -> 16:9 scene K (0-based) of long video longform/auto/ID.json -> out/ID/KK.jpg/.mp4
"""
def hf_client(space):
    """gradio Client, with the HF_TOKEN secret when there is one (newer gradio_client calls it token=, older hf_token=)"""
    from gradio_client import Client
    t = os.environ.get('HF_TOKEN') or None
    if not t: return Client(space, verbose=False)
    try: return Client(space, verbose=False, token=t)
    except TypeError: return Client(space, verbose=False, hf_token=t)


import os, sys, io, json, time, shutil, argparse, zlib, glob
from PIL import Image
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)


def cfg():
    return json.load(open(f'{ROOT}/config.json', encoding='utf-8'))


def style(c):
    return c.get(f"style_prompt_{c.get('look')}", c['style_prompt'])


def _space(space, kw, tries=3):
    from gradio_client import Client
    last = None
    for t in range(tries):
        try:
            r = hf_client(space).predict(**kw)
            v = r[0] if isinstance(r, (list, tuple)) else r
            return v.get('path') if isinstance(v, dict) else v
        except Exception as e:
            last = e; print(f'  {space}: {str(e)[:160]}'); time.sleep(30)
    raise RuntimeError(f'{space}: {last}')


def schnell(prompt, out, seed=0, w=768, h=1344):
    p = _space('black-forest-labs/FLUX.1-schnell', dict(prompt=prompt[:1500], seed=seed, randomize_seed=False, width=w, height=h,
                                                         num_inference_steps=4, api_name='/infer'))
    Image.open(p).convert('RGB').save(out, quality=95); return out


def krea(prompt, out, seed=0, w=768, h=1344, _order=None):
    """FLUX.1-Krea-dev: the most detailed, photo-real free model (about 25 s); falls back to FLUX.1-dev, then schnell"""
    order = ('black-forest-labs/FLUX.1-Krea-dev', 'black-forest-labs/FLUX.1-dev')
    order = _order or order
    for sp in order:
        try:
            p = _space(sp, dict(prompt=prompt[:1500], seed=seed, randomize_seed=False, width=w, height=h, guidance_scale=4.5,
                                num_inference_steps=28, api_name='/infer'), tries=2)
            Image.open(p).convert('RGB').save(out, quality=95); return out
        except Exception as e: print(f'  {sp} failed ({str(e)[:100]})')
    return schnell(prompt, out, seed, w, h)


def harsh(path):
    """high-frequency detail: a smooth 3D render scores about 4-12, an over-sharpened photo 20+"""
    from PIL import ImageFilter
    import numpy as np
    im = Image.open(path).convert('L').resize((384, 672))
    return float(np.abs(np.asarray(im, float) - np.asarray(im.filter(ImageFilter.GaussianBlur(2)), float)).mean())


def ref_canvas(paths, out, aspect):
    """one reference picture with every character of the scene side by side (Kontext keeps the input's shape)"""
    H = 1344 if aspect < 1 else 784; Wd = int(H * aspect)
    ims = [Image.open(p).convert('RGB') for p in paths]
    if len(ims) == 1 and aspect < 1: ims[0].save(out, quality=95); return out
    slot = Wd // len(ims); bg = ims[0].resize((1, 1)).getpixel((0, 0)); c = Image.new('RGB', (Wd, H), bg)
    for i, im in enumerate(ims):
        sc = min(slot / im.width, H / im.height); r = im.resize((int(im.width * sc), int(im.height * sc)), Image.LANCZOS)
        c.paste(r, (i * slot + (slot - r.width) // 2, H - r.height))
    c.save(out, quality=95); return out


def kontext(ref, prompt, out, seed=0, aspect=9 / 16):
    from gradio_client import handle_file
    p = _space('black-forest-labs/FLUX.1-Kontext-Dev', dict(input_image=handle_file(ref), prompt=prompt[:1500], seed=seed, randomize_seed=False,
                                                            guidance_scale=2.5, steps=28, api_name='/infer'))
    im = Image.open(p).convert('RGB')
    if abs(im.width / im.height - aspect) > 0.02:   # keep the shape
        if im.width / im.height > aspect:
            w = int(im.height * aspect); x = (im.width - w) // 2; im = im.crop((x, 0, x + w, im.height))
        else:
            h = int(im.width / aspect); y = (im.height - h) // 2; im = im.crop((0, y, im.width, y + h))
    im.save(out, quality=95)
    return out


def design(story):
    """Designs every cast member of the story that the library does not have yet (fast, 5 s each)."""
    import cast
    c = cfg(); os.makedirs(cast.LIB, exist_ok=True)
    for ch in story.get('cast', []):
        p = f"{cast.LIB}/{ch['key']}.jpg"
        if os.path.exists(p): continue
        real = c.get('look') in ('realistic', 'realistic3d', 'pixar'); anim = c.get('look') in ('realistic3d', 'pixar')
        who = (f"3D animated film character model of {ch['name']} for a big-budget animated mythological feature film, strikingly attractive and charismatic, "
               f"realistic human proportions and natural face (not chibi, not big head, not big cartoon eyes), beautiful symmetrical face with ") if anim else (
              f"photograph of a strikingly attractive, charismatic real Indian actor in costume playing {ch['name']} in a big-budget live-action epic, "
              f"real human face (not a cartoon, not a 3D model), beautiful symmetrical face with ")
        prompt = ((f"Three-quarter length portrait, from the head down to the knees: {who}"
                   f"sharp detailed features, flawless detailed skin, expressive glowing eyes, confident noble expression: {ch['look']}. "
                   f"Highly detailed costume: intricate embroidery, real gold jewellery with fine engraving, rich fabric textures. One single person, facing the camera, "
                   f"face sharp, large and well lit with soft studio key light, plain soft neutral background, no other people, no text, 8k detail. {style(c)}") if real else
                  f"Character design of {ch['name']}: {ch['look']}. One single figure, full body, standing, facing the viewer, calm pose, "
                  f"the whole figure visible from head to feet, plain soft neutral background, no other people, no text. {style(c)}")
        try:
            if anim:   # realistic 3D: design the person as a real actor (Krea is best at faces), then turn that photo into a 3D-animated character
                photo = f"{ROOT}/characters/realistic/{ch['key']}.jpg"
                if not os.path.exists(photo):
                    os.makedirs(os.path.dirname(photo), exist_ok=True)
                    krea(prompt.replace(who, f"photograph of a strikingly attractive, charismatic real Indian actor in costume playing {ch['name']} in a "
                                             f"big-budget live-action epic, real human face, beautiful symmetrical face with ").replace(style(c), cfg().get('style_prompt_realistic', '')),
                         photo, 4242, _order=('black-forest-labs/FLUX.1-Krea-dev', 'black-forest-labs/FLUX.1-dev'))
                lk = ch['look'].lower()   # Krishna, Rama, Vishnu, Shiva and young people are drawn clean-shaven unless the look says beard
                shave = '' if ('beard' in lk or 'moustache' in lk or 'mustache' in lk) else 'clean-shaven smooth face with NO beard and NO moustache, '
                best = None
                for sd in (4242, 7, 1234, 99):   # Kontext sometimes returns an over-sharpened copy of the photo: keep a smooth 3D render
                    kontext(photo, ("Transform this photo into a cute Pixar and Disney style 3D animated cartoon character: big expressive eyes, soft rounded "
                                    "friendly face, stylised proportions, keep the same gender, age, skin colour, hair, crown, jewellery, "
                                    "costume colours and pose, " + shave + "smooth soft 3D shading, soft studio lighting, plain soft neutral background")
                                   if c.get('look') == 'pixar' else
                                   ("Transform this photo into a 3D animated Pixar-style CGI character render, semi-realistic, keep the same person, face, "
                                    "age, gender, hair, beard or no beard, costume, jewellery and pose, keep realistic proportions, smooth 3D shading, soft studio "
                                    "lighting, plain soft neutral background"), p + '.try.jpg', sd, 9 / 16)
                    h = harsh(p + '.try.jpg'); print(f"  {ch['name']}: 3D try seed {sd}, harshness {h:.1f}")
                    if best is None or h < best[0]: best = (h, sd); shutil.copy(p + '.try.jpg', p)
                    if h < 15: break
                os.remove(p + '.try.jpg')
            else:
                (krea if real else schnell)(prompt, p, 4242)
        except Exception:
            try:
                import images   # fallback: Cloudflare
                Image.open(io.BytesIO(images._cloudflare(prompt, 4242, 768, 1344, images.CF_MODEL))).convert('RGB').save(p, quality=95)
            except Exception as e:
                print(f"could not design {ch['name']} now ({str(e)[:100]}); its scenes are painted from the text"); continue
        json.dump(ch, open(f"{cast.LIB}/{ch['key']}.json", 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print(f"designed character: {ch['name']}")


def paint(story, n, out, wide=False):
    """Kontext paints the scene FROM the designs of everyone in it; the main face is checked against its design
    (up to 3 tries) and, if it still drifts, the design's face is put on (facefix.py)."""
    import cast
    c = cfg(); k = n - 1; seed = zlib.crc32(story['id'].encode()) % 100000 + k
    real = c.get('look') in ('realistic', 'realistic3d', 'pixar')
    shape, asp, (W, H) = ('Wide 16:9 landscape composition', 16 / 9, (1344, 768)) if wide else ('Vertical 9:16 composition', 9 / 16, (768, 1344))
    by = {ch['key']: ch for ch in story.get('cast', [])}
    keys = list(story.get('scene_cast', [[]] * len(story['prompts']))[k])
    low = story['prompts'][k].lower()
    for key, ch in by.items():   # a character named in the picture prompt but missing from the plan
        if key not in keys and ch['name'].split()[-1].lower() in low: keys.append(key)
    keys = [x for x in keys if os.path.exists(f'{cast.LIB}/{x}.jpg')][:3]
    if keys:
        names = [by.get(x, {'name': x})['name'] for x in keys]
        where = ['', ''] if len(keys) == 1 else (['on the left', 'on the right'] if len(keys) == 2 else ['on the left', 'in the middle', 'on the right'])
        who = '; '.join(f"{nm} ({w})" if w else nm for nm, w in zip(names, where))
        prompt = ({'realistic': 'Photorealistic live-action film still with real actors, highly detailed. ',
                   'realistic3d': 'High-quality 3D animated film still with realistic human proportions, highly detailed. ',
                   'pixar': 'Cute Pixar and Disney style 3D animated film still, highly detailed. '}.get(c.get('look'), '') +
                  f"The reference image shows the character{'s' if len(keys) > 1 else ''}: {who}. Use exactly the same person{'s' if len(keys) > 1 else ''}: "
                  f"keep each face, facial features, age, skin colour, hairstyle, beard, crown, ornaments and clothes identical. "
                  f"Now show them together in ONE single continuous photograph (not a split image, not a collage, no panels, no dividing line), "
                  f"in a new place with a new pose, clearly and brightly lit so every face is easy to see: {story['prompts'][k]}. {shape}. {style(c)}")
        ref = ref_canvas([f'{cast.LIB}/{x}.jpg' for x in keys], out + '.ref.jpg', asp)
        main = f'{cast.LIB}/{keys[0]}.jpg'; best = (-1, None)
        try:
            import facefix
        except Exception:
            facefix = None
        for t in range(3):
            try:
                cand = out + f'.try{t}.jpg'; kontext(ref, prompt, cand, seed + 1000 * t, asp)
            except Exception as e:
                print(f'  kontext failed ({str(e)[:120]})'); continue
            try: sim = facefix.similarity(cand, main) if facefix else None
            except Exception as e: print(f'  face check failed ({str(e)[:80]})'); facefix = None; sim = None
            print(f'  scene {n} try {t + 1}: face match {sim if sim is None else round(sim, 2)}')
            score = 0.5 if sim is None else sim
            if score > best[0]: best = (score, cand)
            if sim is None or sim >= (0.35 if c.get('look') == 'pixar' else 0.5): break
        if best[1]:
            os.replace(best[1], out)
            if facefix and best[0] < 0.5 and c.get('look') != 'pixar':   # a face swap would look photo-real on a cartoon
                try:
                    if facefix.swap(out, main, out): print(f'  scene {n}: face set to the design ({round(facefix.similarity(out, main) or 0, 2)})')
                except Exception as e: print(f'  face swap failed ({str(e)[:100]})')
            for f in glob.glob(out + '.*'): os.remove(f)
            return out
    try: return krea(f"{story['prompts'][k]}. {shape}. {style(c)}", out, seed, W, H) if real else schnell(f"{story['prompts'][k]}. {shape}. {style(c)}", out, seed, W, H)
    except Exception:
        import images
        Image.open(io.BytesIO(images._cloudflare(f"{story['prompts'][k]}. {shape}. {style(c)}", seed, W, H, images.CF_MODEL))).convert('RGB').save(out, quality=95)
        return out

if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('story'); ap.add_argument('n', nargs='?', type=int); ap.add_argument('--design', action='store_true')
    ap.add_argument('--long', action='store_true')
    a = ap.parse_args()
    if a.long:   # one 16:9 scene of a long video (k is 0-based, files are named like the long video's pictures)
        jp = glob.glob(f'{ROOT}/longform/*/{a.story}.json')[0]; LD = jp[:-5]   # longform/auto or longform/bhakt
        story = json.load(open(jp, encoding='utf-8')); k = a.n
        d = f'{ROOT}/out/{a.story}'; os.makedirs(d, exist_ok=True)
        img = f'{d}/{k:02d}.jpg'
        if not os.path.exists(f"{LD}/{k:02d}.jpg"):
            try: paint(story, k + 1, img, wide=True); print(f'painted scene {k}')
            finally:
                for f in glob.glob(img + '.*'): os.remove(f)
        else: shutil.copy(f"{LD}/{k:02d}.jpg", img)
        import i2v
        for t in range(3):
            if i2v.run(img, story['motion'][k] + ', same style, every face stays exactly the same', f'{d}/{k:02d}.mp4'): break
            time.sleep(40)
        sys.exit()
    story = json.load(open(f'{ROOT}/auto_stories/{a.story}.json', encoding='utf-8'))
    if a.design: design(story); sys.exit()
    d = f'{ROOT}/out/{a.story}'; os.makedirs(d, exist_ok=True)
    try: img = paint(story, a.n, f'{d}/{a.n:02d}.jpg'); print(f'painted scene {a.n}')
    finally:
        for f in glob.glob(f'{d}/{a.n:02d}.jpg.*'): os.remove(f)   # temporary tries
    import i2v
    for t in range(3):
        if i2v.run(img, story['motion'][a.n - 1] + ', same style, every face stays exactly the same', f'{d}/{a.n:02d}.mp4'): break
        time.sleep(40)
