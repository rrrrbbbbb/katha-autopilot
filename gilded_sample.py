"""Sample (posts nothing): story 035 in the code-drawn 'Gilded' look, with the real voice and music."""
import json, os, sys
ROOT = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, ROOT)
import voice, audio
from pichwai import engine, story_moon

cfg = json.load(open(f'{ROOT}/config.json', encoding='utf-8'))
s = json.load(open(f'{ROOT}/auto_stories/035-auto-why-shiva-wears-the-moon-on-his-head.json', encoding='utf-8'))
work = '/tmp/gilded'; os.makedirs(work, exist_ok=True)
lines = s['lines_hi']
vpath, times, dur = voice.make(lines, cfg['voice_hi'], cfg.get('voice_rate', '+0%'), f'{work}/voice', speed=cfg.get('voice_speed_hi', 1.0))
dur = max(dur, times[-1][1] + 3.2)   # room for the final reveal
mix = audio.mix(vpath, dur, [t[0] - 0.1 for t in times[1:]], [times[-2][0]], f'{work}/mix.wav')
bd, actors, shots = story_moon.build(times)
os.makedirs(f'{ROOT}/previews', exist_ok=True)
out = f'{ROOT}/previews/gilded-035-moon.mp4'
engine.render(bd, actors, shots, times, dur, lines, mix, out, f'{ROOT}/NotoDeva.ttf', hook=s['title_hi'])
print('done', out, dur)
