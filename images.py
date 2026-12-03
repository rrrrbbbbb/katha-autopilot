"""Paintings from Pollinations. Free without a key, but anonymous use is slow, small (576x1024) and often refused
(HTTP 402/429/503). With the free POLLINATIONS_TOKEN secret (enter.pollinations.ai) it is faster and full size.
A painting that still fails after all retries is replaced by the previous one, so one bad image never stops the video."""
import os, time, io, shutil, urllib.parse
import requests
from PIL import Image

LEGACY = 'https://image.pollinations.ai/prompt/'
GEN = 'https://gen.pollinations.ai/image/'


def _get(full, seed, model, token):
    q = {'width': 1080, 'height': 1920, 'model': model, 'seed': seed, 'nologo': 'true', 'enhance': 'false'}
    enc = urllib.parse.quote(full, safe='')
    urls = []
    if token:
        urls.append((GEN + enc + '?' + urllib.parse.urlencode(q), {'Authorization': f'Bearer {token}'}))
        urls.append((LEGACY + enc + '?' + urllib.parse.urlencode({**q, 'token': token}), {'Authorization': f'Bearer {token}'}))
    else:
        urls.append((LEGACY + enc + '?' + urllib.parse.urlencode(q), {}))
    last = ''
    for url, h in urls:
        try:
            r = requests.get(url, headers=h, timeout=150)
            if r.status_code == 200 and r.headers.get('content-type', '').startswith('image'):
                return Image.open(io.BytesIO(r.content)).convert('RGB'), ''
            last = f'HTTP {r.status_code}'
        except Exception as e:
            last = str(e)[:80]
    return None, last


def make(prompts, style, out_dir, seed, model='flux', log=print):
    os.makedirs(out_dir, exist_ok=True)
    token = os.environ.get('POLLINATIONS_TOKEN', '').strip()
    gap = 2 if token else 16
    if not token:
        log('  (no POLLINATIONS_TOKEN secret: using the slow anonymous service; add the free token for faster, sharper images)')
    paths = []
    for i, p in enumerate(prompts):
        path = os.path.join(out_dir, f'{i:02d}.jpg'); paths.append(path)
        if os.path.exists(path): continue
        full = f'{p}. {style}'
        for attempt in range(8):
            im, err = _get(full, seed + i + attempt * 1000, model, token)
            if im is not None:
                im.save(path, quality=95); log(f'  image {i + 1}/{len(prompts)} ok ({im.width}x{im.height})'); break
            log(f'  image {i + 1}: {err}, retrying'); time.sleep(min(15 + attempt * 10, 60))
        else:
            prev = next((paths[j] for j in range(i - 1, -1, -1) if os.path.exists(paths[j])), None)
            if not prev: raise RuntimeError('Pollinations refused every request. Add the POLLINATIONS_TOKEN secret (free).')
            shutil.copy(prev, path); log(f'  image {i + 1}: gave up, reusing image {paths.index(prev) + 1}')
        time.sleep(gap)
    return paths
