"""Instagram Reels via the official Graph API (Instagram API with Facebook Login), uploading the local file with the
resumable upload on rupload.facebook.com. Needs secrets IG_USER_ID (the Instagram professional account id) and
IG_ACCESS_TOKEN (a long-lived token with instagram_basic + instagram_content_publish)."""
import os, time
import requests


def configured():
    return all(os.environ.get(k) for k in ('IG_USER_ID', 'IG_ACCESS_TOKEN'))


def upload(video, caption, version='v25.0', ai=True, log=print):
    ig, tok = os.environ['IG_USER_ID'], os.environ['IG_ACCESS_TOKEN']
    g = f'https://graph.facebook.com/{version}'
    data = {'media_type': 'REELS', 'upload_type': 'resumable', 'caption': caption[:2150], 'share_to_feed': 'true', 'access_token': tok}
    if ai: data['is_ai_generated'] = 'true'
    r = requests.post(f'{g}/{ig}/media', data=data, timeout=60)
    if r.status_code != 200 and ai:  # older API versions may not know is_ai_generated
        data.pop('is_ai_generated'); r = requests.post(f'{g}/{ig}/media', data=data, timeout=60)
    r.raise_for_status(); cid = r.json()['id']
    uri = r.json().get('uri') or f'https://rupload.facebook.com/ig-api-upload/{version}/{cid}'
    size = os.path.getsize(video)
    with open(video, 'rb') as fh:
        u = requests.post(uri, headers={'Authorization': f'OAuth {tok}', 'offset': '0', 'file_size': str(size)}, data=fh, timeout=600)
    u.raise_for_status(); log('  instagram: video uploaded, processing...')
    for _ in range(60):
        s = requests.get(f'{g}/{cid}', params={'fields': 'status_code,status', 'access_token': tok}, timeout=60).json()
        code = s.get('status_code')
        if code == 'FINISHED': break
        if code in ('ERROR', 'EXPIRED'): raise RuntimeError(f'instagram processing failed: {s}')
        time.sleep(10)
    else:
        raise RuntimeError('instagram processing timed out')
    p = requests.post(f'{g}/{ig}/media_publish', data={'creation_id': cid, 'access_token': tok}, timeout=120)
    p.raise_for_status(); mid = p.json()['id']
    log(f'  instagram: published media {mid}')
    return mid
