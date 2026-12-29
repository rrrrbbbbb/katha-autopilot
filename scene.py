"""One scene of a Reel, painted and animated on free Hugging Face GPUs (ZeroGPU), for the cinematic-3D look:
  - characters are designed once with FLUX.1-schnell  -> characters/<look>/<key>.jpg   (python scene.py --design STORY)
  - a scene with a character: FLUX.1-Kontext paints it FROM that character's design, so face/crown/clothes stay the same
  - a scene without one: FLUX.1-schnell
  - then Wan 2.2 animates it (i2v.py)
Cloudflare is the fallback for pictures.

    python scene.py STORY_ID N        -> out/<story>/NN.jpg and out/<story>/NN.mp4
    python scene.py --long ID K       -> 16:9 scene K (0-based) of long video longform/auto/ID.json -> out/ID/KK.jpg/.mp4
"""
import os, sys, io, json, time, shutil, argparse, zlib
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
            r = Client(space, verbose=False).predict(**kw)
            v = r[0] if isinstance(r, (list, tuple)) else r
            return v.get('path') if isinstance(v, dict) else v
        except Exception as e:
            last = e; print(f'  {space}: {str(e)[:160]}'); time.sleep(30)
    raise RuntimeError(f'{space}: {last}')


def schnell(prompt, out, seed=0, w=768, h=1344):
    p = _space('black-forest-labs/FLUX.1-schnell', dict(prompt=prompt[:1500], seed=seed, randomize_seed=False, width=w, height=h,
                                                         num_inference_steps=4, api_name='/infer'))
    Image.open(p).convert('RGB').save(out, quality=95); return out


def kontext(ref, prompt, out, seed=0, aspect=9 / 16):
    from gradio_client import handle_file
    if aspect > 1:   # wide scene: put the (tall) character design on a wide canvas first, Kontext keeps the input's shape
        r = Image.open(ref).convert('RGB'); H = 784; r = r.resize((int(r.width * H / r.height), H))
        bg = r.resize((1, 1)).getpixel((0, 0)); c = Image.new('RGB', (int(H * aspect), H), bg); c.paste(r, ((c.width - r.width) // 2, 0))
        ref = out + '.ref.jpg'; c.save(ref, quality=95)
    p = _space('black-forest-labs/FLUX.1-Kontext-Dev', dict(input_image=handle_file(ref), prompt=prompt[:1500], seed=seed, randomize_seed=False,
                                                            guidance_scale=2.5, steps=28, api_name='/infer'))
    im = Image.open(p).convert('RGB')
    if abs(im.width / im.height - aspect) > 0.02:   # keep the shape
        if im.width / im.height > aspect:
            w = int(im.height * aspect); x = (im.width - w) // 2; im = im.crop((x, 0, x + w, im.height))
        else:
            h = int(im.width / aspect); y = (im.height - h) // 2; im = im.crop((0, y, im.width, y + h))
    im.save(out, quality=95)
    if out + '.ref.jpg' == ref: os.remove(ref)
    return out


def design(story):
    """Designs every cast member of the story that the library does not have yet (fast, 5 s each)."""
    import cast
    c = cfg(); os.makedirs(cast.LIB, exist_ok=True)
    for ch in story.get('cast', []):
        p = f"{cast.LIB}/{ch['key']}.jpg"
        if os.path.exists(p): continue
        real = c.get('look') == 'realistic'
        prompt = ((f"Full-body photograph of a real Indian actor in costume playing {ch['name']} in a big-budget live-action film, real human face and "
                   f"natural proportions (not a cartoon, not a 3D model): {ch['look']}. One single person, full body, standing, facing the camera, calm pose, ") if real else
                  f"Character design of {ch['name']}: {ch['look']}. One single figure, full body, standing, facing the viewer, calm pose, "
                  ) + f"the whole figure visible from head to feet, plain soft neutral background, no other people, no text. {style(c)}"
        try: schnell(prompt, p, 4242)
        except Exception:
            try:
                import images   # fallback: Cloudflare
                Image.open(io.BytesIO(images._cloudflare(prompt, 4242, 768, 1344, images.CF_MODEL))).convert('RGB').save(p, quality=95)
            except Exception as e:
                print(f"could not design {ch['name']} now ({str(e)[:100]}); its scenes are painted from the text"); continue
        json.dump(ch, open(f"{cast.LIB}/{ch['key']}.json", 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print(f"designed character: {ch['name']}")


def paint(story, n, out, wide=False):
    import cast
    c = cfg(); k = n - 1; seed = zlib.crc32(story['id'].encode()) % 100000 + k
    shape, asp, (W, H) = ('Wide 16:9 landscape composition', 16 / 9, (1344, 768)) if wide else ('Vertical 9:16 composition', 9 / 16, (768, 1344))
    keys = [x for x in story.get('scene_cast', [[]] * len(story['prompts']))[k] if os.path.exists(f'{cast.LIB}/{x}.jpg')]
    by = {ch['key']: ch for ch in story.get('cast', [])}
    if keys:
        main = by.get(keys[0], {'name': keys[0]})
        others = '; '.join(f"{by[x]['name']}: {by[x]['look']}" for x in keys[1:] if x in by)
        prompt = (("Photorealistic live-action film still with real actors. " if c.get('look') == 'realistic' else '') +
                  f"Keep this exact character ({main['name']}): same face, age, skin colour, hair, crown, ornaments and clothes. "
                  f"Place him or her in a new scene: {story['prompts'][k]}. {('Other characters: ' + others + '. ') if others else ''}"
                  f"{shape}. {style(c)}")
        try: return kontext(f'{cast.LIB}/{keys[0]}.jpg', prompt, out, seed, asp)
        except Exception as e: print(f'  kontext failed ({str(e)[:120]}), painting without the reference')
    try: return schnell(f"{story['prompts'][k]}. {shape}. {style(c)}", out, seed, W, H)
    except Exception:
        import images
        Image.open(io.BytesIO(images._cloudflare(f"{story['prompts'][k]}. {shape}. {style(c)}", seed, W, H, images.CF_MODEL))).convert('RGB').save(out, quality=95)
        return out


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('story'); ap.add_argument('n', nargs='?', type=int); ap.add_argument('--design', action='store_true')
    ap.add_argument('--long', action='store_true')
    a = ap.parse_args()
    if a.long:   # one 16:9 scene of a long video (k is 0-based, files are named like the long video's pictures)
        story = json.load(open(f'{ROOT}/longform/auto/{a.story}.json', encoding='utf-8')); k = a.n
        d = f'{ROOT}/out/{a.story}'; os.makedirs(d, exist_ok=True)
        img = f'{d}/{k:02d}.jpg'
        if not os.path.exists(f"{ROOT}/longform/auto/{a.story}/{k:02d}.jpg"): paint(story, k + 1, img, wide=True); print(f'painted scene {k}')
        else: shutil.copy(f"{ROOT}/longform/auto/{a.story}/{k:02d}.jpg", img)
        import i2v
        for t in range(3):
            if i2v.run(img, story['motion'][k] + ', same style', f'{d}/{k:02d}.mp4'): break
            time.sleep(40)
        sys.exit()
    story = json.load(open(f'{ROOT}/auto_stories/{a.story}.json', encoding='utf-8'))
    if a.design: design(story); sys.exit()
    d = f'{ROOT}/out/{a.story}'; os.makedirs(d, exist_ok=True)
    img = paint(story, a.n, f'{d}/{a.n:02d}.jpg'); print(f'painted scene {a.n}')
    import i2v
    for t in range(3):
        if i2v.run(img, story['motion'][a.n - 1] + ', same style', f'{d}/{a.n:02d}.mp4'): break
        time.sleep(40)
