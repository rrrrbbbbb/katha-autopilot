"""One-off: paint artwork for the channel profile picture and banner with the free Cloudflare model.
Run with:  python run.py --story __branding__   (saves branding/raw/*.jpg)"""
import os, io
from PIL import Image
import images

STYLE = 'hyper-realistic cinematic devotional digital painting, rich warm gold, saffron and deep maroon tones, soft glowing light, highly detailed, no text, no letters, no watermark'
ART = {
    'dp_hanuman': (1024, 1024, 'portrait of the monkey god Hanuman with a real monkey face and muzzle, golden-brown fur, golden crown, eyes closed in peaceful meditation, hands folded in namaste, glowing golden divine aura behind his head, deep maroon background, centered head and shoulders'),
    'dp_om': (1024, 1024, 'a large glowing golden Om symbol carved in shining gold, floating above a small brass diya flame, golden light rays and sparkles, deep maroon background, centered composition'),
    'dp_flute': (1024, 1024, 'a golden bansuri flute with a single bright peacock feather resting on a dark maroon silk cloth, warm golden glow and bokeh, centered composition, close-up'),
    'dp_trishul': (1024, 1024, 'a golden ornate kalash pot with mango leaves and a coconut, marigold flowers, brass diya flames around it, deep maroon background with golden glow, centered composition'),
}


def make(log=print):
    os.makedirs('branding/raw', exist_ok=True)
    for name, (w, h, p) in ART.items():
        for seed in (7, 41):
            try:
                data = images._cloudflare(f'{p}. {STYLE}', seed, w, h)
                Image.open(io.BytesIO(data)).convert('RGB').save(f'branding/raw/{name}_{seed}.jpg', quality=93)
                log(f'  branding {name} seed {seed} ok')
            except Exception as e:
                log(f'  branding {name} seed {seed} failed: {str(e)[:150]}')
