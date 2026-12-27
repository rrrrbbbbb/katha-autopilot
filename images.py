"""Paintings, free: Cloudflare Workers AI free tier when CF_ACCOUNT_ID/CF_API_TOKEN are set, else Pollinations. Free without a key, but anonymous use is slow, small (576x1024) and often refused
(HTTP 402/429/503). With the free POLLINATIONS_TOKEN secret (enter.pollinations.ai) it is faster and full size.
A painting that still fails after all retries is replaced by the previous one, so one bad image never stops the video."""
import os, time, io, shutil, base64, urllib.parse
import requests
from PIL import Image

LEGACY = 'https://image.pollinations.ai/prompt/'
GEN = 'https://gen.pollinations.ai/image/'


_logged = set()


CF_MODEL = '@cf/black-forest-labs/flux-2-klein-4b'


_acc = []


def _cf_clean():
    """Pick the real values out of whatever was pasted (a dashboard link, the 'curl ... Bearer <token>' test command, quotes, spaces)."""
    import re
    raw_a, raw_t = os.environ.get('CF_ACCOUNT_ID', ''), os.environ.get('CF_API_TOKEN', '')
    ids = re.findall(r'\b[0-9a-f]{32}\b', raw_a + ' ' + raw_t)
    acc = ids[0] if ids else raw_a.strip()
    m = re.search(r'Bearer\s+([A-Za-z0-9_\-]{30,})', raw_t)
    runs = re.findall(r'[A-Za-z0-9_\-]{30,}', raw_t)
    runs = [x for x in runs if not re.fullmatch(r'[0-9a-f]{32}', x)] or runs
    tok = m.group(1) if m else (max(runs, key=len) if runs else raw_t.strip())
    return acc, tok


def _cf_account():
    """The account id from the secret; if Cloudflare says it is wrong, ask Cloudflare which accounts the token belongs to."""
    if _acc: return _acc[0]
    acc, tok = _cf_clean()
    import re
    for nm, raw in (('CF_ACCOUNT_ID', os.environ.get('CF_ACCOUNT_ID', '')), ('CF_API_TOKEN', os.environ.get('CF_API_TOKEN', ''))):
        print(f"  ({nm}: {len(raw)} chars, {len(raw.split())} word(s), letters/digits {sum(c.isalnum() and c.isascii() for c in raw)}, "
              f"non-ASCII {sum(not c.isascii() for c in raw)}, spaces/newlines {sum(c.isspace() for c in raw)}, "
              f"has 32-hex id: {bool(re.search(r'[0-9a-f]{32}', raw))}, longest token-like run: {max([len(x) for x in re.findall(r'[A-Za-z0-9_-]+', raw)] or [0])})", flush=True)
    print(f"  (cleaned token: {len(tok)} chars)", flush=True)
    try:
        h = {'Authorization': f'Bearer {tok}'}
        v = requests.get('https://api.cloudflare.com/client/v4/user/tokens/verify', headers=h, timeout=30).json()
        print(f"  (cloudflare token check: {v.get('success')} {(v.get('result') or {}).get('status')} {v.get('errors') or ''})", flush=True)
        j = requests.get('https://api.cloudflare.com/client/v4/accounts', headers=h, timeout=30).json()
        ids = [a['id'] for a in (j.get('result') or [])]
        print(f"  (cloudflare: token sees {len(ids)} account(s); secret id {'matches' if acc in ids else 'does NOT match'} {'' if ids else j.get('errors')})", flush=True)
        if ids and acc not in ids: acc = ids[0]
    except Exception as e:
        print(f'  (cloudflare account lookup failed: {str(e)[:150]})', flush=True)
    _acc.append(acc); return acc


def _cloudflare(full, seed, w=1088, h=1920, model=None, refs=None):
    """Cloudflare Workers AI free tier: 10,000 neurons a day; one 1088x1920 image is about 310 (16 a day is about 5,000)."""
    acc, tok = _cf_account(), _cf_clean()[1]
    url = f'https://api.cloudflare.com/client/v4/accounts/{acc}/ai/run/{model or CF_MODEL}'
    form = {'prompt': (None, full[:2000]), 'width': (None, str(w)), 'height': (None, str(h)), 'seed': (None, str(seed % 2**31))}
    for i, b in enumerate((refs or [])[:4]): form[f'input_image_{i}'] = (f'ref{i}.jpg', b, 'image/jpeg')   # character references (cast.py)
    r = requests.post(url, headers={'Authorization': f'Bearer {tok}'}, files=form, timeout=180)
    if r.headers.get('content-type', '').startswith('image'):
        return r.content
    j = r.json() if 'json' in r.headers.get('content-type', '') else {}
    img = (j.get('result') or {}).get('image') if isinstance(j.get('result'), dict) else None
    if r.status_code == 200 and img:
        if img.startswith('http'): return requests.get(img, timeout=120).content
        return base64.b64decode(img.split(',')[-1])
    raise RuntimeError(f'HTTP {r.status_code} {str(j.get("errors") or r.text)[:200]}')


def _get(full, seed, model, token, paid_model=''):
    """Free routes only by default: Cloudflare (if its secrets are set), then anonymous Pollinations.
    The paid Pollinations key route is used only when config.json has "pollinations_paid": true."""
    q = {'width': 1080, 'height': 1920, 'seed': seed, 'nologo': 'true', 'enhance': 'false'}
    enc = urllib.parse.quote(full, safe='')
    routes = []
    if os.environ.get('CF_ACCOUNT_ID') and os.environ.get('CF_API_TOKEN') and 'cf' not in _off:
        routes.append(('cloudflare', lambda: _cloudflare(full, seed)))
    if token and paid_model and 'gen' not in _off:
        u = GEN + enc + '?' + urllib.parse.urlencode({**q, 'model': paid_model, 'key': token})
        routes.append(('gen', lambda: _http(u, {'Authorization': f'Bearer {token}'})))
    u2 = LEGACY + enc + '?' + urllib.parse.urlencode({**q, 'model': model})
    routes.append(('free', lambda: _http(u2, {})))
    last = ''
    for name, fn in routes:
        try:
            return Image.open(io.BytesIO(fn())).convert('RGB'), name
        except Exception as e:
            last = f'{name} {str(e)[:120]}'
            if name != 'free' and name not in _logged:
                _logged.add(name); print(f'  ({name} route failed: {str(e)[:220]})', flush=True)
            if name == 'gen' and '402' in str(e): _off.add('gen')          # no balance left: stop asking today
            if name == 'cloudflare' and ('429' in str(e) or '3036' in str(e) or 'neurons' in str(e).lower()): _off.add('cf')  # daily free limit used up
    return None, last


_off = set()


def _http(url, headers):
    r = requests.get(url, headers=headers, timeout=180)
    if r.status_code == 200 and r.headers.get('content-type', '').startswith('image'):
        return r.content
    raise RuntimeError(f'HTTP {r.status_code} {r.text[:200]!r}')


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
    'shiva': 'Shiva with a normal human face (not an elephant), blue-grey skin, matted hair with a crescent moon, a snake around his neck',
    'rama': 'Rama, a grown young prince with soft blue skin, long black hair, ancient Indian royal dhoti and gold ornaments, carrying a bow',
    'lakshman': 'Lakshmana, a grown young prince (not a child) with fair skin, ancient Indian dhoti and gold ornaments, carrying a bow',
    'sita': 'Sita, a graceful young princess in a traditional red or yellow sari with gold jewellery',
    'indra': 'Indra, king of the heavens, a HUMAN man with a human face, fair skin, a black beard, a tall golden crown and golden armour',
    'vishnu': 'Vishnu with blue skin and four arms holding a conch, discus, mace and lotus',
    'brahma': 'Brahma, an elderly god with four bearded faces and four arms, seated on a lotus',
    'ravana': 'Ravana, a powerful demon king with ten crowned heads in a row and twenty arms',
    'kumbhakarna': 'Kumbhakarna, a colossal giant demon with a huge crown, sleeping or towering over people',
    'kaliya': 'Kaliya, a giant dark serpent with many raised hoods (five heads) fanning out',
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
    hits = [(m.start(), v) for k, v in LOOKS.items() for m in [re.search(r'\b' + k + r"(?![’']s\b)", low)] if m]
    looks = [v for _, v in sorted(hits)]  # the figure named first leads the prompt
    if len(looks) > 1: looks.append('they are clearly different beings, each with their own look')
    return ('. '.join(looks) + '. Scene: ' + p) if looks else p


class QualityUnavailable(RuntimeError):
    pass


def make(prompts, style, out_dir, seed, model='flux', log=print, paid_model='black-forest-labs/flux.1-schnell', strict=False, refs=None):
    os.makedirs(out_dir, exist_ok=True)
    token = os.environ.get('POLLINATIONS_TOKEN', '').strip()
    cf = bool(os.environ.get('CF_ACCOUNT_ID') and os.environ.get('CF_API_TOKEN'))
    if not paid_model: token = ''   # free only
    gap = 2 if (cf or token) else 47  # anonymous Pollinations: 1 image every 45 s
    log('  images: ' + ('Cloudflare free tier (full size)' if cf else 'anonymous Pollinations (free, small, slow): add CF_ACCOUNT_ID and CF_API_TOKEN for full size'))
    paths = []
    for i, p in enumerate(prompts):
        path = os.path.join(out_dir, f'{i:02d}.jpg'); paths.append(path)
        if os.path.exists(path): continue
        rb, pre = (refs[i] if refs and i < len(refs) else ([], ''))
        full = f'{pre}{_with_looks(p) if not rb else p}. {style}'
        for attempt in range(8):
            if strict:   # full quality only: Cloudflare or nothing
                if 'cf' in _off or not cf:
                    raise QualityUnavailable('Cloudflare free allowance used up or not set: not posting low-quality pictures')
                # the first picture (the thumbnail) and the last one (the reveal) use the better 9B model; the rest use 4B,
                # which keeps two videos a day inside Cloudflare's free 10,000-unit allowance
                big = i == 0 and 'cf9' not in _off   # only the cover uses 9B: 12 pictures a reel must fit the free allowance
                m = '@cf/black-forest-labs/flux-2-klein-9b' if big else CF_MODEL
                try:
                    im, err = Image.open(io.BytesIO(_cloudflare(full, seed + i + attempt * 1000, 768, 1344, m, rb))).convert('RGB').resize((1080, 1920), Image.LANCZOS), ('cloudflare-9b' if big else 'cloudflare')
                except Exception as e:
                    im, err = None, f'cloudflare {str(e)[:150]}'
                    quota = '429' in str(e) or '3036' in str(e) or 'neurons' in str(e).lower()
                    if big: _off.add('cf9')          # 9B unavailable: use 4B for the rest of this video
                    elif quota: _off.add('cf')
            else:
                im, err = _get(full, seed + i + attempt * 1000, model, token, paid_model)
            if im is not None:
                im.save(path, quality=95); log(f'  image {i + 1}/{len(prompts)} ok ({im.width}x{im.height}, {err} route)'); break
            log(f'  image {i + 1}: {err}, retrying'); time.sleep(2 if (cf or token) else 47)
        else:
            if strict: raise QualityUnavailable(f'image {i + 1} failed 8 times: {err}')
            prev = next((paths[j] for j in range(i - 1, -1, -1) if os.path.exists(paths[j])), None)
            if not prev: raise RuntimeError('Pollinations refused every request. Add the POLLINATIONS_TOKEN secret (free).')
            shutil.copy(prev, path); log(f'  image {i + 1}: gave up, reusing image {paths.index(prev) + 1}')
        time.sleep(gap)
    return paths


def fit_manual(files, out_dir):
    """Pictures made by hand (e.g. in ChatGPT): crop the centre to 9:16 and scale to 1080x1920."""
    os.makedirs(out_dir, exist_ok=True)
    out = []
    for i, f in enumerate(files):
        im = Image.open(f).convert('RGB'); w, h = im.size
        if w / h > 9 / 16:
            nw = int(h * 9 / 16); im = im.crop(((w - nw) // 2, 0, (w - nw) // 2 + nw, h))
        else:
            nh = int(w * 16 / 9); im = im.crop((0, (h - nh) // 2, w, (h - nh) // 2 + nh))
        p = os.path.join(out_dir, f'{i:02d}.jpg'); im.resize((1080, 1920), Image.LANCZOS).save(p, quality=95); out.append(p)
    return out
