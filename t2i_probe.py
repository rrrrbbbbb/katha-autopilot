import shutil, time, os
from gradio_client import Client, handle_file
os.makedirs('previews/t2i', exist_ok=True)
P = ("Character design of Bhasmasura, a powerful asura with dark charcoal skin, glowing red eyes, long wild black hair, gold crown and ornaments, red silk dhoti, "
     "full body standing. cinematic 3D devotional render, Pixar-quality stylized realism, glossy detailed skin and jewellery, soft rim light, plain soft background, vertical 9:16, no text")
def tryit(space, kw, out):
    try:
        c = Client(space, verbose=False); t = time.time()
        r = c.predict(**kw); v = r[0] if isinstance(r, (list, tuple)) else r
        v = v.get('path') if isinstance(v, dict) else v
        shutil.copy(v, out); print(f'{space}: ok {time.time()-t:.0f}s'); return out
    except Exception as e: print(f'{space}: {str(e)[:300]}')
ref = tryit('black-forest-labs/FLUX.1-schnell', dict(prompt=P, width=768, height=1344, num_inference_steps=4, api_name='/infer'), 'previews/t2i/schnell.webp') or \
      tryit('black-forest-labs/FLUX.1-dev', dict(prompt=P, width=768, height=1344, api_name='/infer'), 'previews/t2i/dev.webp')
for sp in ['black-forest-labs/FLUX.1-Kontext-Dev']:
    try: print(Client(sp, verbose=False).view_api(return_format='str', print_info=False)[:1200])
    except Exception as e: print(sp, str(e)[:200])
if ref:
    tryit('black-forest-labs/FLUX.1-Kontext-Dev', dict(input_image=handle_file(ref), prompt="Show this same character, same face, skin, crown and clothes, close-up, placing his hand on his own head with a shocked expression as flames burst around him, dark forest at night, cinematic 3D devotional render, vertical 9:16", api_name='/infer'), 'previews/t2i/kontext.webp')
