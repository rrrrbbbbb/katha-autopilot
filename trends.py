"""Daily trend finder for devotional Shorts (free, no API keys):
  1. YouTube search, this week, sorted by views, for devotional queries (yt-dlp)  -> what is getting views right now
  2. YouTube search autocomplete (what people are typing today, Hindi + Hinglish)
  3. the AI reads both and picks today's best story topic (+ one long-video topic) + the hook pattern that is winning
  4. writes that story (priority: they post next) and a report in previews/trends/<date>.md

    python trends.py [--n 2] [--dry]
"""
import os, sys, json, re, datetime, subprocess, argparse, urllib.parse
import requests
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)

QUERIES = ['shiv ji ki katha shorts', 'krishna leela shorts hindi', 'hanuman ji katha shorts', 'mahabharat katha shorts',
           'ramayan katha shorts', 'pauranik katha shorts', 'devi maa katha shorts', 'vishnu avatar katha shorts',
           'भगवान की कहानी shorts', 'mythology facts hindi shorts', 'karma story hindi shorts', 'premanand ji maharaj katha']
SEEDS = ['shiv ji', 'krishna', 'hanuman ji', 'mahabharat', 'ramayan', 'vishnu', 'durga maa', 'ganesh ji', 'katha', 'kalyug']
WEEK_BY_VIEWS = 'CAMSBAgDEAE%3D'   # YouTube filter: this week + Shorts-friendly, sorted by view count


def search(q, n=15):
    url = f"https://www.youtube.com/results?search_query={urllib.parse.quote(q)}&sp={WEEK_BY_VIEWS}"
    try:
        out = subprocess.run(['yt-dlp', '--flat-playlist', '-J', '--playlist-end', str(n), url], capture_output=True, text=True, timeout=120).stdout
        es = json.loads(out).get('entries', []) if out else []
    except Exception as e:
        print(f'  search {q}: {str(e)[:100]}'); return []
    return [{'title': e.get('title'), 'views': e.get('view_count') or 0, 'channel': e.get('channel') or e.get('uploader'), 'id': e.get('id'),
             'secs': e.get('duration')} for e in es if e.get('title')]


def suggest(q):
    try:
        r = requests.get('https://suggestqueries.google.com/complete/search', params={'client': 'firefox', 'ds': 'yt', 'hl': 'hi', 'gl': 'in', 'q': q}, timeout=20)
        return r.json()[1][:10]
    except Exception:
        return []


def upcoming_festivals(today, days=45):
    """the checked festival calendar (festivals.json) for the next weeks, e.g. '2027-01-25 (in 26 days): Sakat Chauth'"""
    try: cal = json.load(open(f'{ROOT}/festivals.json', encoding='utf-8'))['dates']
    except Exception: return 'none known'
    t = datetime.date.fromisoformat(today); out = []
    for k, v in sorted(cal.items()):
        n = (datetime.date.fromisoformat(k) - t).days
        if 0 <= n <= days: out.append(f'{k} (in {n} days): {v}')
    if not out and max(cal) < today: print('festivals.json has no dates ahead: add next year')
    return '; '.join(out) or 'none in the next weeks'


PROMPT = """You are the content strategist of "The Hidden Lesson", a Hindi devotional YouTube Shorts / Instagram Reels channel (scripture stories with a hidden lesson,
cute Pixar-style 3D animated look, ~30 seconds). Today is {today} (India). Upcoming Hindu festivals matter a lot.
VERIFIED FESTIVAL DATES (the only dates you may mention; never guess or state any other festival date): {fest}

A) Devotional Shorts getting the most views THIS WEEK on YouTube (title | views | channel):
{top}

B) What people are typing in YouTube search right now (autocomplete):
{sug}

C) Stories this channel already posted (do not repeat): {used}

Keep everything respectful to devotees: no topics that mock or insult a deity or that many devotees find offensive. Do not state festival dates unless certain.
RULES FOR PICKING (the channel needs a breakout):
- If a festival in the list is 2-8 days away, topic 1 MUST be a story of that festival's deity/legend, so it is up before the day (people search 3-5 days ahead).
- Favour this channel's proven formula (its best Short, 993 views: "16 साल के बालक ने यमराज को कैसे हराया?"): an unlikely hero (child, old woman, poor devotee, animal) + an impossible feat + God's miracle,
  and the emotional "simple devotee and God in disguise" stories that get 300K-8M views on long videos this month (भक्त अढ़ैया, बूढ़ी माँ, गरीब कुम्हार).
Find what is working right now: the deities/stories/themes and the hook patterns (shock fact, "why...", "secret of...", number list, curse, mistake...) behind the top views.
Output ONLY one JSON object:
{{"insights": ["4-6 short bullet points (English) on what is trending this week and why, naming the evidence"],
  "hook_patterns": ["3 hook formulas in Hindi that are winning, with an example each"],
  "topics": [ {n} objects, best first, each a story this channel has NOT posted, riding the trend (same deity/theme/festival, a fresh angle):
     {{"topic": "English one-line story name", "why_now": "the evidence from A/B or the festival date",
       "source": "exact scripture (e.g. Shiva Purana, Rudra Samhita) or 'Popular tradition'",
       "facts": "the story facts in 4-6 English sentences, faithful to the source, no invented details",
       "hook_hi": "line 1 in Hindi (max 12 words), a scroll-stopping statement in a winning hook pattern", "hook_en": "the same in English",
       "value_hi": "the hidden lesson in Hindi (max 10 words)", "value_en": "the same in English"}} ],
  "long_topic": {{"topic": "ONE deeper story for a 2-3 minute YouTube video riding the same trend, written like: 'Hindi title - the 3-4 key story beats (exact scripture)'",
                  "why_now": "the evidence"}}}}"""


def main(n=2, dry=False):
    import writer
    today = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=5, minutes=30)).date().isoformat()
    fest = upcoming_festivals(today)
    vids, seen = [], set()
    for q in QUERIES:
        for v in search(q):
            if v['id'] not in seen: seen.add(v['id']); vids.append(v)
    vids = [v for v in vids if v['secs'] and v['secs'] <= 180 and not re.search(r'live|day[ -]?\d|दिवस|#\d{3,}', v['title'], re.I)]   # short story clips, not live kathas
    vids.sort(key=lambda v: -v['views'])
    sug = sorted({s for q in SEEDS for s in suggest(q)})
    print(f'{len(vids)} videos this week, {len(sug)} suggestions')
    done = json.load(open(f'{ROOT}/posted.json'))['posted']
    used = []
    for p in done:
        f = f"{ROOT}/auto_stories/{p['id']}.json"
        if os.path.exists(f): used.append(json.load(open(f, encoding='utf-8')).get('title_en', p['id']))
        else: used.append(p['id'])
    top = '\n'.join(f"{v['title']} | {v['views']:,} | {v['channel']}" for v in vids[:45])
    d = None
    import cast, time
    for m in [x for x in cast._models() for _ in (0, 1)]:   # every available model, twice (they are often busy)
        try:
            d = writer._json(writer._gemini(PROMPT.format(today=today, fest=fest, top=top, sug=', '.join(sug[:80]), used='; '.join(used), n=n), m) or '')
            if d and d.get('topics'): break
        except Exception as e: print(f'  {m}: {str(e)[:120]}'); time.sleep(20)
    if not d or not d.get('topics'): raise SystemExit('trend analysis failed')
    os.makedirs(f'{ROOT}/previews/trends', exist_ok=True)
    rep = [f'# Trends {today}', '', '## What is working this week'] + [f'- {x}' for x in d.get('insights', [])]
    rep += ['', '## Winning hooks'] + [f'- {x}' for x in d.get('hook_patterns', [])]
    rep += ['', '## Top devotional Shorts this week'] + [f"- {v['views']:,} views: {v['title']} ({v['channel']}) https://youtube.com/shorts/{v['id']}" for v in vids[:15]]
    rep += ['', '## Picked for the channel'] + [f"- **{t['topic']}**: {t['hook_hi']} ({t['why_now']})" for t in d['topics'][:n]]
    if d.get('long_topic'): rep += [f"- Long video: **{d['long_topic'].get('topic')}** ({d['long_topic'].get('why_now', '')})"]
    open(f'{ROOT}/previews/trends/{today}.md', 'w', encoding='utf-8').write('\n'.join(rep))
    print('\n'.join(rep))
    if dry: return
    import run
    stories = run.load_stories(); ex = next((s for s in stories if s['id'] == '012-markandeya'), stories[0])
    cfg = json.load(open(f'{ROOT}/config.json', encoding='utf-8'))
    up = f'{ROOT}/topics_used.json'; usedt = json.load(open(up)) if os.path.exists(up) else []
    for t in d['topics'][:n]:
        try:
            story, seed = writer.new_story(ROOT, {s['id'] for s in stories}, ex, tuple(cfg.get('writer_models', ['gemini-3.6-flash'])), print, seed=t)
        except Exception as e:
            print(f"  could not write {t['topic']}: {str(e)[:150]}"); continue
        story['priority'] = today; story['trend'] = t.get('why_now', '')
        json.dump(story, open(f"{ROOT}/auto_stories/{story['id']}.json", 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
        usedt.append({'topic': t['topic'], 'story': story['id'], 'date': today, 'trend': True}); stories.append(story)
        print(f"wrote trending story: {story['id']} - {story['title_hi']}")
    json.dump(usedt, open(up, 'w'), indent=1, ensure_ascii=False)
    lt = d.get('long_topic') or {}
    if lt.get('topic'):   # longauto.py writes its next long video on this
        tf = f'{ROOT}/longform/trend_topics.json'; tl = json.load(open(tf, encoding='utf-8')) if os.path.exists(tf) else []
        tl.append({'topic': lt['topic'], 'why_now': lt.get('why_now', ''), 'date': today})
        json.dump(tl, open(tf, 'w', encoding='utf-8'), indent=1, ensure_ascii=False); print(f"long video topic: {lt['topic']}")


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--n', type=int, default=1); ap.add_argument('--dry', action='store_true')
    a = ap.parse_args(); main(a.n, a.dry)
