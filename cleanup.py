"""One-off: remove a bad post. Run with: python run.py --story __delete__"""
import os, requests

IG_MEDIA = '18121392086017479'   # Govardhan reel posted with low-quality fallback pictures on 2026-12-07
YT_VIDEO = '1mL9eO0EAfM'


def run(log=print):
    tok = os.environ.get('IG_ACCESS_TOKEN', '').strip()
    for host in ('https://graph.instagram.com/v25.0', 'https://graph.facebook.com/v25.0'):
        r = requests.delete(f'{host}/{IG_MEDIA}', params={'access_token': tok}, timeout=60)
        log(f'  instagram delete via {host.split("/")[2]}: HTTP {r.status_code} {r.text[:200]}')
        if r.ok: break
    try:
        from google.oauth2.credentials import Credentials
        from googleapiclient.discovery import build
        c = Credentials(None, refresh_token=os.environ['YT_REFRESH_TOKEN'].strip(), token_uri='https://oauth2.googleapis.com/token',
                        client_id=os.environ['YT_CLIENT_ID'].strip(), client_secret=os.environ['YT_CLIENT_SECRET'].strip())
        build('youtube', 'v3', credentials=c).videos().delete(id=YT_VIDEO).execute()
        log('  youtube delete: ok')
    except Exception as e:
        log(f'  youtube delete failed: {str(e)[:200]}')
