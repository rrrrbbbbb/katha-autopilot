"""Search-friendly titles, descriptions, tags and captions for YouTube and Instagram.

Most Indian viewers search in Hinglish (roman Hindi: "shiv ji ki katha"), some in Hindi or English,
so every post carries all three. The story's `seo` block is written once (by the writer, or here
for older stories) and saved back into the story file.
"""
import json, os, re, sys

PROMPT = """You do YouTube and Instagram SEO for a Hindi devotional Shorts channel ("The Hidden Lesson").
Story title: {title_hi} / {title_en}
Story: {story}
Output ONLY one JSON object with these keys:
- keywords: 10-14 search phrases real Indian viewers type for THIS story, lowercase, most-searched first. Mix:
  6-8 Hinglish (roman Hindi) like "shiv ji ki katha", "tulsi vivah ki kahani", "shaligram kaise bane";
  3-4 English like "why shiva wears the moon", "hindu mythology story";
  2-3 Hindi (Devanagari) like "शिव जी की कथा". Use the main deity/hero names and the story's own name (e.g. "Chandra Shekhar katha").
- title_kw: 2-4 word Hinglish keyword for the end of the title, the most-searched name of this story, e.g. "Shiv Katha", "Tulsi Vivah Katha", "Karna Ki Kahani". Max 28 characters.
- intro_hi: one natural Hindi sentence (max 22 words) saying what this video tells, with the main names and the word कथा or कहानी.
- intro_hinglish: one natural Hinglish sentence (max 22 words) saying the same in roman Hindi with the most-searched names. Not a list of keywords.
- hashtags: exactly 5 hashtags, most specific first: the story/deity in English, the deity in Hindi, then one of #HinduMythology #SanatanDharma #BhaktiStory, no #Shorts.
No spam, no misleading words, no words unrelated to the story."""


def _llm(prompt):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import writer
    for model in ('gemini-3.6-flash', 'gemini-2.5-flash'):
        try:
            out = writer._json(writer._gemini(prompt, model) or '')
            if out: return out
        except Exception as e:
            print(f'   seo {model}: {str(e)[:120]}')
    try: return writer._json(writer._pollinations(prompt))
    except Exception as e: print(f'   seo pollinations: {str(e)[:120]}')


def _clean_tag(t):
    return '#' + re.sub(r'[^\w\u0900-\u097F]', '', str(t).lstrip('#'), flags=re.U)


def _fallback(story):
    tags = story.get('tags_en') or []
    if isinstance(tags, str): tags = tags.split()
    words = [re.sub(r'(?<!^)([A-Z])', r' \1', t.lstrip('#')).lower() for t in tags if t.lstrip('#').lower() != 'shorts']
    return {'keywords': list(dict.fromkeys([f'{w} story' for w in words[:6]] + ['hindu mythology story', 'pauranik katha in hindi'])),
            'title_kw': '', 'intro_hi': '', 'intro_hinglish': '', 'hashtags': [_clean_tag(t) for t in tags if t.lstrip('#').lower() != 'shorts'][:5]}


def _valid(s):
    try:
        roman = [k for k in s['keywords'] if re.fullmatch(r'[a-z0-9 \'?-]+', str(k).lower())]
        return len(s['keywords']) >= 6 and len(roman) >= 5 and s['hashtags'] and s['intro_hinglish'].isascii() and str(s.get('title_kw', '')).isascii()
    except Exception:
        return False


def ensure(story, path=None, log=print):
    """Return the story's seo block, writing it with the LLM if missing (and saving it to the story file)."""
    if _valid(story.get('seo')): return story['seo']
    lines = ' '.join(story.get('lines_hi') or [])
    seo = _llm(PROMPT.format(title_hi=story.get('title_hi', ''), title_en=story.get('title_en', ''), story=lines))
    if not _valid(seo):
        log('   seo: LLM failed, using tags'); return _fallback(story)
    seo['hashtags'] = [_clean_tag(h) for h in seo['hashtags'] if h.lstrip('#').lower() != 'shorts'][:5]
    seo['keywords'] = [str(k).strip()[:60] for k in seo['keywords'] if str(k).strip()][:14]
    seo['title_kw'] = str(seo.get('title_kw', '')).strip()[:28]
    story['seo'] = seo
    if path:
        try: json.dump(story, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        except Exception as e: log(f'   seo not saved: {e}')
    log(f"   seo: {seo['title_kw']} · {', '.join(seo['keywords'][:4])} …")
    return seo


def _strip_emoji(t):
    return re.sub(r'[^\w\s\?\!\.,:;\'\-–—|()]', '', t, flags=re.U).strip()


def youtube_meta(story, lines, cfg, seo):
    """(title, description, tags list, english localization)."""
    t_hi, t_en = story['title_hi'], story['title_en']
    kw = seo.get('title_kw') or ''
    title = t_hi
    if kw and kw.lower() not in t_hi.lower() and len(f'{t_hi} | {kw} #Shorts') <= 100: title = f'{t_hi} | {kw}'
    title = title if '#shorts' in title.lower() else f'{title} #Shorts'
    src = ' · '.join(story.get('sources', []))
    q = story.get('comment_hi') or 'इस कथा से आपको क्या सीख मिली? कमेंट में ज़रूर बताइए 🙏'
    head = ' '.join(x for x in (seo.get('intro_hi'), seo.get('intro_hinglish')) if x) or t_hi
    tags_h = ' '.join(seo['hashtags'][:3] + ['#Shorts'])          # YouTube shows the first 3 above the title
    desc = (f"{head}\n{_strip_emoji(t_en)}\n\n{' '.join(lines)}\n\n💬 {q}\n\n"
            f"{cfg.get('description_footer_hi', '')}\n\nस्रोत / Source: {src}\n\n"
            f"🔎 {', '.join(dict.fromkeys(seo['keywords'][:8]))}\n\n{tags_h} {' '.join(seo['hashtags'][3:])}")
    tags, n = [], 0
    for t in seo['keywords'] + [h.lstrip('#') for h in seo['hashtags']] + ['hindi kahani', 'pauranik katha', 'bhakti', 'the hidden lesson']:
        t = t.strip()
        if t and t.lower() not in (x.lower() for x in tags) and n + len(t) + 3 <= 480: tags.append(t); n += len(t) + 3
    en_title = _strip_emoji(t_en)
    if kw and kw.lower() not in en_title.lower() and len(f'{en_title} | {kw} #Shorts') <= 100: en_title = f'{en_title} | {kw}'
    loc = {'en': {'title': f'{en_title} #Shorts'[:100],
                  'description': f"{_strip_emoji(t_en)}. {seo.get('intro_hinglish', '')}\n\n{' '.join(story.get('lines_en') or [])}\n\n"
                                 f"{cfg.get('description_footer_en', '')}\n\nSource: {src}\n\n{tags_h}"[:4900]}}
    return title[:100], desc[:4900], tags, loc


def mentions(story):
    """@official temple accounts, only when the story is about that place (mentions.json, verified accounts only, max 2)."""
    try:
        m = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'mentions.json'), encoding='utf-8'))
    except Exception:
        return []
    text = ' '.join([story.get('title_hi', ''), story.get('title_en', ''), ' '.join(story.get('lines_hi', [])), ' '.join(story.get('lines_en', []))]).lower()
    return ['@' + a['handle'] for a in m.get('accounts', []) if any(w.lower() in text for w in a['words'])][:2]


def instagram_caption(story, cfg, seo):
    """Instagram search reads the caption's words; 3-5 exact hashtags beat 15 broad ones."""
    q = story.get('comment_hi') or 'इस कथा से आपको क्या सीख मिली? कमेंट में ज़रूर बताइए 🙏'
    parts = [story['title_hi'], seo.get('intro_hi') or '', seo.get('intro_hinglish') or '', f'💬 {q}',
             cfg.get('description_footer_hi', ''), ' '.join(mentions(story)), ' '.join(seo['hashtags'][:5])]
    return '\n\n'.join(p for p in parts if p)[:2150]


def fill_queue(root, log=print):
    """Write the seo block for every queued story that has none."""
    import glob
    posted = {p['id'] for p in json.load(open(f'{root}/posted.json'))['posted']}
    for p in sorted(glob.glob(f'{root}/auto_stories/*.json')):
        s = json.load(open(p, encoding='utf-8'))
        if s.get('id') in posted or _valid(s.get('seo')): continue
        ensure(s, p, log); print(json.dumps(s.get('seo'), ensure_ascii=False))


if __name__ == '__main__' and sys.argv[1:] == ['--queue']:
    fill_queue(os.path.dirname(os.path.abspath(__file__))); sys.exit()
if __name__ == '__main__':   # python seo.py auto_stories/xxx.json  → prints the metadata it would post
    p = sys.argv[1]; s = json.load(open(p, encoding='utf-8'))
    cfg = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'config.json'), encoding='utf-8'))
    seo = ensure(s, p if '--save' in sys.argv else None)
    t, d, tags, loc = youtube_meta(s, s.get('lines_hi', []), cfg, seo)
    print('YT TITLE:', t, '\n\nYT DESC:\n' + d, '\n\nYT TAGS:', tags, '\n\nEN:', loc['en']['title'], '\n\nIG CAPTION:\n' + instagram_caption(s, cfg, seo))
