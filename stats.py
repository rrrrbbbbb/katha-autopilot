"""Collect how each post is doing (YouTube + Instagram) into stats.json, so content decisions are based on real numbers."""
import json, os, requests
out = {'youtube': [], 'instagram': [], 'errors': []}
# Instagram: every reel with likes/comments, plus reel insights where the token allows them
try:
    import instagram
    cfg = json.load(open('config.json', encoding='utf-8'))
    if cfg.get('instagram_user_id') and not os.environ.get('IG_USER_ID', '').strip(): os.environ['IG_USER_ID'] = str(cfg['instagram_user_id'])
    base, uid, tok = instagram._account('v25.0')
    r = requests.get(f'{base}/{uid}/media', params={'fields': 'id,caption,timestamp,like_count,comments_count,permalink', 'limit': 50, 'access_token': tok}, timeout=60).json()
    for m in r.get('data', []):
        row = {k: m.get(k) for k in ('id', 'timestamp', 'like_count', 'comments_count', 'permalink')}
        row['title'] = (m.get('caption') or '').split('\n')[0][:90]
        ins = requests.get(f"{base}/{m['id']}/insights", params={'metric': 'views,reach,saved,shares,ig_reels_avg_watch_time,ig_reels_video_view_total_time', 'access_token': tok}, timeout=60).json()
        if 'data' in ins: row.update({d['name']: d['values'][0]['value'] for d in ins['data']})
        else: row['insights_error'] = str(ins.get('error', {}).get('message'))[:120]
        cm = requests.get(f"{base}/{m['id']}/comments", params={'fields': 'text,timestamp', 'access_token': tok}, timeout=60).json()
        row['comments'] = [c.get('text') for c in cm.get('data', [])]
        out['instagram'].append(row)
    if 'error' in r: out['errors'].append('instagram: ' + str(r['error'])[:200])
except Exception as e:
    out['errors'].append(f'instagram: {e}')
# YouTube: try reading statistics with the upload token (may not be allowed by its scope)
try:
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    creds = Credentials(None, refresh_token=os.environ['YT_REFRESH_TOKEN'].strip(), token_uri='https://oauth2.googleapis.com/token',
                        client_id=os.environ['YT_CLIENT_ID'].strip(), client_secret=os.environ['YT_CLIENT_SECRET'].strip())
    yt = build('youtube', 'v3', credentials=creds, cache_discovery=False)
    ch = yt.channels().list(part='contentDetails,statistics', mine=True).execute()['items'][0]
    out['youtube_channel'] = ch['statistics']
    up = ch['contentDetails']['relatedPlaylists']['uploads']
    ids = [i['contentDetails']['videoId'] for i in yt.playlistItems().list(part='contentDetails', playlistId=up, maxResults=50).execute()['items']]
    for v in yt.videos().list(part='snippet,statistics,contentDetails', id=','.join(ids)).execute()['items']:
        out['youtube'].append({'id': v['id'], 'title': v['snippet']['title'], 'published': v['snippet']['publishedAt'],
                               'duration': v['contentDetails']['duration'], **v['statistics']})
except Exception as e:
    out['errors'].append(f'youtube: {str(e)[:300]}')
json.dump(out, open('stats.json', 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
print(json.dumps(out['errors'], ensure_ascii=False), len(out['youtube']), len(out['instagram']))
