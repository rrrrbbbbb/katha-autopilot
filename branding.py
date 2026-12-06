"""One-off: paint artwork for the channel profile picture and banner with the free Cloudflare model.
Run with:  python run.py --story __branding__   (saves branding/raw/*.jpg)"""
import os, io
from PIL import Image
import images

STYLE = 'hyper-realistic cinematic devotional digital painting, rich warm gold, saffron and deep maroon tones, soft glowing light, highly detailed, no text, no letters, no watermark'
ART = {
    'avatar': (1024, 1024, 'a single glowing brass oil lamp diya with a bright flame resting on an open ancient palm-leaf manuscript, scattered pink lotus petals, deep maroon background with soft golden bokeh, centered composition, close-up'),
    'avatar2': (1024, 1024, 'a golden lotus flower with a bright divine glow rising from dark water, a small brass diya flame at its heart, deep maroon background with golden light rays, centered composition'),
    'banner': (1920, 1088, 'wide panoramic view of an ancient Indian stone temple on a river ghat at golden sunrise, hundreds of small diyas floating on the calm river, soft mist, distant hills, the middle of the sky is calm and empty'),
    'banner2': (1920, 1088, 'wide panoramic view of a mystical forest ashram at dawn, a giant banyan tree, golden sun rays through the mist, a calm river with lotus flowers, the middle of the image is calm and open'),
}


def make(log=print):
    os.makedirs('branding/raw', exist_ok=True)
    for name, (w, h, p) in ART.items():
        for seed in (11, 29):
            try:
                data = images._cloudflare(f'{p}. {STYLE}', seed, w, h)
                Image.open(io.BytesIO(data)).convert('RGB').save(f'branding/raw/{name}_{seed}.jpg', quality=93)
                log(f'  branding {name} seed {seed} ok')
            except Exception as e:
                log(f'  branding {name} seed {seed} failed: {str(e)[:150]}')
