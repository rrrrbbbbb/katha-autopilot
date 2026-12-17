"""Narration. Default: Kokoro (free, open-source, runs offline inside GitHub, Hindi voice hm_omega).
Optional: Microsoft Edge voices (names ending in 'Neural'), but Microsoft often blocks GitHub's servers.
One clip per script line, joined with short pauses, so every line's start and end time is known exactly."""
import os, subprocess, urllib.request, wave
from pathlib import Path
import numpy as np

SR = 24000
LEAD, GAP, TAIL = 0.4, 0.38, 1.4
KDIR = Path(os.environ.get('KOKORO_DIR', Path.home() / '.kokoro'))
FILES = {'kokoro-v1.0.onnx': 'https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx',
         'voices-v1.0.bin': 'https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin'}
_k = None


def _kokoro():
    global _k
    if _k is None:
        KDIR.mkdir(parents=True, exist_ok=True)
        for name, url in FILES.items():
            p = KDIR / name
            if not (p.exists() and p.stat().st_size > 1_000_000):
                print(f'  downloading voice model {name} (once)...', flush=True)
                tmp = p.with_suffix('.part'); urllib.request.urlretrieve(url, tmp); tmp.rename(p)
        from kokoro_onnx import Kokoro
        _k = Kokoro(str(KDIR / 'kokoro-v1.0.onnx'), str(KDIR / 'voices-v1.0.bin'))
    return _k


def _say_kokoro(text, voice, speed):
    lang = 'hi' if voice.startswith('h') else 'en-gb' if voice.startswith('b') else 'en-us'
    x, sr = _kokoro().create(text, voice=voice, speed=speed, lang=lang)
    x = np.asarray(x, dtype=np.float32)
    if sr != SR: x = np.interp(np.arange(int(len(x) * SR / sr)) * sr / SR, np.arange(len(x)), x).astype(np.float32)
    return x


def _say_edge(text, voice, rate, path):
    import asyncio, edge_tts
    async def go(): await edge_tts.Communicate(text, voice, rate=rate).save(path)
    asyncio.run(go())
    raw = subprocess.run(['ffmpeg', '-loglevel', 'error', '-i', path, '-f', 's16le', '-ac', '1', '-ar', str(SR), '-'], capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768


def write_wav(path, x):
    x = np.clip(x, -1, 1)
    with wave.open(path, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((x * 32767).astype(np.int16).tobytes())


def make(lines, voice, rate, out_dir, offline=False, log=print, speed=1.0):
    """returns (wav_path, [(start, end)], duration)"""
    os.makedirs(out_dir, exist_ok=True)
    parts, times, t = [np.zeros(int(LEAD * SR), np.float32)], [], LEAD
    for i, text in enumerate(lines):
        if offline:
            clip = np.zeros(int(max(1.6, len(text) / 13) * SR), np.float32)
        elif voice.endswith('Neural'):
            try: clip = _say_edge(text, voice, rate, os.path.join(out_dir, f'line{i:02d}.mp3'))
            except Exception as e:   # Edge voice unreachable: use the offline voice so the reel still goes out
                log(f'  edge voice failed ({str(e)[:60]}), using offline voice'); clip = _say_kokoro(text, 'hm_omega', 1.2)
        else:
            clip = _say_kokoro(text, voice, speed)
        if not offline:
            nz = np.nonzero(np.abs(clip) > 0.01)[0]
            if len(nz): clip = clip[max(0, nz[0] - 1200): nz[-1] + 2400]
        times.append((t, t + len(clip) / SR)); t += len(clip) / SR + GAP
        parts += [clip, np.zeros(int(GAP * SR), np.float32)]
        log(f'  voice line {i + 1}/{len(lines)} {len(clip) / SR:.1f}s')
    parts.append(np.zeros(int(TAIL * SR), np.float32))
    x = np.concatenate(parts); x = x / max(1e-6, np.abs(x).max()) * 0.9
    path = os.path.join(out_dir, 'narration.wav'); write_wav(path, x)
    return path, times, len(x) / SR
