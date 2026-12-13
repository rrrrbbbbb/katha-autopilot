"""Depth map for a picture (near = 1, far = 0), used for the 2.5D parallax 'living picture' motion.
Free and offline: MiDaS v2.1 small (ONNX, from the MiDaS GitHub release), runs on CPU in about a second."""
import os, urllib.request
import numpy as np
from PIL import Image, ImageFilter
URL = 'https://github.com/isl-org/MiDaS/releases/download/v2_1/model-small.onnx'
PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'models', 'midas_small.onnx')
_sess = None

def _session():
    global _sess
    if _sess is None:
        if not os.path.exists(PATH):
            os.makedirs(os.path.dirname(PATH), exist_ok=True); urllib.request.urlretrieve(URL, PATH)
        import onnxruntime as ort
        _sess = ort.InferenceSession(PATH, providers=['CPUExecutionProvider'])
    return _sess

def depth(im):
    """im: PIL RGB. Returns float32 array of im's size, 0..1 (1 = nearest)."""
    s = _session()
    x = np.asarray(im.convert('RGB').resize((256, 256), Image.BICUBIC), dtype=np.float32) / 255
    x = ((x - [0.485, 0.456, 0.406]) / [0.229, 0.224, 0.225]).transpose(2, 0, 1)[None].astype(np.float32)
    d = s.run(None, {s.get_inputs()[0].name: x})[0].squeeze()
    d = (d - np.percentile(d, 2)) / max(1e-6, np.percentile(d, 98) - np.percentile(d, 2))
    d = Image.fromarray((np.clip(d, 0, 1) * 255).astype(np.uint8)).resize(im.size, Image.BICUBIC).filter(ImageFilter.GaussianBlur(max(4, im.width // 90)))
    return np.asarray(d, dtype=np.float32) / 255
