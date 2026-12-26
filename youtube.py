"""YouTube upload with the official Data API (free). Needs secrets YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN.
Note: until your Google Cloud project passes YouTube's free API audit, uploads made through the API are locked as private."""
import os


TOKEN_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'yt_token.enc')


def _key():
    import base64, hashlib
    return base64.urlsafe_b64encode(hashlib.sha256(os.environ['YT_CLIENT_SECRET'].strip().encode()).digest())


def _refresh_token():
    """The newer token with the full YouTube permission (playlists, comments) is kept encrypted in the repo,
    locked with the client secret that only GitHub knows; else the YT_REFRESH_TOKEN secret (upload only)."""
    if os.path.exists(TOKEN_FILE):
        try:
            from cryptography.fernet import Fernet
            return Fernet(_key()).decrypt(open(TOKEN_FILE, 'rb').read()).decode().strip()
        except Exception as e:
            print('   youtube: saved token unreadable, using YT_REFRESH_TOKEN', str(e)[:80])
    return os.environ['YT_REFRESH_TOKEN'].strip()


def save_token(refresh_token):
    from cryptography.fernet import Fernet
    open(TOKEN_FILE, 'wb').write(Fernet(_key()).encrypt(refresh_token.strip().encode()))


def add_comment(video_id, text):
    """Post a comment from the channel under its own Short (needs the full YouTube permission)."""
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    creds = Credentials(None, refresh_token=_refresh_token(), token_uri='https://oauth2.googleapis.com/token',
                        client_id=os.environ['YT_CLIENT_ID'].strip(), client_secret=os.environ['YT_CLIENT_SECRET'].strip())
    yt = build('youtube', 'v3', credentials=creds, cache_discovery=False)
    yt.commentThreads().insert(part='snippet', body={'snippet': {'videoId': video_id,
                               'topLevelComment': {'snippet': {'textOriginal': text}}}}).execute()


def configured():
    return all(os.environ.get(k) for k in ('YT_CLIENT_ID', 'YT_CLIENT_SECRET', 'YT_REFRESH_TOKEN'))


def check():
    """For dry runs: prove the three secrets work by getting a fresh access token (uploads nothing)."""
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    creds = Credentials(None, refresh_token=_refresh_token(), token_uri='https://oauth2.googleapis.com/token',
                        client_id=os.environ['YT_CLIENT_ID'].strip(), client_secret=os.environ['YT_CLIENT_SECRET'].strip(),
                        )
    creds.refresh(Request())
    return 'ok, connection works' if creds.token else 'no token'


def upload(video, title, description, tags, privacy='public', category='27', ai=True, log=print, localizations=None):
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload
    creds = Credentials(None, refresh_token=_refresh_token(), token_uri='https://oauth2.googleapis.com/token',
                        client_id=os.environ['YT_CLIENT_ID'].strip(), client_secret=os.environ['YT_CLIENT_SECRET'].strip(),
                        )
    yt = build('youtube', 'v3', credentials=creds, cache_discovery=False)
    body = {'snippet': {'title': title[:100], 'description': description[:4900], 'tags': tags[:15], 'categoryId': category, 'defaultLanguage': 'hi', 'defaultAudioLanguage': 'hi'},
            'status': {'privacyStatus': privacy, 'selfDeclaredMadeForKids': False, 'containsSyntheticMedia': bool(ai)}}
    from googleapiclient.errors import HttpError
    def go(part, body):
        req = yt.videos().insert(part=part, body=body, media_body=MediaFileUpload(video, mimetype='video/mp4', resumable=True, chunksize=8 * 1024 * 1024))
        resp = None
        while resp is None:
            st, resp = req.next_chunk()
            if st: log(f'  youtube upload {int(st.progress() * 100)}%')
        return resp
    if localizations:   # English title/description for viewers whose YouTube is in English
        try:
            resp = go('snippet,status,localizations', dict(body, localizations=localizations))
        except HttpError as e:
            if e.resp.status not in (400, 403): raise
            log(f'  youtube: localizations refused ({str(e)[:120]}), uploading without them')
            resp = go('snippet,status', body)
    else:
        resp = go('snippet,status', body)
    log(f'  youtube: https://youtube.com/shorts/{resp["id"]}')
    return resp['id']


def set_thumbnail(video_id, path):
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload
    creds = Credentials(None, refresh_token=_refresh_token(), token_uri='https://oauth2.googleapis.com/token',
                        client_id=os.environ['YT_CLIENT_ID'].strip(), client_secret=os.environ['YT_CLIENT_SECRET'].strip(),
                        )
    yt = build('youtube', 'v3', credentials=creds, cache_discovery=False)
    yt.thumbnails().set(videoId=video_id, media_body=MediaFileUpload(path, mimetype='image/jpeg')).execute()


PLAYLIST_SCOPE = 'https://www.googleapis.com/auth/youtube'


def add_to_playlist(video_id, playlist_id):
    """Needs the YT_REFRESH_TOKEN to include the full 'youtube' scope (re-authorize once in the OAuth Playground)."""
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    creds = Credentials(None, refresh_token=_refresh_token(), token_uri='https://oauth2.googleapis.com/token',
                        client_id=os.environ['YT_CLIENT_ID'].strip(), client_secret=os.environ['YT_CLIENT_SECRET'].strip())
    yt = build('youtube', 'v3', credentials=creds, cache_discovery=False)
    yt.playlistItems().insert(part='snippet', body={'snippet': {'playlistId': playlist_id,
                              'resourceId': {'kind': 'youtube#video', 'videoId': video_id}}}).execute()


def pick_playlist(text, playlists):
    """playlists: list of {id, name, words}; the first whose words appear in the title/tags wins, else the last (catch-all)."""
    import re
    t = text.lower()
    for p in playlists:   # whole words only ('rama' must not match 'chandrama')
        if any(re.search(r'(?<![\w\u0900-\u097F])' + re.escape(w.lower()) + r'(?![\w\u0900-\u097F])', t) for w in p.get('words', [])):
            return p
    return playlists[-1] if playlists else None


def add_captions(video_id, srt_path, lang='hi', name='हिन्दी'):
    """Upload a subtitle track (YouTube indexes caption text for search; needs the full YouTube permission)."""
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaFileUpload
    creds = Credentials(None, refresh_token=_refresh_token(), token_uri='https://oauth2.googleapis.com/token',
                        client_id=os.environ['YT_CLIENT_ID'].strip(), client_secret=os.environ['YT_CLIENT_SECRET'].strip())
    yt = build('youtube', 'v3', credentials=creds, cache_discovery=False)
    yt.captions().insert(part='snippet', body={'snippet': {'videoId': video_id, 'language': lang, 'name': name, 'isDraft': False}},
                         media_body=MediaFileUpload(srt_path, mimetype='application/octet-stream')).execute()
