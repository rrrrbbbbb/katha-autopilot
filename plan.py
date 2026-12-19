"""Runs every 2 hours (pictures.yml):
1. Writes the upcoming stories ahead of time, so each has a fixed id before it is posted.
2. Opens one GitHub issue per upcoming story with ready-to-paste ChatGPT prompts (GitHub emails you about new issues).
3. Picks up the pictures you attach to that issue (or upload to manual_images/<id>/) and closes the issue.
"""
import os, re, json, glob, requests
from datetime import date, timedelta
import writer, images

ROOT = os.path.dirname(os.path.abspath(__file__))
REPO = os.environ.get('GITHUB_REPOSITORY', 'rrrrbbbbb/katha-autopilot')
API = f'https://api.github.com/repos/{REPO}'
H = {'Authorization': f"Bearer {os.environ.get('GH_TOKEN', '')}", 'Accept': 'application/vnd.github+json'}
AHEAD, FESTIVAL_DAYS = 4, 10
LABEL = 'pictures'


def stories():
    out = []
    for f in sorted(glob.glob(f'{ROOT}/week*.json')) + sorted(glob.glob(f'{ROOT}/auto_stories/*.json')):
        d = json.load(open(f, encoding='utf-8')); out += d if isinstance(d, list) else [d]
    return out


def posted():
    return {p['id'] for p in json.load(open(f'{ROOT}/posted.json'))['posted'] if p.get('youtube') or p.get('instagram') or not p.get('instagram_error')}


def used_topics():
    p = f'{ROOT}/topics_used.json'
    return json.load(open(p)) if os.path.exists(p) else []


def write_ahead(today):
    all_s, done = stories(), posted()
    used = used_topics(); used_names = {u['topic'] for u in used}
    topics = json.load(open(f'{ROOT}/topics.json', encoding='utf-8'))
    todo = [t for t in topics if t.get('post_on') and today <= t['post_on'] <= (date.fromisoformat(today) + timedelta(days=FESTIVAL_DAYS)).isoformat()
            and t['topic'] not in used_names]
    undated = [s for s in all_s if s['id'] not in done and not s.get('post_on')]
    need = max(0, AHEAD - len(undated))
    seeds = todo + [None] * need
    cfg = json.load(open(f'{ROOT}/config.json', encoding='utf-8'))
    for seed in seeds:
        all_s = stories()
        s, sd = writer.new_story(ROOT, {x['id'] for x in all_s}, next((x for x in all_s if x['id'] == '012-markandeya'), all_s[0]), tuple(cfg.get('writer_models', ['gemini-3.6-flash'])), print, seed=seed)
        if sd and sd.get('post_on'): s['post_on'] = sd['post_on']
        os.makedirs(f'{ROOT}/auto_stories', exist_ok=True)
        json.dump(s, open(f"{ROOT}/auto_stories/{s['id']}.json", 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
        if sd:
            used.append({'topic': sd['topic'], 'id': s['id']}); json.dump(used, open(f'{ROOT}/topics_used.json', 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
        print(f"wrote ahead: {s['id']}" + (f" (for {s['post_on']})" if s.get('post_on') else ''))


def upcoming(today):
    done = posted()
    left = [s for s in stories() if s['id'] not in done]
    soon = (date.fromisoformat(today) + timedelta(days=FESTIVAL_DAYS)).isoformat()
    dated = sorted([s for s in left if s.get('post_on') and s['post_on'] <= soon], key=lambda s: s['post_on'])
    plain = [s for s in left if not s.get('post_on')][:AHEAD]
    return dated + plain


def have_pictures(s):
    fs = [f for f in glob.glob(f"{ROOT}/manual_images/{s['id']}/*") if f.lower().endswith(('.jpg', '.jpeg', '.png', '.webp'))]
    return len(fs) >= len(s['prompts'])


def chatgpt_text(s):
    scenes = []
    for p in s['prompts']:
        for a, b in images.RENAME: p = re.sub(a, b, p)
        scenes.append(p)
    low = ' '.join(scenes).lower()
    chars = [v for k, v in images.LOOKS.items() if re.search(r'\b' + k + r"(?![’']s\b)", low)]
    setup = ("I'm making a vertical devotional reel. Please create " + str(len(scenes)) + " images, one at a time, when I send each scene.\n"
             "Style for ALL images: warm Indian storybook illustration, hand-painted gouache, cute expressive characters, soft peach and terracotta colours, "
             "detailed temple and village backgrounds, vertical 9:16, NO text or letters anywhere.\n"
             + ("Characters (keep them identical in every image):\n" + '\n'.join(f'- {c}' for c in chars) + '\n' if chars else '')
             + 'Reply "ready" and wait for scene 1.')
    body = ['**Step 1:** open a new ChatGPT chat and paste this:', '```', setup, '```',
            '**Step 2:** send these one at a time and save each picture:']
    for i, p in enumerate(scenes, 1):
        body += [f'{i}.', '```', f'Scene {i}: {p}', '```']
    return '\n'.join(body)


def issues():
    out, page = [], 1
    while True:
        r = requests.get(f'{API}/issues', headers=H, params={'labels': LABEL, 'state': 'open', 'per_page': 100, 'page': page}, timeout=60).json()
        if not isinstance(r, list) or not r: break
        out += r; page += 1
    return out


def ensure_issue(s, pos, open_by_id):
    if s['id'] in open_by_id or have_pictures(s): return
    when = f"on **{s['post_on']}**" if s.get('post_on') else f"as number **{pos}** in the queue (about {max(1, pos) * 12} hours from now)"
    body = (f"**{s['title_hi']}**\n\nThis story goes out {when}. If you add pictures before then, it is made with your pictures; "
            "if not, it uses free AI pictures.\n\n" + chatgpt_text(s) +
            f"\n\n**Step 3:** reply to this issue and **attach all {len(s['prompts'])} pictures in one comment, in scene order** "
            "(on a phone: open this page in the GitHub app or browser, tap the comment box, then the 📎 / image button). "
            "The autopilot picks them up within 2 hours and closes this issue.\n\n"
            f"Or upload them as 01.jpg to {len(s['prompts']):02d}.jpg into the folder `manual_images/{s['id']}/`.\n\n<!-- story:{s['id']} -->")
    r = requests.post(f'{API}/issues', headers=H, json={'title': f"🎨 Pictures for: {s['title_hi']} [{s['id']}]", 'body': body, 'labels': [LABEL]}, timeout=60)
    print('issue', s['id'], r.status_code)


IMG = re.compile(r'(https://github\.com/user-attachments/assets/[0-9a-fA-F-]+|https://private-user-images\.githubusercontent\.com/[^\s)"\']+|https://user-images\.githubusercontent\.com/[^\s)"\']+)')


def collect(issue, s):
    n = len(s['prompts'])
    cs = requests.get(issue['comments_url'], headers=H, params={'per_page': 100}, timeout=60).json()
    urls = []
    for c in cs if isinstance(cs, list) else []:
        if c.get('user', {}).get('type') == 'Bot': continue
        for u in IMG.findall(c.get('body', '')):
            if u not in urls: urls.append(u)
    if not urls: return
    d = f"{ROOT}/manual_images/{s['id']}"; os.makedirs(d, exist_ok=True); got = []
    for i, u in enumerate(urls[:n], 1):
        try:
            r = requests.get(u, headers={'Authorization': H['Authorization']}, timeout=120, allow_redirects=True)
            if r.status_code == 200 and r.headers.get('content-type', '').startswith('image'):
                ext = {'image/png': 'png', 'image/webp': 'webp'}.get(r.headers['content-type'].split(';')[0], 'jpg')
                open(f'{d}/{i:02d}.{ext}', 'wb').write(r.content); got.append(i)
            else:
                print('download failed', r.status_code, u[:80])
        except Exception as e:
            print('download error', str(e)[:120])
    if len(got) >= n:
        requests.post(issue['comments_url'], headers=H, json={'body': f'✅ Got all {n} pictures. This story will be made with them.'}, timeout=60)
        requests.patch(issue['url'], headers=H, json={'state': 'closed'}, timeout=60)
    elif got:
        requests.post(issue['comments_url'], headers=H, json={'body': f'Got {len(got)} of {n} pictures so far. Please add the rest in a new comment (all {n} in order).'}, timeout=60)
    else:
        requests.post(issue['comments_url'], headers=H, json={'body': 'I could not download the attached pictures. Please upload them into the folder `manual_images/' + s['id'] + '/` instead.'}, timeout=60)


def main():
    today = writer._today()
    requests.post(f'{API}/labels', headers=H, json={'name': LABEL, 'color': 'e8a33d'}, timeout=30)
    try:
        write_ahead(today)
    except Exception as e:
        print('write ahead failed:', str(e)[:200])
    up = upcoming(today); by_id = {s['id']: s for s in stories()}; done = posted()
    open_by_id = {}
    for iss in issues():
        m = re.search(r'\[([0-9a-z-]+)\]\s*$', iss['title'])
        if m: open_by_id[m.group(1)] = iss
    for sid, iss in list(open_by_id.items()):
        s = by_id.get(sid)
        if not s: continue
        if sid in done:
            requests.post(iss['comments_url'], headers=H, json={'body': 'This story has already been posted, so I am closing this.'}, timeout=60)
            requests.patch(iss['url'], headers=H, json={'state': 'closed'}, timeout=60); continue
        if have_pictures(s):
            requests.patch(iss['url'], headers=H, json={'state': 'closed'}, timeout=60); continue
        collect(iss, s)
    for pos, s in enumerate(up, 1):
        ensure_issue(s, pos, open_by_id)


if __name__ == '__main__':
    main()
