"""Turn a one-time Google sign-in code into a saved (encrypted) YouTube token with the full permission."""
import os, sys, requests
import youtube
code, redirect = sys.argv[1].strip(), sys.argv[2].strip()
r = requests.post('https://oauth2.googleapis.com/token', data={'code': code, 'client_id': os.environ['YT_CLIENT_ID'].strip(),
                  'client_secret': os.environ['YT_CLIENT_SECRET'].strip(), 'redirect_uri': redirect, 'grant_type': 'authorization_code'}, timeout=30).json()
if 'refresh_token' not in r:
    sys.exit(f"no refresh token: {r.get('error')} {r.get('error_description')}")
print('scopes granted:', r.get('scope'))
youtube.save_token(r['refresh_token']); print('saved yt_token.enc')
