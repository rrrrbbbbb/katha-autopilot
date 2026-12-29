"""Keeps a character's face the same in every scene (free, runs on the GitHub runner's CPU).
  similarity(scene, ref)  -> 0..1, how much the main face in the scene matches the character design
  swap(scene, ref, out)   -> puts the design's face on the matching person in the scene (inswapper, then a light sharpen)
"""
import os
import numpy as np

_app = _swapper = None


def _load():
    global _app, _swapper
    if _app is None:
        import time
        from insightface.app import FaceAnalysis
        for t in range(4):   # the model download sometimes fails: retry
            try:
                _app = FaceAnalysis(name='buffalo_l', providers=['CPUExecutionProvider']); _app.prepare(ctx_id=-1, det_size=(640, 640)); break
            except Exception as e:
                print(f'  face model: {str(e)[:80]}'); time.sleep(15)
                if t == 3: raise
    return _app


def _swap_model():
    global _swapper
    if _swapper is None:
        import insightface
        from huggingface_hub import hf_hub_download
        p = None
        for repo in ('ezioruan/inswapper_128.onnx', 'hacksider/deep-live-cam', 'Aitrepreneur/insightface'):
            try: p = hf_hub_download(repo, 'inswapper_128.onnx'); break
            except Exception: pass
        _swapper = insightface.model_zoo.get_model(p, providers=['CPUExecutionProvider'])
    return _swapper


def _faces(path):
    import cv2
    img = cv2.imread(path)
    return img, sorted(_load().get(img), key=lambda f: -(f.bbox[2] - f.bbox[0]) * (f.bbox[3] - f.bbox[1]))


def ref_face(ref):
    _, fs = _faces(ref)
    return fs[0] if fs else None


def similarity(scene, ref):
    """best match between the design's face and any face in the scene (None: no face to compare)"""
    r = ref_face(ref)
    if r is None: return None
    _, fs = _faces(scene)
    if not fs: return None
    return max(float(np.dot(f.normed_embedding, r.normed_embedding)) for f in fs)


def swap(scene, ref, out):
    """swap the design's face onto the scene face that already looks most like the character"""
    import cv2
    r = ref_face(ref)
    img, fs = _faces(scene)
    if r is None or not fs: return False
    tgt = max(fs, key=lambda f: float(np.dot(f.normed_embedding, r.normed_embedding)))
    res = _swap_model().get(img, tgt, r, paste_back=True)
    x0, y0, x1, y1 = [int(v) for v in tgt.bbox]   # light sharpen on the face only (inswapper works at 128 px)
    pad = int((x1 - x0) * 0.25); x0, y0 = max(0, x0 - pad), max(0, y0 - pad); x1, y1 = min(res.shape[1], x1 + pad), min(res.shape[0], y1 + pad)
    roi = res[y0:y1, x0:x1]; blur = cv2.GaussianBlur(roi, (0, 0), 1.2); res[y0:y1, x0:x1] = cv2.addWeighted(roi, 1.5, blur, -0.5, 0)
    cv2.imwrite(out, res, [cv2.IMWRITE_JPEG_QUALITY, 95]); return True
