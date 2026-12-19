"""Instagram Reels via the official Graph API (Instagram API with Facebook Login), uploading the local file with the
resumable upload on rupload.facebook.com. Needs secrets IG_USER_ID (the Instagram professional account id) and
IG_ACCESS_TOKEN (a long-lived token with instagram_basic + instagram_content_publish)."""
import os, time
import requests


def configured():
    return bool(os.environ.get('IG_ACCESS_TOKEN', '').strip())


def _account(version):
    """Works with both kinds of token: an Instagram Login token (starts with IG, no Facebook Page needed) uses
    graph.instagram.com, a Facebook Login token uses graph.facebook.com. IG_USER_ID is optional: it is looked up."""
    tok = os.environ['IG_ACCESS_TOKEN'].strip().split()[-1]
    if tok.startswith('IG'):
        g = f'https://graph.instagram.com/{version}'
        ig = os.environ.get('IG_USER_ID', '').strip()
        if not ig:
            me = requests.get(f'{g}/me', params={'fields': 'user_id,username', 'access_token': tok}, timeout=60).json()
            if 'error' in me: raise RuntimeError(f"instagram token problem: {me['error'].get('message')}")
            ig = str(me.get('user_id') or me.get('id'))
        return g, ig, tok
    return f'https://graph.facebook.com/{version}', os.environ['IG_USER_ID'].strip(), tok


def check(version='v25.0'):
    """For dry runs: say which Instagram account the token posts to, without posting."""
    g, ig, tok = _account(version)
    me = requests.get(f'{g}/{ig}', params={'fields': 'username', 'access_token': tok}, timeout=60).json()
    return me.get('username') or me


def upload(video, caption, version='v25.0', ai=True, log=print):
    """Instagram's upload server sometimes answers ProcessingFailedError on the first try; a fresh attempt usually works."""
    last = None
    waits = [60, 180, 420]   # Instagram's upload server often recovers after a few minutes
    for attempt in range(4):
        try:
            return _upload_once(video, caption, version, ai, log)
        except RuntimeError as e:
            last = e
            if 'ProcessingFailedError' not in str(e) and 'upload failed' not in str(e): raise
            if attempt == 3: break
            log(f'  instagram: attempt {attempt + 1} failed ({str(e)[:80]}), retrying in {waits[attempt]} s'); time.sleep(waits[attempt])
    raise last


def _upload_once(video, caption, version='v25.0', ai=True, log=print, kind='REELS'):
    g, ig, tok = _account(version)
    data = {'media_type': kind, 'upload_type': 'resumable', 'access_token': tok}
    if kind == 'REELS': data.update(caption=caption[:2150], share_to_feed='true')
    if ai: data['is_ai_generated'] = 'true'
    r = requests.post(f'{g}/{ig}/media', data=data, timeout=60)
    if r.status_code != 200 and ai:  # older API versions may not know is_ai_generated
        data.pop('is_ai_generated'); r = requests.post(f'{g}/{ig}/media', data=data, timeout=60)
    if r.status_code != 200: raise RuntimeError(f'instagram create failed: HTTP {r.status_code} {r.text[:400]}')
    cid = r.json()['id']
    uri = r.json().get('uri') or f'https://rupload.facebook.com/ig-api-upload/{version}/{cid}'
    size = os.path.getsize(video)
    with open(video, 'rb') as fh:
        u = requests.post(uri, headers={'Authorization': f'OAuth {tok}', 'offset': '0', 'file_size': str(size)}, data=fh, timeout=600)
    if u.status_code != 200: raise RuntimeError(f'instagram upload failed: HTTP {u.status_code} {u.text[:400]}')
    log(f'  instagram: {kind.lower()} uploaded, processing...')
    for _ in range(60):
        s = requests.get(f'{g}/{cid}', params={'fields': 'status_code,status', 'access_token': tok}, timeout=60).json()
        code = s.get('status_code')
        if code == 'FINISHED': break
        if code in ('ERROR', 'EXPIRED'): raise RuntimeError(f'instagram processing failed: {s}')
        time.sleep(10)
    else:
        raise RuntimeError('instagram processing timed out')
    p = requests.post(f'{g}/{ig}/media_publish', data={'creation_id': cid, 'access_token': tok}, timeout=120)
    if p.status_code != 200: raise RuntimeError(f'instagram publish failed: HTTP {p.status_code} {p.text[:400]}')
    mid = p.json()['id']
    log(f'  instagram: published {kind.lower()} {mid}')
    return mid


def story(video, version='v25.0', ai=True, log=print):
    """Share the reel to the account's Story too: followers see it at the top of their app."""
    return _upload_once(video, '', version, ai, log, kind='STORIES')


def comment(media_id, text, version='v25.0'):
    """First comment under the reel (a question), which invites people to answer."""
    g, ig, tok = _account(version)
    r = requests.post(f'{g}/{media_id}/comments', data={'message': text[:300], 'access_token': tok}, timeout=60)
    if r.status_code != 200: raise RuntimeError(f'instagram comment failed: HTTP {r.status_code} {r.text[:200]}')
    return r.json().get('id')
