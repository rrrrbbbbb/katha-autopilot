"""Upload one already-made reel (from the 'phone' release) to YouTube only, and note it in posted.json."""
import json, sys, youtube
story_id, video = sys.argv[1], sys.argv[2]
s = json.load(open(f'auto_stories/{story_id}.json')); cfg = json.load(open('config.json'))
title = s['title_hi'] if '#shorts' in s['title_hi'].lower() else s['title_hi'] + ' #Shorts'
tags = s.get('tags_hi', '') + ' ' + s.get('tags_en', '')
desc = f"{s['title_hi']}\n\n{cfg.get('description_footer_hi', '')}\n\n{tags}"
vid = youtube.upload(video, title, desc, sorted({t.lstrip('#') for t in tags.split()}), cfg.get('youtube_privacy', 'public'),
                     cfg.get('youtube_category', '27'), cfg.get('ai_disclosure', True))
print('uploaded', vid)
st = json.load(open('posted.json')); posted = st if isinstance(st, list) else st['posted']
for p in reversed(posted):
    if p['id'] == story_id: p['youtube'] = vid; p.pop('youtube_skipped', None); break
json.dump(st, open('posted.json', 'w'), ensure_ascii=False, indent=2)
