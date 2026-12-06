"""One-off: paint artwork for the channel profile picture and banner with the free Cloudflare model.
Run with:  python run.py --story __branding__   (saves branding/raw/*.jpg)"""
import os, io
from PIL import Image
import images

STYLE = 'hyper-realistic cinematic devotional digital painting, rich warm gold, saffron and deep maroon tones, soft glowing light, highly detailed, no text, no letters, no watermark'
ART = {
    'dp_all': (1024, 1024, 'a large glowing golden Om symbol in the center, arranged around it in a balanced circle: a golden gada mace with a round head, a golden bansuri flute with a peacock feather, a golden trishul trident with a small damru drum tied to it, and a small golden plate of modak sweets, soft golden light rays, deep maroon background, symmetrical centered emblem composition'),
    'dp_all2': (1024, 1024, 'a round golden devotional emblem medallion: a glowing Om symbol at the center, surrounded by four small golden symbols at the four sides: a mace, a flute with a peacock feather, a trishul trident, and a lotus, ornate golden filigree ring, deep maroon background, centered, symmetrical'),
}


def make(log=print):
    os.makedirs('branding/raw', exist_ok=True)
    for name, (w, h, p) in ART.items():
        for seed in (3, 17, 55):
            try:
                data = images._cloudflare(f'{p}. {STYLE}', seed, w, h)
                Image.open(io.BytesIO(data)).convert('RGB').save(f'branding/raw/{name}_{seed}.jpg', quality=93)
                log(f'  branding {name} seed {seed} ok')
            except Exception as e:
                log(f'  branding {name} seed {seed} failed: {str(e)[:150]}')
