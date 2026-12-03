"""Paintings from Pollinations (free). Anonymous use is limited to about 1 request every 15 s, so calls are spaced out.
Set the POLLINATIONS_TOKEN secret (free sign-up at auth.pollinations.ai) for faster calls and no watermark."""
import os, time, io, urllib.parse
import requests
from PIL import Image

BASE = 'https://image.pollinations.ai/prompt/'


def make(prompts, style, out_dir, seed, model='flux', log=print):
    os.makedirs(out_dir, exist_ok=True)
    token = os.environ.get('POLLINATIONS_TOKEN', '').strip()
    headers = {'Authorization': f'Bearer {token}'} if token else {}
    gap = 3 if token else 16
    paths = []
    for i, p in enumerate(prompts):
        path = os.path.join(out_dir, f'{i:02d}.jpg')
        paths.append(path)
        if os.path.exists(path):
            continue
        full = f'{p}. {style}'
        q = urllib.parse.urlencode({'width': 1080, 'height': 1920, 'model': model, 'seed': seed + i, 'nologo': 'true', 'enhance': 'false'})
        url = BASE + urllib.parse.quote(full, safe='') + '?' + q
        for attempt in range(6):
            try:
                r = requests.get(url, headers=headers, timeout=180)
                if r.status_code == 200 and r.headers.get('content-type', '').startswith('image'):
                    im = Image.open(io.BytesIO(r.content)).convert('RGB')
                    im.save(path, quality=95)
                    log(f'  image {i + 1}/{len(prompts)} ok ({im.width}x{im.height})')
                    break
                log(f'  image {i + 1}: HTTP {r.status_code}, retrying')
            except Exception as e:  # network hiccup
                log(f'  image {i + 1}: {e}, retrying')
            time.sleep(20 + attempt * 20)
        else:
            raise RuntimeError(f'Pollinations failed for image {i + 1}')
        time.sleep(gap)
    return paths
