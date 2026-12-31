"""Character consistency: design each character once (characters/<key>.jpg), then paint every scene from those references
(Cloudflare FLUX.2 klein takes up to 4 reference pictures, each under 512x512), and write a story-wise motion storyboard.

    story['cast']        [{"key": "abhimanyu", "name": "Abhimanyu", "look": "..."}]
    story['scene_cast']  per picture: the cast keys in it, main one first (max 3)
    story['motion']      per picture: a motion prompt that continues the story from the previous scene
"""
import os, io, re, json, glob, time
from PIL import Image

ROOT = os.path.dirname(os.path.abspath(__file__))
def _look():
    try: return json.load(open(f'{ROOT}/config.json', encoding='utf-8')).get('look', 'miniature')
    except Exception: return 'miniature'


LIB = f'{ROOT}/characters' if _look() == 'miniature' else f'{ROOT}/characters/{_look()}'   # one character library per look

CAST_PROMPT = """You plan a 45-second Hindi Reel told with cute Pixar-style 3D animated scenes, then animated scene by scene.
Story lines (one per scene, scene index = picture index of 'shots'): {lines}
Picture index for each line (shots): {shots}
Picture prompts (index = picture): {prompts}
Already designed characters you MUST reuse when they appear (key: look): {lib}
Output ONLY one JSON object:
- cast: the recurring characters with a visible face (max 5), each {{"key": "lowercase_ascii key, add _child/_old only for a different age", "name": "...", "look": "one precise visual description in English, max 45 words, STARTING with gender and age, and saying 'clean-shaven' or the kind of beard (Krishna, Rama, Vishnu and Shiva are always clean-shaven) (e.g. 'Adult man, 35', 'Young woman, 20', 'Boy, 8'; a demon or personification is male or female as in scripture): body, skin colour, face, hair, crown/ornaments, exact clothes and colours, weapon. Use scripture-faithful traditional iconography (e.g. Krishna: dark blue skin, peacock feather, yellow dhoti; Shiva: blue-grey skin, matted hair, crescent moon, snake, tiger skin; Abhimanyu: 16-year-old male prince warrior)."}}. Reuse a key from the designed list exactly when it is the same character.
- scene_cast: for EACH picture index (same length as the prompts list), the list of cast keys visible in it, main one first, max 3, [] if none.
- motion: for EACH picture index, one English image-to-video prompt (max 35 words) that animates THIS picture so the story flows on from the previous picture: what the main character does (clear, dignified action), how others react, one background motion, the camera move. Same painting style, no new people, no text."""


def _models():
    import requests
    key = os.environ.get('GEMINI_API_KEY', '').strip()
    try:
        ms = requests.get(f'https://generativelanguage.googleapis.com/v1beta/models?key={key}&pageSize=300', timeout=60).json().get('models', [])
        names = [m['name'].split('/')[-1] for m in ms if 'generateContent' in m.get('supportedGenerationMethods', [])
                 and not any(w in m['name'] for w in ('tts', 'image', 'omni', 'embed', 'live', 'audio', 'robotics', 'computer'))]
    except Exception:
        names = []
    pref = [n for n in names if 'flash' in n and 'lite' not in n] + [n for n in names if 'pro' in n] + [n for n in names if 'lite' in n]
    return list(dict.fromkeys(pref))[:6] or ['gemini-3.6-flash']


def _llm(prompt):
    import writer
    for m in _models():
        try:
            out = writer._json(writer._gemini(prompt, m) or '')
            if out: print(f'  cast written by {m}'); return out
        except Exception as e:
            print(f'  cast {m}: {str(e)[:100]}')
    try: return writer._json(writer._pollinations(prompt))
    except Exception as e: print(f'  cast pollinations: {str(e)[:100]}')


def library():
    out = {}
    for f in glob.glob(f'{LIB}/*.json'):
        d = json.load(open(f, encoding='utf-8')); out[d['key']] = d
    return out


def plan(story, log=print):
    """Adds cast / scene_cast / motion to the story (once)."""
    n = len(story['prompts'])
    if story.get('cast') and len(story.get('scene_cast', [])) == n and len(story.get('motion', [])) == n: return story
    lib = library()
    for attempt in range(3):
        d = _llm(CAST_PROMPT.format(lines=json.dumps(story.get('lines_en') or story['lines_hi'], ensure_ascii=False), shots=story['shots'],
                                    prompts=json.dumps(story['prompts'], ensure_ascii=False),
                                    lib=json.dumps({k: v['look'] for k, v in lib.items()}, ensure_ascii=False) or '{}'))
        try:
            keys = {c['key'] for c in d['cast']} | set(lib)
            assert d['cast'] and len(d['scene_cast']) == n and len(d['motion']) == n
            d['scene_cast'] = [[k for k in sc if k in keys][:3] for sc in d['scene_cast']]
            break
        except Exception as e:
            log(f'  cast plan attempt {attempt + 1} rejected: {str(e)[:100]}')
    else:
        raise RuntimeError('could not plan the cast')
    for c in d['cast']:   # a character already in the library keeps its saved look
        c['key'] = re.sub(r'[^a-z0-9_]', '', c['key'].lower())
        if c['key'] in lib: c['look'] = lib[c['key']]['look']; c['name'] = lib[c['key']]['name']
    story['cast'], story['scene_cast'], story['motion'] = d['cast'], d['scene_cast'], d['motion']
    log('  cast: ' + ', '.join(f"{c['name']} ({c['key']})" for c in story['cast']))
    return story


def design(c, style, log=print):
    """characters/<key>.jpg: a full-body design of the character, made once and reused in every story."""
    import images
    os.makedirs(LIB, exist_ok=True)
    p = f"{LIB}/{c['key']}.jpg"
    if os.path.exists(p): return p
    prompt = (f"Character design reference sheet of {c['name']}: {c['look']}. One single figure, full body, standing, facing the viewer, calm "
              f"neutral pose, the whole figure visible from head to feet, plain soft neutral background, no other people, no text. {style}")
    for attempt in range(3):
        try:
            b = images._cloudflare(prompt, 4242 + attempt, 768, 1344, '@cf/black-forest-labs/flux-2-klein-9b' if attempt == 0 else images.CF_MODEL)
            Image.open(io.BytesIO(b)).convert('RGB').save(p, quality=95)
            json.dump(c, open(f"{LIB}/{c['key']}.json", 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
            log(f"  designed character: {c['name']}"); return p
        except Exception as e:
            log(f"  design {c['name']}: {str(e)[:150]}")
            if '429' in str(e) or '3036' in str(e): raise
    raise RuntimeError(f"could not design {c['name']}")


def ref_bytes(path):
    """Reference pictures must be under 512x512: the figure, scaled to fit."""
    im = Image.open(path).convert('RGB'); im.thumbnail((288, 504), Image.LANCZOS)   # keeps 9:16, under 512 on both sides
    b = io.BytesIO(); im.save(b, 'JPEG', quality=92); return b.getvalue()


def refs_for(story, style, log=print):
    """Per picture: (list of reference jpeg bytes, prompt prefix naming them)."""
    plan(story, log)
    by = {c['key']: c for c in story['cast']}
    lib = library()
    for k, v in lib.items(): by.setdefault(k, v)
    out = []
    for sc in story['scene_cast']:
        keys = [k for k in sc if k in by][:3]
        refs, names = [], []
        for i, k in enumerate(keys):
            refs.append(ref_bytes(design(by[k], style, log))); names.append(f"image {i} is {by[k]['name']}")
        pre = (f"Keep each character exactly as in the reference images (same face, age, skin colour, hair, crown, ornaments, clothes and colours): "
               f"{'; '.join(names)}. Paint a new scene with them: ") if refs else ''
        out.append((refs, pre))
    return out


def storyboard(story, kit_dir):
    os.makedirs(kit_dir, exist_ok=True)
    seen, txt = [], [story['title_hi'], '', 'Animate each picture in order; each prompt continues the story from the one before.', '']
    for k in story['shots']:
        if k in seen: continue
        seen.append(k); txt += [f'scene {len(seen)}  =  picture-{k + 1:02d}.jpg', story['motion'][k], '']
    open(f'{kit_dir}/storyboard.txt', 'w', encoding='utf-8').write('\n'.join(txt)); return '\n'.join(txt)


if __name__ == '__main__':   # python cast.py STORY_ID  -> designs the cast, repaints the story's pictures from them, writes the storyboard
    import sys, shutil, zlib
    sys.path.insert(0, ROOT); import images, run
    sid = sys.argv[1]; cfg = json.load(open(f'{ROOT}/config.json', encoding='utf-8'))
    sp = f'{ROOT}/auto_stories/{sid}.json'; story = json.load(open(sp, encoding='utf-8'))
    plan(story); json.dump(story, open(sp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)   # keep the plan even if painting stops
    refs = refs_for(story, cfg['style_prompt'])
    work = f'{ROOT}/out/cast-{sid}'; shutil.rmtree(work, ignore_errors=True)
    imgs = images.make(story['prompts'], cfg['style_prompt'], work, zlib.crc32(sid.encode()) % 100000, 'flux', print, '', strict=True, refs=refs)
    keep = f'{ROOT}/manual_images/{sid}'; shutil.rmtree(keep, ignore_errors=True); os.makedirs(keep)
    kit = f'{ROOT}/motion_kit/{sid}'; shutil.rmtree(kit, ignore_errors=True); os.makedirs(kit)
    for i, p in enumerate(imgs):
        shutil.copy(p, f'{keep}/{i + 1:02d}.jpg'); shutil.copy(p, f'{kit}/picture-{i + 1:02d}.jpg')
    for f in glob.glob(f'{ROOT}/ready/{sid}-*.mp4'): os.remove(f)   # the reviewed video is out of date now
    print(storyboard(story, kit))
