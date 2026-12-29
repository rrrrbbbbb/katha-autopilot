"""Narration. Default: Kokoro (free, open-source, runs offline inside GitHub, Hindi voice hm_omega).
Optional: Microsoft Edge voices (names ending in 'Neural'), but Microsoft often blocks GitHub's servers.
One clip per script line, joined with short pauses, so every line's start and end time is known exactly."""
import os, subprocess, urllib.request, wave
from pathlib import Path
import numpy as np

SR = 24000
LEAD, GAP, TAIL = 0.4, 0.38, 1.4
PACE = {'short': (0.1, 0.16, 0.9), 'long': (0.3, 0.28, 1.4)}   # lead-in, gap between lines, tail (seconds)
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


# ---- Google Gemini voices (e.g. 'gemini:Kore'): natural, expressive; small free daily allowance ----
GEM_MODELS = (('gemini-2.5-flash-preview-tts', True), ('gemini-3.1-flash-tts-preview', False), ('gemini-3.8-flash-tts', False))   # (model, takes a spoken style note)
GEM_STYLE = {'long': 'Read this in Hindi like a warm, engaging Indian kathavachak telling a sacred story to devotees: a steady lively pace, never slow or dragging, with feeling and reverence. Pause about one second between lines: ',
             'short': 'Read this in Hindi like a gripping Indian storyteller telling a sacred story: fast-paced and energetic like a viral Shorts narrator, with feeling and reverence, never slow. Pause about one second between lines: '}


def _gem_chunk(lines, name, style, log):
    import base64, time, requests
    key = os.environ.get('GEMINI_API_KEY', '').strip()
    if not key: raise RuntimeError('no GEMINI_API_KEY')
    for m, styled in GEM_MODELS:
        text = (GEM_STYLE[style] if styled else '') + '\n'.join(lines)   # newer models read a style note aloud: plain text there
        for attempt in range(3):
            r = requests.post(f'https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent?key={key}', timeout=240, json={
                'contents': [{'parts': [{'text': text}]}],
                'generationConfig': {'responseModalities': ['AUDIO'], 'speechConfig': {'voiceConfig': {'prebuiltVoiceConfig': {'voiceName': name}}}}})
            if r.status_code == 429:
                if 'PerDay' in r.text or 'per day' in r.text.lower() or attempt == 2: break
                log('  gemini voice: busy, waiting a minute'); time.sleep(65); continue
            if r.status_code >= 500 and attempt < 2: time.sleep(20); continue
            if r.status_code >= 400: log(f'  {m}: {r.status_code}'); break
            log(f'  voice model {m}')
            pcm = base64.b64decode(r.json()['candidates'][0]['content']['parts'][0]['inlineData']['data'])
            return np.frombuffer(pcm, dtype=np.int16).astype(np.float32) / 32768
    raise RuntimeError(f'gemini voice unavailable ({r.status_code}: {r.text[:120]})')


def _split(x, lines):
    """Cut one clip into len(lines) clips at the longest silences (the pauses between lines)."""
    n = len(lines)
    if n == 1: return [x]
    f = int(0.02 * SR); e = np.sqrt(np.mean(x[:len(x) // f * f].reshape(-1, f) ** 2, axis=1))
    quiet = e < max(1e-4, 0.06 * np.percentile(e, 95))
    runs, i = [], 0
    while i < len(quiet):
        if quiet[i]:
            j = i
            while j < len(quiet) and quiet[j]: j += 1
            if i > 0 and j < len(quiet): runs.append((j - i, (i + j) // 2))
            i = j
        else: i += 1
    if len(runs) < n - 1: raise RuntimeError(f'found {len(runs)} pauses for {n} lines')
    total = len(e); cum = np.cumsum([len(l) for l in lines]) / sum(len(l) for l in lines)
    cuts, last = [], 0
    for k in range(n - 1):   # each cut: a long pause near where this line should end (by its share of the text)
        want = cum[k] * total
        cand = [(ln / (1 + abs(c - want) / (0.06 * total)), c) for ln, c in runs if c > last + 0.3 * total / n and ln >= 6]
        if not cand: raise RuntimeError('no pause near a line end')
        last = max(cand)[1]; cuts.append(last)
    pts = [0] + [c * f for c in cuts] + [len(x)]
    clips = [x[a:b] for a, b in zip(pts, pts[1:])]
    rate = [len(c) / max(1, len(l)) for c, l in zip(clips, lines)]; med = float(np.median(rate))
    if any(r < 0.55 * med or r > 1.8 * med for r in rate): raise RuntimeError('pauses do not match the lines')
    return clips


def _gemini_clips(lines, name, style, tempo, out_dir, log, cache_dir=None):
    import time, hashlib
    clips, chunk = [], 8 if style == 'long' else 9
    for k in range(0, len(lines), chunk):
        part = lines[k:k + chunk]
        cp = cache_dir and os.path.join(cache_dir, hashlib.sha1(('|'.join(part) + name + style).encode()).hexdigest()[:12] + '.wav')
        if cp and os.path.exists(cp):   # made on an earlier run: no request needed
            with wave.open(cp) as w: x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
            clips += _split(x, part); log(f'  gemini voice: lines {k + 1}-{k + len(part)} from the saved copy'); continue
        for attempt in range(2):
            x = _gem_chunk(part, name, style, log)
            sec_per_char = len(x) / SR / max(1, sum(len(l) for l in part))
            if sec_per_char > 0.16: log('  gemini voice: too long (read extra words?), retrying'); continue   # guards against it reading the instruction aloud
            try:
                clips += _split(x, part)
                if cp: os.makedirs(cache_dir, exist_ok=True); write_wav(cp, x)
                break
            except RuntimeError as e: log(f'  gemini voice: {e}, retrying')
        else: raise RuntimeError('gemini voice: could not split the lines')
        log(f'  gemini voice: lines {k + 1}-{k + len(part)} ok'); time.sleep(8)
    if abs(tempo - 1) > 0.01:
        out = []
        for i, c in enumerate(clips):
            pin, pout = os.path.join(out_dir, f'g{i:02d}.wav'), os.path.join(out_dir, f'g{i:02d}t.wav')
            write_wav(pin, c); subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', pin, '-filter:a', f'atempo={tempo}', pout], check=True)
            with wave.open(pout) as w: out.append(np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768)
        clips = out
    return clips


def make(lines, voice, rate, out_dir, offline=False, log=print, speed=1.0, style='short', fallback='hi-IN-SwaraNeural', cache_dir=None):
    """returns (wav_path, [(start, end)], duration)"""
    os.makedirs(out_dir, exist_ok=True)
    pre = None
    if voice.startswith('gemini:') and not offline:
        try:
            pre = _gemini_clips(lines, voice.split(':', 1)[1], style, speed, out_dir, log, cache_dir); log(f'  voice: Google {voice[7:]}')
        except Exception as e:
            if not fallback: raise
            log(f'  gemini voice failed ({str(e)[:150]}), using {fallback}'); voice = fallback
        if os.environ.get('GITHUB_OUTPUT'):
            with open(os.environ['GITHUB_OUTPUT'], 'a') as f: f.write(f"voice_used={'gemini' if pre else voice}\n")
    LEAD, GAP, TAIL = PACE.get(style, PACE['long'])
    parts, times, t = [np.zeros(int(LEAD * SR), np.float32)], [], LEAD
    for i, text in enumerate(lines):
        if pre is not None:
            clip = pre[i]
        elif offline:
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
