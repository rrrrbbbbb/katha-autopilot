"""Samples of AI4Bharat Indic Parler-TTS (free, open, runs on GitHub's CPU) reading the same Hindi lines."""
import os, subprocess, time, glob
import numpy as np, soundfile as sf, torch
from parler_tts import ParlerTTSForConditionalGeneration
from transformers import AutoTokenizer
LINES = ['एक श्राप से चंद्रमा तिल तिल मरने लगे, और पूरी सृष्टि अंधेरे में डूबने लगी।',
         'तब चंद्रदेव प्रभास के समुद्र तट पर पहुँचे, और महादेव को पुकारा।',
         'महादेव प्रकट हुए, और बोले, जो मेरी शरण में आता है, उसे मैं कभी नहीं छोड़ता।']
OUT = 'previews/voices'; os.makedirs(OUT, exist_ok=True)
torch.set_num_threads(os.cpu_count())
m = ParlerTTSForConditionalGeneration.from_pretrained('ai4bharat/indic-parler-tts').eval()
tok = AutoTokenizer.from_pretrained('ai4bharat/indic-parler-tts')
dtok = AutoTokenizer.from_pretrained(m.config.text_encoder._name_or_path)
for spk, desc in [('Rohit', 'a deep, warm male voice, calm and devotional like a storyteller, slightly slow pace, expressive, very clear audio with no background noise'),
                  ('Divya', 'a warm, gentle female voice, calm and devotional like a storyteller, slightly slow pace, expressive, very clear audio with no background noise'),
                  ('Aman', 'a mature male voice, calm and devotional like a storyteller, slightly slow pace, expressive, very clear audio with no background noise')]:
    t0 = time.time(); parts = []
    for l in LINES:
        d = dtok(f'{spk} speaks in {desc}.', return_tensors='pt'); p = tok(l, return_tensors='pt')
        torch.manual_seed(1)
        with torch.no_grad():
            a = m.generate(input_ids=d.input_ids, attention_mask=d.attention_mask, prompt_input_ids=p.input_ids, prompt_attention_mask=p.attention_mask)
        parts += [a.cpu().numpy().squeeze(), np.zeros(int(m.config.sampling_rate * 0.4), np.float32)]
    sf.write('/tmp/p.wav', np.concatenate(parts), m.config.sampling_rate)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', '/tmp/p.wav', '-af', 'loudnorm=I=-16', '-ac', '1', '-b:a', '96k', f'{OUT}/parler-{spk}.mp3'], check=True)
    print(f'made parler-{spk} in {time.time() - t0:.0f}s', flush=True)

from faster_whisper import WhisperModel
wm = WhisperModel('small', compute_type='int8')
for f in sorted(glob.glob(f'{OUT}/parler-*.mp3')):
    a = np.frombuffer(subprocess.run(['ffmpeg','-v','error','-i',f,'-f','s16le','-ac','1','-ar','16000','-'],capture_output=True).stdout, np.int16).astype(np.float32)/32768
    segs, info = wm.transcribe(a, language=None)
    print('CHECK', f, round(len(a)/16000,1), info.language, ' | '.join(x.text for x in segs)[:300])
