"""Image-to-video through free Hugging Face ZeroGPU Spaces (Wan 2.2 fast). python i2v.py IMG "prompt" OUT.mp4 [--probe]"""
def hf_client(space):
    """gradio Client, with the HF_TOKEN secret when there is one (newer gradio_client calls it token=, older hf_token=)"""
    from gradio_client import Client
    t = os.environ.get('HF_TOKEN') or None
    if not t: return Client(space, verbose=False)
    try: return Client(space, verbose=False, token=t)
    except TypeError: return Client(space, verbose=False, hf_token=t)


import sys, shutil, time, os
from gradio_client import Client, handle_file
DUR = float(os.environ.get('I2V_SECONDS', '5'))
SPACES = ['zerogpu-aoti/wan2-2-fp8da-aoti-faster', 'zerogpu-aoti/wan2-2-fp8da-aoti', 'r3gm/wan2-2-fp8da-aoti-preview', 'multimodalart/wan2-2-fast', 'zerogpu-aoti/wan2-2-fp8da-aoti-faster']

def run(img, prompt, out, probe=False):
    for sp in SPACES:
        try:
            c = hf_client(sp)
        except Exception as e:
            print(f'{sp}: not reachable ({str(e)[:120]})'); continue
        if probe: print(sp, c.view_api(return_format='str', print_info=False)[:1500])
        for api in ('/generate_video', None):
            try:
                t = time.time()
                kw = dict(input_image=handle_file(img), prompt=prompt, duration_seconds=DUR, api_name=api) if api else dict()
                r = c.predict(**kw) if api else c.predict(handle_file(img), prompt, fn_index=0)
                v = r[0] if isinstance(r, (list, tuple)) else r
                v = v.get('video') if isinstance(v, dict) else v
                shutil.copy(v, out); print(f'{sp}: ok in {time.time() - t:.0f}s -> {out}'); return sp
            except Exception as e:
                print(f'{sp} {api}: {str(e)[:300]}')
    return None

if __name__ == '__main__':
    run(sys.argv[1], sys.argv[2], sys.argv[3], '--probe' in sys.argv)
