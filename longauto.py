"""2-3 minute 16:9 YouTube videos, written, painted, voiced and uploaded with full SEO.

    python longauto.py write [--topic "..."]   # writes longform/auto/<id>.json (script + SEO)
    python longauto.py paint  [--max 10]       # paints up to N missing 16:9 pictures (free Cloudflare allowance)
    python longauto.py make   [--dry-run]      # when all pictures exist: render, then upload with SEO

State: longform/auto/<id>.json (script), longform/auto/<id>/NN.jpg (pictures), longform_posted.json (done).
"""
import os, re, sys, json, glob, argparse, shutil, subprocess, datetime, io, time

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
AUTO = f'{ROOT}/longform/auto'
CHANNEL = 'https://www.youtube.com/@TheHiddenLesson-w3c'

PROMPT = """You write 2-3 minute Hindi YouTube videos (16:9, cute Pixar-style 3D animated scenes, lively engaging storyteller voice) for the channel "The Hidden Lesson": stories from Hindu scriptures, each with a hidden lesson.
TOPIC: {topic}
{extra}
Output ONLY one JSON object with exactly these keys:
- id: short english slug.
- segments: a list in video order. Each item is either {{"img": k, "lines": [...]}} (picture k shown while these lines are spoken) or {{"chapter": "3-6 word Hindi chapter title"}}.
  Shape: first an intro item (img 0, 2 lines: line 1 = the most shocking moment of the story as a statement, max 12 words, so viewers stay; line 2 = 'आज जानिए ...' promising what they will learn);
  then 4 chapters, each = one chapter item followed by 2-3 img items of 2-3 lines; then a last img item with 3 lines: the lesson in plain words, one question to the viewer, and 'ऐसी ही अनकही कथाओं के लिए चैनल को सब्सक्राइब कीजिए' plus a fitting jaikara.
  Use exactly 12 pictures, k = 0..11, each picture exactly once, in order. 360-420 Hindi words in total. Each line max 14 words.
  Natural spoken Hindi of a storyteller talking to a friend, Devanagari, respectful, no gore. Facts only from scripture or clearly marked popular tradition ("लोक कथा कहती है"). No invented quotes.
- prompts: exactly 12 English picture prompts (index = k), each a WIDE 16:9 cute Pixar-style 3D animated film scene with action or strong emotion, the main figure large and clear, setting and light described, no text in the picture. Describe recurring characters the same way every time (e.g. "Lord Shiva, blue skin, matted hair, crescent moon, tiger skin").
- sources: list of scripture references you are sure of.
- comment_hi: one Hindi question (max 15 words) asking the viewer's opinion, pinned as the first comment.
- thumb: 2 or 3 short Hindi phrases for the thumbnail, max 6 words in total, the last one the punch (e.g. ["चाँद मरने वाला था", "महादेव ने बचाया"]).
- seo: {{
   "title_hi": "Hindi title max 70 characters: a curiosity question or bold claim + ' | ' + the most-searched Hinglish name of the story, e.g. 'महादेव ने चाँद को सिर पर क्यों रखा? | Shiv Ji Ki Katha'",
   "title_en": "the same in English, max 70 characters",
   "keywords": 16-20 phrases viewers type, lowercase, most-searched first: 9-11 Hinglish (roman Hindi, e.g. 'shiv ji ki katha', 'chandrama shiv ke sir par kyu'), 4-5 English, 3-4 Hindi Devanagari,
   "intro_hi": "2 Hindi sentences for the top of the description, with the main names and the word कथा/कहानी",
   "intro_hinglish": "the same 2 sentences in natural Hinglish (roman Hindi), not a keyword list",
   "summary_hi": "a 90-130 word Hindi summary of the whole story and its lesson",
   "hashtags": ["3 hashtags: the story in English, the deity in Hindi, #HinduMythology or #SanatanDharma"]
  }}"""

TOPICS = [
    'महादेव ने चंद्रमा को सिर पर क्यों धारण किया - दक्ष का श्राप, 27 नक्षत्र, सोमनाथ (Shiva Purana) - full story of the channel\'s most-watched Short',
    'दानवीर कर्ण की पूरी कहानी - कुंती, कवच-कुंडल का दान, परशुराम का श्राप, अंतिम युद्ध (Mahabharata)',
    'सावित्री और सत्यवान - यमराज से पति के प्राण वापस लाने की पूरी कथा (Mahabharata Vana Parva)',
    'नचिकेता और यमराज - तीन वरदान और मृत्यु का रहस्य (Katha Upanishad)',
    'मार्कंडेय ऋषि - 16 साल की आयु और महामृत्युंजय, जब महादेव ने यमराज को रोका (Markandeya Purana / Shiva Purana)',
    'भगवान दत्तात्रेय के 24 गुरु - प्रकृति से मिली 24 सीख (Bhagavata Purana 11.7-9)',
    'समुद्र मंथन की पूरी कथा - हलाहल, नीलकंठ और अमृत (Bhagavata Purana 8)',
    'गजेंद्र मोक्ष - जब हाथी की पुकार पर विष्णु दौड़े आए (Bhagavata Purana 8.2-4)',
    'ध्रुव की कथा - पाँच साल का बालक और अटल तारा (Bhagavata Purana 4.8-9)',
    'प्रह्लाद और नरसिंह अवतार - खंभे से प्रकट हुए भगवान (Bhagavata Purana 7)',
    'हनुमान जी ने अपनी शक्तियाँ क्यों भूलीं - ऋषियों का श्राप और जामवंत (Valmiki Ramayana Kishkindha Kanda)',
    'गंगा धरती पर कैसे आईं - भगीरथ की तपस्या और शिव की जटाएँ (Valmiki Ramayana Bala Kanda)',
]


PROMPT_BHAKT = """You write an 8-10 minute Hindi YouTube video (16:9, cute Pixar-style 3D animated scenes, warm lively storyteller voice) for the channel "The Hidden Lesson":
a heart-touching BHAKT KATHA - a simple, poor or innocent devotee and God who comes in disguise or answers the devotee's love. Funny moments, emotional moments, a tearful happy ending.
TOPIC: {topic}
Output ONLY one JSON object with exactly these keys:
- id: short english slug.
- segments: a list in video order. Each item is either {{"img": k, "lines": [...]}} (picture k shown while these lines are spoken) or {{"chapter": "3-6 word Hindi chapter title"}}.
  Shape: first an intro item (img 0, 3 lines: the most surprising moment of the story as a statement, max 12 words; one line that makes viewers curious; 'आज की ये कथा आपकी आँखें नम कर देगी ...' style promise);
  then 6 chapters, each = one chapter item followed by 7-8 img items of 2-3 lines; the story told scene by scene with short dialogues inside the narration ("अढ़ैया बोला, 'प्रभु, ...'"),
  a villain or mocking character where it fits (proud seth, angry pujari), a clear twist when the devotee or others realise it was God;
  then a last img item with 3 lines: the lesson in plain words, one question to the viewer ('कमेंट में लिखिए जय श्री कृष्ण' style), and 'ऐसी ही भक्ति कथाओं के लिए चैनल को सब्सक्राइब कीजिए' plus a fitting jaikara.
  Use exactly 48 pictures, k = 0..47, each picture exactly once, in order. 1250-1600 Hindi words in total. Each line max 14 words.
  Natural spoken Hindi of a storyteller talking to a friend, Devanagari, respectful, simple words, no gore. It is a लोक कथा / भक्तमाल कथा: say so once ("भक्तमाल की कथा कहती है" or "लोक कथा है").
- prompts: exactly 48 English picture prompts (index = k), each a WIDE 16:9 cute Pixar-style 3D animated film scene: who is in it, what they do, their expression, the setting and light, the main figure large and clear, no text. Describe recurring characters the same way every time (e.g. "little Krishna, 6-year-old boy, blue skin, peacock feather crown, yellow dhoti"; "Adhaiya, chubby bald young devotee, tilak, saffron dhoti").
- sources: list of where this katha is told (e.g. "Bhaktamal (Nabha Das)", "popular folk tradition").
- comment_hi: one Hindi question (max 15 words) asking the viewer's opinion, pinned as the first comment.
- thumb: 2 or 3 short Hindi phrases for the thumbnail, max 6 words in total, the last one the punch (e.g. ["3 बेर के बदले", "भगवान ने लगाई झाड़ू!"]).
- seo: {{
   "title_hi": "Hindi title max 80 characters: the shocking thing God did + '! | ' + devotee and God, e.g. '3 बेर के बदले तीनों लोकों के नाथ ने लगाई झाड़ू! | भक्त अढ़ैया और श्रीकृष्ण'",
   "title_en": "the same in English, max 70 characters",
   "keywords": 16-20 phrases viewers type, lowercase, most-searched first: 9-11 Hinglish (e.g. 'bhakt aur bhagwan ki kahani', 'krishna bhakt katha', '3d animation bhakti story'), 4-5 English, 3-4 Hindi Devanagari,
   "intro_hi": "2 Hindi sentences for the top of the description, with the main names and the word कथा/कहानी",
   "intro_hinglish": "the same 2 sentences in natural Hinglish (roman Hindi), not a keyword list",
   "summary_hi": "a 120-180 word Hindi summary of the whole story and its lesson",
   "hashtags": ["3 hashtags: the story in English, the deity in Hindi, #BhaktiStory or #3DAnimation"]
  }}"""

TOPICS_BHAKT = [
    'भक्त अढ़ैया और ठाकुर जी - ढाई रोटी खाने वाला भोला भक्त, जिसके लिए भगवान स्वयं भोजन करने आए (भक्तमाल / लोक कथा)',
    'करमा बाई की खिचड़ी - जगन्नाथ जी रोज़ सुबह बिना नहाए खिचड़ी खाने आते थे (जगन्नाथ पुरी की लोक कथा)',
    'धन्ना जाट और पत्थर के ठाकुर - भोले किसान की ज़िद पर भगवान ने रोटी खाई और खेत जोते (भक्तमाल)',
    'गोपाल भैया - जंगल से डरने वाले बालक के लिए श्रीकृष्ण भाई बनकर आए (लोक कथा)',
    'नामदेव और विट्ठल - कुत्ता रोटी ले भागा तो नामदेव घी लेकर पीछे दौड़े (भक्तमाल)',
    'नरसी मेहता का मायरा - गरीब भक्त की बेटी के भात में स्वयं श्रीकृष्ण सेठ बनकर आए (लोक कथा)',
    'सालबेग और जगन्नाथ - जब रथ यात्रा रुककर एक मुस्लिम भक्त का इंतज़ार करने लगी (पुरी की परंपरा)',
    'संत रैदास और कठौती में गंगा - मन चंगा तो कठौती में गंगा (भक्तमाल)',
    'सुदामा और श्रीकृष्ण - मुट्ठी भर चावल और द्वारका का स्वागत (भागवत पुराण 10.80-81)',
    'बूढ़ी माई और महादेव - गरीब बुढ़िया के घर भोलेनाथ मेहमान बनकर आए (लोक कथा)',
]

KINDS = {   # scripture: 2-3 min every 2 days; bhakt: 8-10 min devotee story once a week, its 48 scenes made over several days
    'scripture': dict(auto='longform/auto', posted='longform_posted.json', n=12, words=(300, 480), chapters=(3, 5), due_h=44, max_scenes=12, prefix='auto'),
    'bhakt': dict(auto='longform/bhakt', posted='longform_bhakt_posted.json', n=48, words=(1150, 1750), chapters=(5, 8), due_h=160, max_scenes=28, prefix='bhakt'),
}
KIND, N = 'scripture', 12


def set_kind(k):
    global KIND, N, AUTO
    KIND = k; N = KINDS[k]['n']; AUTO = f"{ROOT}/{KINDS[k]['auto']}"


def _llm(prompt):
    import writer
    for model in ('gemini-3.6-flash', 'gemini-3.6-flash', 'gemini-2.5-flash'):
        try:
            out = writer._json(writer._gemini(prompt, model) or '')
            if out: return out
        except Exception as e:
            print(f'   writer {model}: {str(e)[:150]}'); time.sleep(20)


def _valid(s):
    try:
        imgs = [x['img'] for x in s['segments'] if 'img' in x]
        chs = [x for x in s['segments'] if 'chapter' in x]
        lines = [l for x in s['segments'] if 'img' in x for l in x['lines']]
        words = sum(len(l.split()) for l in lines)
        lo, hi = KINDS[KIND]['chapters']; wlo, whi = KINDS[KIND]['words']
        assert imgs == list(range(N)) and len(s['prompts']) == N and lo <= len(chs) <= hi, f'imgs {len(imgs)}, chapters {len(chs)}'
        assert wlo <= words <= whi, f'{words} words'
        assert all(re.search(r'[ऀ-ॿ]', l) and len(l.split()) <= 18 for l in lines), 'line too long or not Hindi'
        sd = s['seo']
        assert len(sd['keywords']) >= 12 and sd['title_hi'] and sd['summary_hi'] and sd['intro_hinglish'].isascii() and len(sd['hashtags']) >= 3, 'seo'
        assert s['thumb'] and s['comment_hi'] and s['sources']
        return ''
    except Exception as e:
        return str(e)[:120] or 'bad'


def _done():
    p = f"{ROOT}/{KINDS[KIND]['posted']}"
    return json.load(open(p)) if os.path.exists(p) else []


def pending():
    done = {r['id'] for r in _done()}
    for p in sorted(glob.glob(f'{AUTO}/*.json')):
        s = json.load(open(p, encoding='utf-8'))
        if s['id'] not in done: return p, s
    return None, None


def write(topic=None):
    p, s = pending()
    if p and not topic:
        print(f'already pending: {s["id"]}'); return p
    used = {json.load(open(f, encoding='utf-8')).get('topic') for f in glob.glob(f'{AUTO}/*.json')}
    tf = f'{ROOT}/longform/trend_topics.json'   # trends.py adds today's best long-video topic here (newest first)
    trend = [t['topic'] for t in sorted(json.load(open(tf, encoding='utf-8')) if os.path.exists(tf) else [], key=lambda t: t.get('date', ''), reverse=True)]
    if KIND == 'bhakt': trend = []
    topic = topic or next((t for t in trend + (TOPICS_BHAKT if KIND == 'bhakt' else TOPICS) if t not in used), None)
    if not topic: print('no topic left: add more to TOPICS'); return None
    # if the channel already has a Short on this topic, give its lines as a starting point
    extra = ''
    for f in glob.glob(f'{ROOT}/auto_stories/*.json'):
        st = json.load(open(f, encoding='utf-8'))
        key = re.findall(r'[ऀ-ॿ]{3,}', topic)[:2]
        if key and all(k in ' '.join(st.get('lines_hi', [])) for k in key):
            extra = 'The channel\'s Short on this (expand it, keep its facts): ' + ' '.join(st['lines_hi']); break
    for attempt in range(4):
        s = _llm((PROMPT_BHAKT.format(topic=topic) if KIND == 'bhakt' else PROMPT.format(topic=topic, extra=extra)))
        why = _valid(s) if s else 'no JSON'
        if not why: break
        print(f'   script attempt {attempt + 1} rejected: {why}')
    else:
        raise SystemExit('could not write a valid script')
    n = len(glob.glob(f'{AUTO}/*.json')) + 1
    s['id'] = f"{KINDS[KIND]['prefix']}-{n:02d}-" + re.sub(r'[^a-z0-9]+', '-', s['id'].lower()).strip('-')[:40]
    s['topic'] = topic; s['written'] = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='minutes')
    os.makedirs(AUTO, exist_ok=True)
    p = f"{AUTO}/{s['id']}.json"; json.dump(s, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f"script: {s['seo']['title_hi']} ({sum(len(l.split()) for x in s['segments'] if 'img' in x for l in x['lines'])} words)")
    return p


def paint(max_n=10):
    import images
    from PIL import Image
    p, s = pending()
    if not s: print('nothing to paint'); return True
    cfg = json.load(open(f'{ROOT}/config.json', encoding='utf-8'))
    d = f"{AUTO}/{s['id']}"; os.makedirs(d, exist_ok=True)
    style = cfg.get(f"style_prompt_{cfg.get('look')}", cfg['style_prompt']) + ', wide cinematic 16:9 landscape composition'   # fallback painter (Cloudflare)
    made = 0
    for i, pr in enumerate(s['prompts']):
        out = f'{d}/{i:02d}.jpg'
        if os.path.exists(out): continue
        if made >= max_n: break
        full = f'{images._with_looks(pr)}. {style}'
        model = '@cf/black-forest-labs/flux-2-klein-9b' if i == 0 else images.CF_MODEL   # the cover and thumbnail get the better model
        for attempt in range(4):
            try:
                im = Image.open(io.BytesIO(images._cloudflare(full, 7000 + i + attempt * 1000, 1344, 768, model))).convert('RGB')
                im.resize((1920, 1080), Image.LANCZOS).save(out, quality=94); made += 1; print(f'  picture {i + 1}/{N} ok'); break
            except Exception as e:
                print(f'  picture {i + 1}: {str(e)[:150]}')
                if '429' in str(e) or '3036' in str(e) or 'neurons' in str(e).lower():
                    print('free allowance used up: the rest come next time'); return False
                model = images.CF_MODEL; time.sleep(3)
    left = sum(not os.path.exists(f'{d}/{i:02d}.jpg') for i in range(N))
    print(f'{N - left}/{N} pictures ready'); return left == 0


def srt(lines, times, path):
    def t(x):
        ms = int(round(x * 1000)); return f'{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}'
    with open(path, 'w', encoding='utf-8') as f:
        for i, (l, (a, b)) in enumerate(zip(lines, times)): f.write(f'{i + 1}\n{t(a)} --> {t(b)}\n{l}\n\n')
    return path


def metadata(s, cfg, chapters_txt, playlist=None):
    sd = s['seo']
    title = sd['title_hi'][:100]
    tags_h = ' '.join('#' + re.sub(r'[^\w\u0900-\u097F]', '', h.lstrip('#')) for h in sd['hashtags'][:3])
    more = f"▶️ हर दिन 2 नई कथाएँ (Shorts): {CHANNEL}/shorts" + (f"\n▶️ पूरी प्लेलिस्ट: https://www.youtube.com/playlist?list={playlist}" if playlist else '')
    desc = (f"{sd['intro_hi']}\n{sd['intro_hinglish']}\n\n{sd['summary_hi']}\n\n⏱️ अध्याय / Chapters\n{chapters_txt}\n\n"
            f"💬 {s['comment_hi']}\n\n📜 स्रोत / Sources: {' · '.join(s['sources'])}\n\n{more}\n\n{cfg.get('description_footer_hi', '')}\n\n"
            f"🔎 {', '.join(sd['keywords'][:10])}\n\n{tags_h}")
    tags, n = [], 0
    for t in sd['keywords'] + ['hindu mythology in hindi', 'pauranik katha', 'hindi kahani', 'the hidden lesson']:
        t = str(t).strip()
        if t and t.lower() not in (x.lower() for x in tags) and n + len(t) + 3 <= 480: tags.append(t); n += len(t) + 3
    loc = {'en': {'title': sd['title_en'][:100],
                  'description': f"{sd['title_en']}. {sd['intro_hinglish']}\n\nChapters\n{chapters_txt}\n\nSources: {' · '.join(s['sources'])}\n\n"
                                 f"{cfg.get('description_footer_en', '')}\n\n{tags_h}"[:4900]}}
    return title, desc[:4900], tags, loc


def plan3d(out=None):
    """Cinematic 3D: script (if none pending), cast plan, character designs; prints the scenes still to paint/animate."""
    import cast, scene
    p, s = pending()
    if not s:
        p = write(); s = json.load(open(p, encoding='utf-8')) if p else None
    if not s: return []
    d = f"{AUTO}/{s['id']}"; os.makedirs(d, exist_ok=True)
    if not s.get('motion'):
        per = {x['img']: ' '.join(x['lines']) for x in s['segments'] if 'img' in x}
        proxy = {'id': s['id'], 'prompts': s['prompts'], 'lines_hi': [per.get(k, '') for k in range(N)], 'shots': list(range(N))}
        cast.plan(proxy)
        s['cast'], s['scene_cast'], s['motion'] = proxy['cast'], proxy['scene_cast'], proxy['motion']
        for f in glob.glob(f'{d}/*.jpg') + glob.glob(f'{d}/*.mp4'): os.remove(f)   # older flat pictures: repaint in 3D
        json.dump(s, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    look = json.load(open(f'{ROOT}/config.json', encoding='utf-8')).get('look')
    if s.get('look') != look:   # the channel look changed: repaint every scene in the new look
        for f in glob.glob(f'{d}/*.jpg') + glob.glob(f'{d}/*.mp4'): os.remove(f)
        s['look'] = look; json.dump(s, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    scene.design(s)
    todo = [{'id': s['id'], 'k': k} for k in range(N) if not (os.path.exists(f'{d}/{k:02d}.jpg') and os.path.exists(f'{d}/{k:02d}.mp4'))]
    print(f"{s['id']}: {N - len(todo)}/{N} scenes animated")
    todo = todo[:KINDS[KIND]['max_scenes']]   # the free GPUs: a long story's scenes are made over several days
    if out:
        with open(out, 'a') as f: f.write(f'todo={json.dumps(todo)}\n')
    return todo


def make(dry_run=True):
    import longform, voice, audio, render, youtube
    p, s = pending()
    if not s: print('nothing to make'); return
    d = f"{AUTO}/{s['id']}"
    if any(not os.path.exists(f'{d}/{i:02d}.jpg') for i in range(N)): print('pictures not ready yet'); return
    cfg = json.load(open(f'{ROOT}/config.json', encoding='utf-8'))
    work = f"{ROOT}/out/{s['id']}"; shutil.rmtree(work, ignore_errors=True); os.makedirs(work)
    dash = lambda t: re.sub(r'\s*[-\u2010-\u2015]+\s*', ' ', t)   # the Devanagari font has no dash glyphs
    s['thumb'] = [dash(t) for t in s['thumb']]
    s['segments'] = [dict(x, chapter=dash(x['chapter'])) if 'chapter' in x else x for x in s['segments']]
    lf = {'segments': [({'img': f'{d}/{x["img"]:02d}.jpg', 'lines': x['lines']} if 'img' in x else x) for x in s['segments']]}
    lines, shots, slides, chapters = longform.expand(lf, work)
    render.CLIPS = {i: src[:-4] + '.mp4' for src, i in longform.expand.cache.items() if os.path.exists(src[:-4] + '.mp4')}
    print(f'{len(render.CLIPS)} animated scenes')
    vpath, times, dur = voice.make(lines, cfg.get('long_voice', cfg['voice_hi']), cfg.get('voice_rate', '+0%'), f'{work}/voice', log=print, speed=cfg.get('long_voice_speed', 1.0), style='long', fallback=None, cache_dir=f'{d}/voice')   # long videos wait for the chosen voice
    cuts = [times[i][0] - 0.1 for i in range(1, len(shots)) if shots[i] != shots[i - 1]]
    mix = audio.mix(vpath, dur, cuts, [times[i][0] for i, _ in chapters], f'{work}/mix.wav')
    render.W, render.H, render.CAP_Y = 1920, 1080, 960
    render.TOP_CAPS = False; render.FRAME = False; render.PART = None; render.COVER_TITLE = False
    video = f"{work}/{s['id']}.mp4"
    render.render(slides, shots, times, dur, lines, 'hi', ROOT, mix, video, cfg.get('handle', ''), print, '')
    print(f'video ready: {dur / 60:.2f} min')
    chap = '\n'.join(['0:00 शुरुआत'] + [f'{longform.ts(times[i][0])} {t}' for i, t in chapters])
    pl = youtube.pick_playlist(' '.join([s['seo']['title_hi'], s['seo']['title_en'], s['topic']]), cfg.get('youtube_playlists') or [])
    title, desc, tags, loc = metadata(s, cfg, chap, pl['id'] if pl else None)
    thumb = longform.thumbnail(f'{d}/00.jpg', s['thumb'], f'{work}/thumb.jpg')
    sub = srt(lines, times, f'{work}/captions_hi.srt')
    os.makedirs(f'{ROOT}/previews', exist_ok=True)
    pv = f"{ROOT}/previews/{s['id']}"
    shutil.copy(thumb, pv + '-thumb.jpg'); shutil.copy(sub, pv + '.srt')
    open(pv + '-seo.txt', 'w', encoding='utf-8').write(f"TITLE: {title}\n\nEN TITLE: {loc['en']['title']}\n\nTAGS: {', '.join(tags)}\n\nDESCRIPTION:\n{desc}\n")
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', video, '-vf', f'fps=12/{dur:.0f},scale=384:-1,tile=4x3', '-frames:v', '1', pv + '.jpg'], check=False)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', video, '-vf', 'scale=854:-2', '-c:v', 'libx264', '-crf', '30', '-preset', 'veryfast', '-c:a', 'aac', '-b:a', '64k', pv + '-small.mp4'], check=False)
    if dry_run: print('dry run: previews saved, not uploading'); return
    vid = youtube.upload(video, title, desc, tags, cfg.get('youtube_privacy', 'public'), cfg.get('youtube_category', '27'), cfg.get('ai_disclosure', True), print, loc)
    rec = {'id': s['id'], 'youtube': vid, 'minutes': round(dur / 60, 2), 'date': datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='minutes')}
    for name, fn in (('thumbnail', lambda: youtube.set_thumbnail(vid, thumb)),
                     ('playlist', lambda: pl and youtube.add_to_playlist(vid, pl['id'])),
                     ('captions', lambda: youtube.add_captions(vid, sub, 'hi', 'हिन्दी')),
                     ('comment', lambda: youtube.add_comment(vid, s['comment_hi']))):
        try: fn(); rec[name] = True; print(f'{name}: done')
        except Exception as e: rec[name] = False; print(f'{name}: not done ({str(e)[:150]})')
    allp = _done(); allp.append(rec); json.dump(allp, open(f"{ROOT}/{KINDS[KIND]['posted']}", 'w'), indent=1)
    print(f'long video: https://youtube.com/watch?v={vid}')


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('step', choices=['write', 'paint', 'make', 'all', 'auto', 'plan3d', 'due'])
    ap.add_argument('--topic'); ap.add_argument('--kind', default='scripture', choices=list(KINDS)); ap.add_argument('--max', type=int, default=10); ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    set_kind(a.kind)
    if a.step == 'plan3d': plan3d(os.environ.get('GITHUB_OUTPUT')); sys.exit()
    if a.step == 'due':   # is a new long video due (the last one is 2 days old)?
        last = max((r.get('date', '') for r in _done()), default='')
        age = (datetime.datetime.now(datetime.timezone.utc) - datetime.datetime.fromisoformat(last)).total_seconds() / 3600 if last else 999
        p, st = pending(); wait = False
        if st:   # give the free GPUs up to 4 days to animate every scene before falling back to still pictures
            d = f"{AUTO}/{st['id']}"; miss = sum(not os.path.exists(f'{d}/{k:02d}.mp4') for k in range(N))
            made = datetime.datetime.fromisoformat(st.get('written', '2000-01-01T00:00+00:00'))
            wait = miss > 0 and (datetime.datetime.now(datetime.timezone.utc) - made).days < 4
            print(f'{st["id"]}: {N - miss}/{N} scenes animated')
        print(f'last {KIND} video {age:.0f} h ago'); sys.exit(0 if age >= KINDS[KIND]['due_h'] and not wait else 1)
    if a.step == 'auto':   # daily: keep one script painted ahead; upload when the last long video is 2 days old
        write(a.topic); ready = paint(a.max)
        last = max((r.get('date', '') for r in _done()), default='')
        age = (datetime.datetime.now(datetime.timezone.utc) - datetime.datetime.fromisoformat(last)).total_seconds() / 3600 if last else 999
        print(f'last long video {age:.0f} h ago')
        if ready and age >= KINDS[KIND]['due_h']: make(a.dry_run)
        sys.exit()
    if a.step in ('write', 'all'): write(a.topic)
    if a.step in ('paint', 'all'): ready = paint(a.max)
    if a.step == 'make' or (a.step == 'all' and ready): make(a.dry_run)
