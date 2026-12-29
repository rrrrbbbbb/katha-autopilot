"""Writes a NEW story automatically when the story bank is empty, so the autopilot never runs out.
Uses Google Gemini (free tier; secret GEMINI_API_KEY) and falls back to Pollinations' free text model.
It first takes the next unused seed from topics.json (facts checked by hand); when those run out, it picks a new
well-known story itself and must name its scripture source."""
import json, os, re, time
import requests

RULES = """
Image prompts: never use similes that name an object (like 'like an umbrella'): the image model will draw that object. Each image prompt shows ONE main divine figure (two gods in one picture get mixed up); start the prompt with that figure's name. Name every character, and say clearly who does what (who kneels, who blesses) and each one's skin colour.
You write scripts for 35-45 second vertical devotional reels about Hindu scriptures for an Indian audience.
This follows the channel's best reel (992 views): "एक 16 साल का बालक, जिसने स्वयं मृत्यु को हरा दिया।" — an unlikely hero, an impossible feat, God's miracle, a chant to comment.
Write in the style of the EXAMPLE. Output ONLY one JSON object with exactly these keys:
id, title_hi, title_en, lines_hi, lines_en, shots, prompts, tags_hi, tags_en, sources, comment_hi.
Rules:
- EXACTLY 7 lines, about 65 Hindi words in total (a 28-30 second Short: short Shorts are watched to the end and replayed), in this shape:
  line 1 = COLD OPEN: start from the most shocking moment of the story (the climax or the impossible result), as a statement, not a question, max 10 words, so a scrolling viewer stops in the first second (e.g. "यमराज का फंदा गिरा, और स्वयं महादेव प्रकट हो गए।" or "एक बूढ़ा पक्षी, जिसने अकेले रावण से युद्ध किया।"); never open calmly with background. Before choosing it, silently draft 5 hooks with DIFFERENT mechanisms (curiosity gap, high stakes, a specific number, a mistake or curse, a surprising contrast) and keep the one a stranger would most need resolved; it must be TRUE to the story (the story pays it off, no bait) and work on mute as on-screen text;
  line 2 = the stakes: a deadline, a curse, a danger or a terrible choice;
  lines 3-5 = the story, fast, rising tension, one strong picture per line, building to the miracle or twist;
  line 6 = the miracle / reveal, with the lesson in a few words inside it (never start a line with 'सीख:');
  line 7 = a devotional call that is easy to comment: a short chant or jaikara plus 'कमेंट में लिखिए ...' (e.g. "कमेंट में लिखिए 'हर हर महादेव'"); the chant must fit the story's deity or hero; if it fits naturally, let line 7 echo line 1 so the end loops back into the start for a replay (जय श्री राम, जय बजरंगबली, राधे राधे, जय श्री कृष्ण, हर हर महादेव, जय माता दी, गणपति बप्पा मोरया). No long reflective questions.
- lines_hi: natural spoken Hindi in Devanagari (not a word-for-word translation). lines_en: the same lines in simple English. Same count.
- Each line max 10 words. Spoken Hindi like a storyteller talking to a friend, not textbook Hindi. Respectful tone. No gore, no fear-mongering, no invented quotes, no claims beyond the facts given.
- If a detail is a popular tradition rather than scripture, say so ("लोक कथा कहती है" / "Popular tradition says").
- prompts: exactly 9 English image prompts, one per line. Every prompt is a DRAMATIC MOMENT with action or strong emotion (leaping, fighting, falling, crying, roaring, shock on a face, a weapon flying, a god appearing in light); never characters just standing or posing. Prompt 1 must show that same climax moment from line 1: the most dramatic, eye-catching image of the whole story, with the main hero large in frame, strong contrast and glowing light, readable on a small phone screen. Describe the characters, the action, setting and mood; no text in images; no blood.
  Describe recurring characters the same way in every prompt (e.g. "Lord Hanuman, golden-brown fur, golden crown, red dhoti").
- shots: 9 integers 0,1,2,...,8 (one picture per line).
- comment_hi: one short Hindi question (max 15 words) the channel posts as the first comment, asking the viewer's own opinion or experience about this story so people reply (not yes/no), e.g. 'आपके हिसाब से सबसे बड़ा भक्त कौन था — मार्कंडेय, सावित्री या नचिकेता?'.
- title_hi / title_en: short hook titles with one emoji, built like '16 साल के बालक ने यमराज को कैसे हराया?': a number or an unlikely hero + a mighty opponent or impossible feat. tags: 6-8 hashtags ending with #Shorts.
- sources: list of the scripture references given (or the ones you are sure of)."""


def _json(text):
    m = re.search(r'\{.*\}', text, re.S)
    return json.loads(m.group(0)) if m else None


def _gemini(prompt, model):
    key = os.environ.get('GEMINI_API_KEY', '').strip()
    if not key: return None
    url = f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}'
    r = requests.post(url, json={'contents': [{'parts': [{'text': prompt}]}],
                                 'generationConfig': {'responseMimeType': 'application/json', 'temperature': 0.8}}, timeout=180)
    r.raise_for_status()
    return r.json()['candidates'][0]['content']['parts'][0]['text']


def _pollinations(prompt):
    key = os.environ.get('POLLINATIONS_TOKEN', '').strip()
    msgs = [{'role': 'user', 'content': prompt}]
    r = requests.post('https://text.pollinations.ai/openai', json={'model': 'openai', 'messages': msgs, 'jsonMode': True}, timeout=240)
    r.raise_for_status()
    return r.json()['choices'][0]['message']['content']


def _why(s):
    if not s: return 'no JSON'
    try: return f"lines {len(s.get('lines_hi', []))}/{len(s.get('lines_en', []))}, shots {len(s.get('shots', []))}, prompts {len(s.get('prompts', []))}, longest line {max(len(l.split()) for l in s['lines_hi'] + s['lines_en'])} words"
    except Exception as e: return str(e)[:80]


def _valid(s):
    try:
        assert len(s['lines_hi']) == len(s['lines_en']) == len(s['shots']) and 7 <= len(s['lines_hi']) <= 14
        assert 8 <= len(s['prompts']) <= 14 and all(isinstance(i, int) and 0 <= i < len(s['prompts']) for i in s['shots'])
        assert all(re.search(r'[ऀ-ॿ]', l) for l in s['lines_hi'])
        assert all(len(l.split()) <= 30 for l in s['lines_hi'] + s['lines_en'])
        assert s['title_hi'] and s['title_en'] and s['tags_hi'] and s['tags_en'] and s['sources']
        return True
    except Exception:
        return False


def _today():
    from datetime import datetime, timedelta, timezone
    return (datetime.now(timezone.utc) + timedelta(hours=5, minutes=30)).date().isoformat()


def due_topic(root, today=None):
    """A festival topic dated for today (or the day before, in case a slot was missed) that is not used yet."""
    today = today or _today()
    from datetime import date, timedelta
    y = (date.fromisoformat(today) - timedelta(days=1)).isoformat()
    topics = json.load(open(f'{root}/topics.json', encoding='utf-8'))
    used = {u.get('topic') for u in json.load(open(f'{root}/topics_used.json'))} if os.path.exists(f'{root}/topics_used.json') else set()
    return next((t for t in topics if t.get('post_on') in (today, y) and t['topic'] not in used), None)


def new_story(root, used_ids, example, models=('gemini-3.6-flash', 'gemini-2.5-flash'), log=print, seed=None):
    topics = json.load(open(f'{root}/topics.json', encoding='utf-8'))
    used_topics = {u.get('topic') for u in json.load(open(f'{root}/topics_used.json'))} if os.path.exists(f'{root}/topics_used.json') else set()
    today = _today()
    seed = seed or due_topic(root, today) or next((t for t in topics if t['topic'] not in used_topics and not t.get('post_on')), None)
    if seed:
        brief = f"STORY: {seed['topic']}\nFACTS (use only these): {seed['facts']}\nSOURCE: {seed['source']}"
        if seed.get('hook_hi'):
            brief += (f"\nLINE 1 must be: {seed['hook_hi']} / {seed['hook_en']}"
                      f"\nLine 6 should carry this lesson in a few words: {seed['value_hi']} / {seed['value_en']}")
        if seed.get('part'):
            p, n = seed['part'], seed['parts']
            brief += (f"\nSERIES: this is part {p} of {n} of the series '{seed['series_hi']}' / '{seed['series_en']}'. Tell ONLY this part's facts."
                      f"\ntitle_hi must start with 'भाग {p}: ' and title_en with 'Part {p}: '.")
            if p < n:
                brief += (f"\nCLIFFHANGER: the LAST line must stop at the most exciting moment and tease part {p + 1} without telling it, e.g. "
                          f"'आगे क्या हुआ? भाग {p + 1} अगली वीडियो में… फॉलो करें ताकि छूटे नहीं' / 'What happened next? Part {p + 1} in the next video… follow so you don't miss it'."
                          f"\nThe description must also say the series name and that a new part comes every morning and evening.")
            else:
                brief += "\nThis is the FINAL part: end with the reveal and a question that makes people comment."
            if p > 1:
                brief += "\nLINE 1 must hook a brand-new viewer on its own (they may not have seen the earlier parts)."

    else:
        brief = ("STORY: choose ONE well-known story from the Ramayana, Mahabharata, Bhagavata Purana or Shiva Purana that is NOT "
                 f"one of these already told: {', '.join(sorted(used_ids))}. Use only details you are sure of and name its exact source.")
    prompt = f"{RULES}\n\nEXAMPLE:\n{json.dumps(example, ensure_ascii=False)}\n\n{brief}"
    for attempt in range(4):
        for name, fn in [*[(m, lambda p, m=m: _gemini(p, m)) for m in models], ('pollinations', _pollinations)]:
            try:
                out = fn(prompt)
                if not out: continue
                s = _json(out)
                if s and _valid(s):
                    n = len(used_ids) + 1
                    slug = re.sub(r'[^a-z0-9]+', '-', s['title_en'].lower()).strip('-')[:40] or 'katha'
                    s['id'] = f'{n:03d}-auto-{slug}'
                    if seed: s['sources'] = [seed['source']]; s['topic'] = seed['topic']
                    if seed and seed.get('part'): s['part'], s['parts'], s['series_hi'] = seed['part'], seed['parts'], seed['series_hi']
                    log(f'   new story written by {name}: {s["title_en"]}')
                    return s, seed
                log(f'   {name}: answer did not pass the checks, retrying ({_why(s)})')
            except Exception as e:
                log(f'   {name}: {str(e)[:120]}')
        time.sleep(20)
    raise RuntimeError('Could not write a new story (all writers failed). Add a story file by hand or ask Claude for a batch.')
