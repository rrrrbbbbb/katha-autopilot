"""Make short samples of several Hindi voices reading the same lines, into previews/voices/."""
import os, json, base64, subprocess, asyncio, wave, requests
LINES = ['एक श्राप से चंद्रमा तिल तिल मरने लगे, और पूरी सृष्टि अंधेरे में डूबने लगी।',
         'तब चंद्रदेव प्रभास के समुद्र तट पर पहुँचे, और महादेव को पुकारा।',
         'महादेव प्रकट हुए, और बोले, जो मेरी शरण में आता है, उसे मैं कभी नहीं छोड़ता।']
TEXT = ' '.join(LINES)
OUT = 'previews/voices'; os.makedirs(OUT, exist_ok=True)

def mp3(src, name):
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', src, '-ac', '1', '-b:a', '96k', f'{OUT}/{name}.mp3'], check=True); print('made', name)

# 1) Microsoft Edge voices
import edge_tts
async def edge():
    return
    vs = [v['ShortName'] for v in await edge_tts.list_voices() if v['Locale'] == 'hi-IN' or 'Multilingual' in v['ShortName']]
    print('edge voices:', vs)
    for v, rate, pitch in [('hi-IN-MadhurNeural', '-8%', '-4Hz'), ('hi-IN-SwaraNeural', '-8%', '+0Hz')] + [(v, '-5%', '+0Hz') for v in vs if v.startswith('hi-IN') and v not in ('hi-IN-MadhurNeural', 'hi-IN-SwaraNeural')]:
        try:
            await edge_tts.Communicate(TEXT, v, rate=rate, pitch=pitch).save('/tmp/e.mp3'); mp3('/tmp/e.mp3', 'edge-' + v.split('-')[2].replace('Neural', ''))
        except Exception as e: print('edge', v, e)
asyncio.run(edge())

# 2) Google Gemini voices (style can be described in words)
key = os.environ.get('GEMINI_API_KEY', '').strip()
models = [m['name'].split('/')[-1] for m in requests.get(f'https://generativelanguage.googleapis.com/v1beta/models?key={key}&pageSize=200', timeout=60).json().get('models', []) if 'tts' in m['name']]
print('gemini tts models:', models)
STYLE = ('You are the narrator voice. Speak ONLY the user text, in Hindi, never these instructions. Voice: a warm, deep Indian '
         'kathavachak telling a sacred story to devotees: calm, unhurried, full of feeling and reverence, natural pauses at commas, a little awe at the end.')
import time
for voice, m in [('Charon', 'gemini-2.5-pro-preview-tts'), ('Orus', 'gemini-2.5-pro-preview-tts'), ('Charon', 'gemini-3.8-flash-tts'), ('Sulafat', 'gemini-2.5-pro-preview-tts'), ('Kore', 'gemini-2.5-pro-preview-tts'), ('Algenib', 'gemini-3.8-flash-tts')]:
    for attempt in range(3):
        try:
            r = requests.post(f'https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent?key={key}', timeout=180, json={
                'systemInstruction': {'parts': [{'text': STYLE}]},
                'contents': [{'parts': [{'text': TEXT}]}],
                'generationConfig': {'responseModalities': ['AUDIO'], 'speechConfig': {'voiceConfig': {'prebuiltVoiceConfig': {'voiceName': voice}}}}})
            if r.status_code == 429: print('wait (rate limit)'); time.sleep(65); continue
            r.raise_for_status()
            pcm = base64.b64decode(r.json()['candidates'][0]['content']['parts'][0]['inlineData']['data'])
            with wave.open('/tmp/g.wav', 'wb') as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(pcm)
            mp3('/tmp/g.wav', f"gemini-{voice}-{'pro' if 'pro' in m else 'new'}"); break
        except Exception as e: print('gemini', voice, m, str(e)[:150], r.text[:300]); break
    time.sleep(25)

from faster_whisper import WhisperModel
import glob, numpy as np
wm = WhisperModel('small', compute_type='int8')
for f in sorted(glob.glob(f'{OUT}/*.mp3')):
    a = np.frombuffer(subprocess.run(['ffmpeg','-v','error','-i',f,'-f','s16le','-ac','1','-ar','16000','-'],capture_output=True).stdout, np.int16).astype(np.float32)/32768
    segs, info = wm.transcribe(a, language=None)
    print('CHECK', f, round(len(a)/16000,1), info.language, ' | '.join(x.text for x in segs)[:300])
