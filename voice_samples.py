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
STYLE = ('Read this in Hindi like a warm, deep-voiced Indian kathavachak telling a sacred story to devotees: calm, unhurried, '
         'with feeling and reverence, small pauses after commas, a little awe at the end: ')
for voice in ['Charon', 'Orus', 'Iapetus', 'Sadachbia', 'Sulafat', 'Kore']:
    for m in [x for x in ('gemini-3.8-flash-tts', 'gemini-2.5-pro-preview-tts') if x in models]:
        try:
            r = requests.post(f'https://generativelanguage.googleapis.com/v1beta/models/{m}:generateContent?key={key}', timeout=180, json={
                'contents': [{'parts': [{'text': STYLE + TEXT}]}],
                'generationConfig': {'responseModalities': ['AUDIO'], 'speechConfig': {'voiceConfig': {'prebuiltVoiceConfig': {'voiceName': voice}}}}})
            r.raise_for_status()
            pcm = base64.b64decode(r.json()['candidates'][0]['content']['parts'][0]['inlineData']['data'])
            with wave.open('/tmp/g.wav', 'wb') as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(pcm)
            mp3('/tmp/g.wav', f'gemini-{voice}'); print('model', m); break
        except Exception as e: print('gemini', voice, m, str(e)[:200], r.text[:200] if 'r' in dir() else '')
