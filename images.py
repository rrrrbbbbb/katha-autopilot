"""Paintings from Pollinations. Free without a key, but anonymous use is slow, small (576x1024) and often refused
(HTTP 402/429/503). With the free POLLINATIONS_TOKEN secret (enter.pollinations.ai) it is faster and full size.
A painting that still fails after all retries is replaced by the previous one, so one bad image never stops the video."""
import os, time, io, shutil, urllib.parse
import requests
from PIL import Image

LEGACY = 'https://image.pollinations.ai/prompt/'
GEN = 'https://gen.pollinations.ai/image/'


_logged = set()


def _get(full, seed, model, token, paid_model='black-forest-labs/flux.1-schnell'):
    q = {'width': 1080, 'height': 1920, 'seed': seed, 'nologo': 'true', 'enhance': 'false'}
    enc = urllib.parse.quote(full, safe='')
    urls = []
    if token:
        urls.append(('gen', GEN + enc + '?' + urllib.parse.urlencode({**q, 'model': paid_model, 'key': token}), {'Authorization': f'Bearer {token}'}))
    urls.append(('free', LEGACY + enc + '?' + urllib.parse.urlencode({**q, 'model': model}), {}))
    last = ''
    for name, url, h in urls:
        try:
            r = requests.get(url, headers=h, timeout=180)
            if r.status_code == 200 and r.headers.get('content-type', '').startswith('image'):
                return Image.open(io.BytesIO(r.content)).convert('RGB'), name
            last = f'{name} HTTP {r.status_code}'
            if name == 'gen' and r.status_code not in _logged or (name == 'gen' and r.status_code == 200):   # show why the paid route refused, once per error code
                _logged.add(r.status_code); print(f'  (pollinations key route refused: HTTP {r.status_code} {r.headers.get("content-type")} {r.text[:200]!r})', flush=True)
        except Exception as e:
            last = f'{name} {str(e)[:80]}'
            if name == 'gen' and 'exc' not in _logged:
                _logged.add('exc'); print(f'  (pollinations key route error: {str(e)[:200]})', flush=True)
    return None, last


# how each divine character must look. Put FIRST in the prompt (image models follow the start of a prompt most),
# so e.g. Hanuman never comes out as a bearded man.
LOOKS = {
    'hanuman': 'anthropomorphic monkey god Hanuman with a real monkey face and muzzle, golden-brown fur, long monkey tail, golden crown, red dhoti, holding a heavy golden gada mace with a big round ball head on his shoulder',
    'rishi': 'the rishis are elderly HUMAN sages with human faces, white beards and saffron robes',
    'sage': 'the sages are elderly HUMAN men with human faces and white beards',
    'vanar': 'anthropomorphic monkey warriors with real monkey faces, fur and tails',
    'monkey': 'anthropomorphic monkeys with real monkey faces, fur and tails',
    'jambavan': 'Jambavan, an anthropomorphic old white bear king with a real bear face and snout, white fur, royal purple robes',
    'ganesha': 'Ganesha with an elephant head and trunk, one broken tusk, four arms, pot belly',
    'narasimha': 'Narasimha with a real lion head and golden mane on a human body',
    'jatayu': 'Jatayu, a giant vulture bird with a golden crown, a real bird',
    'garuda': 'Garuda, a giant eagle-headed being with golden wings and a beak',
    'krishna': 'Krishna with blue skin and a peacock feather crown',
    'shiva': 'Shiva with blue-grey skin, matted hair with a crescent moon, a snake around his neck',
    'rama': 'Rama with blue-green skin carrying a bow',
    'indra': 'Indra, king of the heavens, a fair-skinned bearded man with a tall golden crown, a short double-ended golden vajra held in his fist, riding the white elephant Airavata',
    'vishnu': 'Vishnu with blue skin and four arms holding a conch, discus, mace and lotus',
    'brahma': 'Brahma, an elderly god with four bearded faces and four arms, seated on a lotus',
    'ravana': 'Ravana, a powerful demon king with ten crowned heads in a row and twenty arms',
    'kumbhakarna': 'Kumbhakarna, a colossal giant demon with a huge crown, sleeping or towering over people',
    'parvati': 'Parvati, a graceful goddess in a red sari with golden jewellery',
    'lakshmi': 'Lakshmi, a goddess in a red sari seated on a pink lotus, gold coins falling from her hand',
    'yama': 'Yama, god of death, a dark-skinned king with a crown, holding a noose, riding a black buffalo',
    'surya': 'Surya, the sun god, radiant golden skin, riding a chariot pulled by seven white horses',
    'karna': 'Karna, a noble warrior with shining golden armour and golden earrings fused to his body',
    'bhima': 'Bhima, a huge muscular human warrior with a big mace',
    'vamana': 'Vamana, a small boy priest with a shaved head, a tuft of hair, an umbrella and a water pot',
}
RENAME = [(r'\s*like an? (umbrella|roof|canopy)', ' high above his head as a giant rocky roof'),
          (r'lifting Govardhan hill', 'lifting the whole green Govardhan mountain'), (r'\bLord Hanuman\b', 'Hanuman'), (r'\bbaby Hanuman\b', 'baby monkey god Hanuman'), (r'\byoung Lord Hanuman\b', 'young Hanuman')]


def _with_looks(p):
    import re
    for a, b in RENAME: p = re.sub(a, b, p)
    low = p.lower()
    hits = [(m.start(), v) for k, v in LOOKS.items() for m in [re.search(r'\b' + k, low)] if m]
    looks = [v for _, v in sorted(hits)]  # the figure named first leads the prompt
    if len(looks) > 1: looks.append('they are clearly different beings, each with their own look')
    return ('. '.join(looks) + '. Scene: ' + p) if looks else p


def make(prompts, style, out_dir, seed, model='flux', log=print, paid_model='black-forest-labs/flux.1-schnell'):
    os.makedirs(out_dir, exist_ok=True)
    token = os.environ.get('POLLINATIONS_TOKEN', '').strip()
    gap = 2 if token else 47  # anonymous: 1 image every 45 s
    if not token:
        log('  (no POLLINATIONS_TOKEN secret: using the slow anonymous service; add the free token for faster, sharper images)')
    paths = []
    for i, p in enumerate(prompts):
        path = os.path.join(out_dir, f'{i:02d}.jpg'); paths.append(path)
        if os.path.exists(path): continue
        full = f'{_with_looks(p)}. {style}'
        for attempt in range(8):
            im, err = _get(full, seed + i + attempt * 1000, model, token, paid_model)
            if im is not None:
                im.save(path, quality=95); log(f'  image {i + 1}/{len(prompts)} ok ({im.width}x{im.height}, {err} route)'); break
            log(f'  image {i + 1}: {err}, retrying'); time.sleep(2 if token else 47)
        else:
            prev = next((paths[j] for j in range(i - 1, -1, -1) if os.path.exists(paths[j])), None)
            if not prev: raise RuntimeError('Pollinations refused every request. Add the POLLINATIONS_TOKEN secret (free).')
            shutil.copy(prev, path); log(f'  image {i + 1}: gave up, reusing image {paths.index(prev) + 1}')
        time.sleep(gap)
    return paths
