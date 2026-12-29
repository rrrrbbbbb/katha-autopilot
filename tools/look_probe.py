import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import scene
from PIL import Image
out = 'previews/lookprobe'; os.makedirs(out, exist_ok=True)
L = {k: json.load(open(f'characters/realistic3d/{k}.json'))['look'] for k in ('parikshit', 'krishna')}
S = ("3D animated feature film still, semi-realistic CGI like a modern Indian mythology animation series, realistic human proportions, normal head size, "
     "natural eyes, smooth stylised 3D skin shading, soft global illumination, warm natural daylight, Unreal Engine 5 render, not a photograph")
for k, look in L.items():
    p = f"Three-quarter length portrait of {k.title()}: {look}. Attractive, detailed costume and jewellery, plain soft background. {S}"
    for name, fn in (('a_krea', lambda o: scene.krea(p, o, 7, _order=('black-forest-labs/FLUX.1-Krea-dev',))),
                     ('b_dev', lambda o: scene.krea(p, o, 7, _order=('black-forest-labs/FLUX.1-dev',))),
                     ('c_kontext', lambda o: scene.kontext(f'characters/realistic/{k}.jpg', "Transform this photo into a 3D animated Pixar-style CGI character render, "
                        "semi-realistic, keep the same person, face, costume and pose, keep realistic proportions, smooth 3D shading, soft studio lighting", o, 7, 9 / 16))):
        try: fn(f'{out}/{k}_{name}.jpg'); print('ok', k, name)
        except Exception as e: print('fail', k, name, str(e)[:150])
fs = sorted(f for f in os.listdir(out) if f.endswith('.jpg') and f != 'sheet.jpg')
ims = [Image.open(f'{out}/{f}').resize((300, 525)) for f in fs]; c = Image.new('RGB', (300 * len(ims), 525))
for i, im in enumerate(ims): c.paste(im, (i * 300, 0))
c.save(f'{out}/sheet.jpg'); print(fs)
