"""One-off: compare Cloudflare's klein-4b and klein-9b on the same scenes. python run.py --story __cftest__"""
import os, io
from PIL import Image
import images, json
STYLE = json.load(open('config.json', encoding='utf-8'))['style_prompt']
SCENES = {
 'jatayu': 'Jatayu, a giant old vulture king with a small golden crown, attacking Ravana in mid-air above a forest to rescue Sita, Ravana in his flying chariot',
 'ravana': 'Ravana, a powerful demon king with ten crowned heads in a row and twenty arms, standing proudly in his golden palace in Lanka',
 'sitaram': 'Rama breaking the giant bow of Shiva in the court of King Janaka, Sita watching shyly with a flower garland, kings and sages amazed',
 'ramlakshman': 'Rama and Lakshmana, two young princes in ancient Indian dhotis with bows, standing sadly by a riverbank at dusk',
}
def run(log=print):
    os.makedirs('branding/raw', exist_ok=True)
    for name, p in SCENES.items():
        full = images._with_looks(p) + '. ' + STYLE
        for m in ('@cf/black-forest-labs/flux-2-klein-4b', '@cf/black-forest-labs/flux-2-klein-9b'):
            try:
                im = Image.open(io.BytesIO(images._cloudflare(full, 5, 768, 1344, m))).convert('RGB')
                im.save(f"branding/raw/cf_{name}_{m.split('-')[-1]}.jpg", quality=92); log(f'  {name} {m}: ok {im.size}')
            except Exception as e:
                log(f'  {name} {m}: failed {str(e)[:200]}')
