"""Gemini image generation (Google AI Studio key). Used as a second high-quality source when Cloudflare's daily allowance is used up."""
import os, base64, io, requests
from PIL import Image

API = 'https://generativelanguage.googleapis.com/v1beta'


def models():
    k = os.environ.get('GEMINI_API_KEY', '').strip()
    j = requests.get(f'{API}/models', params={'key': k, 'pageSize': 1000}, timeout=60).json()
    return [m['name'].split('/')[-1] for m in j.get('models', []) if 'image' in m['name'] or 'imagen' in m['name']]


def generate(prompt, model, aspect='9:16'):
    k = os.environ.get('GEMINI_API_KEY', '').strip()
    if model.startswith('imagen'):
        r = requests.post(f'{API}/models/{model}:predict', params={'key': k}, timeout=180,
                          json={'instances': [{'prompt': prompt}], 'parameters': {'sampleCount': 1, 'aspectRatio': aspect}})
        j = r.json()
        if r.status_code != 200: raise RuntimeError(f'HTTP {r.status_code} {str(j)[:300]}')
        b = j['predictions'][0]['bytesBase64Encoded']
    else:
        r = requests.post(f'{API}/models/{model}:generateContent', params={'key': k}, timeout=180,
                          json={'contents': [{'parts': [{'text': prompt}]}],
                                'generationConfig': {'responseModalities': ['IMAGE'], 'imageConfig': {'aspectRatio': aspect}}})
        j = r.json()
        if r.status_code != 200: raise RuntimeError(f'HTTP {r.status_code} {str(j)[:300]}')
        parts = j['candidates'][0]['content']['parts']
        b = next(p['inlineData']['data'] for p in parts if 'inlineData' in p)
    return Image.open(io.BytesIO(base64.b64decode(b))).convert('RGB')


def test(log=print):
    ms = models(); log(f'  gemini image models: {ms}')
    os.makedirs('branding/raw', exist_ok=True)
    for m in ms:
        try:
            im = generate('young blue-skinned boy Krishna, about 7 years old, lifting the whole green Govardhan mountain on his little finger, villagers and cows sheltering under it from heavy rain, cinematic realistic devotional painting, no text', m)
            im.save(f'branding/raw/gem_{m}.jpg', quality=92); log(f'  gemini {m}: ok {im.size}')
        except Exception as e:
            log(f'  gemini {m}: failed {str(e)[:250]}')
