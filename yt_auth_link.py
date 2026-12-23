"""Write the Google sign-in link that asks for the full YouTube permission (client id is public by design)."""
import os, urllib.parse
q = {'client_id': os.environ['YT_CLIENT_ID'].strip(), 'redirect_uri': 'https://developers.google.com/oauthplayground', 'response_type': 'code',
     'scope': 'https://www.googleapis.com/auth/youtube.force-ssl', 'access_type': 'offline', 'prompt': 'consent'}
open('yt_auth_link.txt', 'w').write('https://accounts.google.com/o/oauth2/v2/auth?' + urllib.parse.urlencode(q) + '\n')
