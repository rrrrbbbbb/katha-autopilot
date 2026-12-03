"""Narration with free Microsoft Edge neural voices (edge-tts). One clip per script line, joined with short pauses,
so every line's start and end time is known exactly."""
import asyncio, os, subprocess, wave
import numpy as np

SR = 24000
LEAD, GAP, TAIL = 0.4, 0.38, 1.4


def _tts(text, voice, rate, path):
    import edge_tts
    async def go():
        await edge_tts.Communicate(text, voice, rate=rate).save(path)
    for attempt in range(4):
        try:
            asyncio.run(go()); return
        except Exception:
            if attempt == 3: raise
            import time; time.sleep(5 * (attempt + 1))


def _read(path):
    raw = subprocess.run(['ffmpeg', '-loglevel', 'error', '-i', path, '-f', 's16le', '-ac', '1', '-ar', str(SR), '-'], capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768


def write_wav(path, x):
    x = np.clip(x, -1, 1)
    with wave.open(path, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((x * 32767).astype(np.int16).tobytes())


def make(lines, voice, rate, out_dir, offline=False, log=print):
    """returns (wav_path, [(start, end)], duration)"""
    os.makedirs(out_dir, exist_ok=True)
    parts, times, t = [np.zeros(int(LEAD * SR), np.float32)], [], LEAD
    for i, text in enumerate(lines):
        if offline:  # test mode: silence of a plausible length
            clip = np.zeros(int(max(1.6, len(text) / 13) * SR), np.float32)
        else:
            mp3 = os.path.join(out_dir, f'line{i:02d}.mp3')
            if not os.path.exists(mp3):
                _tts(text, voice, rate, mp3)
            clip = _read(mp3)
            nz = np.nonzero(np.abs(clip) > 0.01)[0]          # trim leading/trailing silence
            if len(nz): clip = clip[max(0, nz[0] - 1200): nz[-1] + 2400]
        times.append((t, t + len(clip) / SR))
        t += len(clip) / SR + GAP
        parts += [clip, np.zeros(int(GAP * SR), np.float32)]
        log(f'  voice line {i + 1}/{len(lines)} {len(clip) / SR:.1f}s')
    parts.append(np.zeros(int(TAIL * SR), np.float32))
    x = np.concatenate(parts)
    path = os.path.join(out_dir, 'narration.wav'); write_wav(path, x * 0.95)
    return path, times, len(x) / SR
