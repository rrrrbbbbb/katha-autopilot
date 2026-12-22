"""Style sample only (posts nothing): 3 pictures in the flat Pichwai-vector look, 4B model, small size."""
import io, os
from PIL import Image
import images
STYLE = ("flat vector illustration in Indian Pichwai folk-art style, clean bold dark outlines, flat solid colours, simple geometric shapes, "
         "deep indigo night sky full of small gold eight-pointed stars and white dots, stepped crystal-like lavender and teal mountains, "
         "flat emerald green ground with tiny white flowers, cute rounded characters with simple friendly faces, gold halos with rays, "
         "red and gold clothing, subtle paper grain texture, storybook composition, vertical 9:16, no text, no letters, no border, not 3D, not photo")
SCENES = {
 'ganesha_race': 'Lord Ganesha with an elephant head and big belly, wearing a golden crown, happily walking in a circle around Lord Shiva and Goddess Parvati who sit on a throne with golden halos, his small mouse beside him',
 'hanuman_mountain': 'Lord Hanuman, a strong monkey god with a golden crown and red dhoti, flying through the starry night sky carrying a whole green mountain on one hand',
 'krishna_kaliya': 'little blue-skinned Lord Krishna with a peacock feather in his crown, dancing on the many hoods of a giant dark serpent in a blue river, playing his flute',
}
os.makedirs('previews/vector', exist_ok=True)
for i, (name, p) in enumerate(SCENES.items()):
    try:
        b = images._cloudflare(images._with_looks(p) + '. ' + STYLE, 777 + i, 768, 1344)
        Image.open(io.BytesIO(b)).convert('RGB').save(f'previews/vector/{name}.jpg', quality=92); print(name, 'ok')
    except Exception as e:
        print(name, 'failed', str(e)[:200])
