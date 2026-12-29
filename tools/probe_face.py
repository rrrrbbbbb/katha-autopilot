import time, traceback
from huggingface_hub import hf_hub_download
for repo, fn in [('ezioruan/inswapper_128.onnx', 'inswapper_128.onnx'), ('netrunner-exe/Insight-Swap-models', 'inswapper_128.fp16.onnx'),
                 ('Aitrepreneur/insightface', 'inswapper_128.onnx'), ('hacksider/deep-live-cam', 'inswapper_128_fp16.onnx'), ('hacksider/deep-live-cam', 'inswapper_128.onnx')]:
    try: p = hf_hub_download(repo, fn); print('OK', repo, fn, p)
    except Exception as e: print('NO', repo, fn, str(e)[:120])
try:
    from insightface.app import FaceAnalysis
    app = FaceAnalysis(name='buffalo_l', providers=['CPUExecutionProvider']); app.prepare(ctx_id=-1, det_size=(640, 640)); print('buffalo_l OK')
except Exception: traceback.print_exc()
from gradio_client import Client
for sp in ['black-forest-labs/FLUX.1-dev', 'black-forest-labs/FLUX.1-Krea-dev']:
    try:
        c = Client(sp, verbose=False); print(sp, c.view_api(return_format='str', print_info=False)[:700])
        t = time.time(); r = c.predict(prompt='portrait photo of an Indian king, detailed', seed=1, randomize_seed=False, width=768, height=1344, guidance_scale=3.5, num_inference_steps=28, api_name='/infer')
        print(sp, 'generated in', round(time.time() - t), r)
    except Exception as e: print(sp, 'ERR', str(e)[:300])
